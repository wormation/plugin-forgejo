use crate::{MAX_ITEMS, MAX_OUTPUT_BYTES, Response, host, response};
use serde_json::Value;
use url::Url;

pub(super) fn http_error(status: u16) -> String {
    let remedy = match status {
        401 => "Reconnect the Forgejo account",
        403 => "Check the account scopes and repository permissions",
        404 => "Check the identifier, access and enabled features",
        409 => "Refresh the current resource before updating it",
        422 => "Check the fields and their formats",
        429 => "Wait for the rate limit to reset",
        500.. => "Check Forgejo and verify any write before retrying",
        _ => "Check the instance URL and API version",
    };
    format!("Forgejo HTTP {status}. {remedy}.")
}

fn next(headers: &[(String, String)], page: u64) -> Result<Option<bool>, String> {
    let mut link = false;
    let mut more = false;
    for (name, header) in headers {
        if !name.eq_ignore_ascii_case("link") {
            continue;
        }
        link = true;
        for part in header.split(',') {
            let mut pieces = part.split(';');
            let target = pieces.next().unwrap_or_default().trim();
            if !pieces.any(|v| matches!(v.trim(), "rel=\"next\"" | "rel=next")) {
                continue;
            }
            let url = target
                .strip_prefix('<')
                .and_then(|v| v.strip_suffix('>'))
                .and_then(|v| Url::parse(v).ok())
                .ok_or("Malformed next page")?;
            let pages: Vec<_> = url
                .query_pairs()
                .filter(|(k, _)| k == "page")
                .map(|(_, v)| v.parse::<u64>().ok())
                .collect();
            if more || pages != [Some(page + 1)] {
                return Err("Inconsistent next page".into());
            }
            more = true;
        }
    }
    Ok(link.then_some(more))
}

fn advance(req: &mut host::HttpRequest, page: u64) -> Result<(), String> {
    let mut url = Url::parse(&req.url).map_err(|_| "Invalid request URL")?;
    let filters: Vec<_> = url
        .query_pairs()
        .into_owned()
        .filter(|(k, _)| k != "page")
        .collect();
    url.query_pairs_mut()
        .clear()
        .extend_pairs(filters)
        .append_pair("page", &page.to_string());
    req.url = url.into();
    Ok(())
}

pub(super) fn send(
    mut req: host::HttpRequest,
    route: &Value,
    raw: bool,
    config: &Value,
    budget: &mut usize,
    mut fetch: impl FnMut(&host::HttpRequest) -> Result<host::HttpResponse, String>,
) -> Result<Response, String> {
    let binary = route["id"] == "repoGetRawFile";
    let paged = !route["query"]["page"].is_null();
    let all = if paged && !raw {
        config
            .get("allPages")
            .unwrap_or(&Value::Bool(false))
            .as_bool()
            .ok_or("Return all pages must be a boolean")?
    } else {
        false
    };
    let mut page = Url::parse(&req.url)
        .map_err(|_| "Invalid request")?
        .query_pairs()
        .find(|(k, _)| k == "page")
        .and_then(|(_, v)| v.parse::<u64>().ok())
        .unwrap_or(1);
    let mut staged = vec![];
    let mut bytes = 0;
    loop {
        if *budget == 0 {
            return Err(format!(
                "Request limit reached before page {page}. Use a bounded Loop."
            ));
        }
        *budget -= 1;
        if binary {
            return host::download(&req).map(Response::Download);
        }
        let reply = fetch(&req).map_err(|_| {
            if req.method == "GET" {
                "Read failed. Check the instance and connection."
            } else {
                "Write outcome unknown. Check Forgejo before trying again."
            }
        })?;
        if !route["status"]
            .as_array()
            .is_some_and(|codes| codes.iter().any(|v| *v == reply.status))
        {
            return Err(http_error(reply.status));
        }
        let mut media = reply
            .headers
            .iter()
            .filter(|(name, _)| name.eq_ignore_ascii_case("content-type"));
        if !matches!(media.next(),Some((_,v)) if v.split(';').next().unwrap_or("").trim().eq_ignore_ascii_case("application/json"))
            || media.next().is_some()
        {
            return Err(if req.method == "GET" {
                "Expected a JSON response from Forgejo"
            } else {
                "Write returned unexpected media. Verify it in Forgejo before retrying."
            }
            .into());
        }
        let more = if all {
            next(&reply.headers, page)?
        } else {
            None
        };
        let Response::Json(mut data) = response(reply, raw).map_err(|err| {
            if req.method == "GET" {
                err
            } else {
                "Write returned invalid JSON. Verify it in Forgejo before retrying.".into()
            }
        })?
        else {
            unreachable!()
        };
        let body = if raw { &mut data["body"] } else { &mut data };
        if route["id"] == "repoSearch" && body["ok"] != true {
            return Err("Forgejo reported a failed repository search".into());
        }
        let key = route["collection"].as_str().unwrap_or_default();
        if key == "[]" && !body.is_array() {
            return Err("Expected a list from Forgejo".into());
        }
        if key.is_empty() && !body.is_object() {
            return Err(if req.method == "GET" {
                "Expected one record from Forgejo"
            } else {
                "Missing write receipt. Verify the write in Forgejo before retrying."
            }
            .into());
        }
        if !key.is_empty() && key != "[]" {
            if !body[key].is_array() {
                return Err(format!("Expected a list in {key}"));
            }
            if !raw {
                data = body[key].take();
            }
        }
        if !all {
            return Ok(Response::Json(data));
        }
        let Value::Array(mut rows) = data else {
            return Err("Expected a list for paging".into());
        };
        if rows.is_empty() && more == Some(true) {
            return Err("Empty page with a continuation".into());
        }
        let done = rows.is_empty() || more == Some(false);
        if staged.len() + rows.len() > MAX_ITEMS {
            return Err("Forgejo output exceeds 100,000 items".into());
        }
        for row in &rows {
            bytes += crate::item(row.clone()).len() + 1;
            if bytes >= MAX_OUTPUT_BYTES {
                return Err("Forgejo output exceeds 16 MiB".into());
            }
        }
        staged.append(&mut rows);
        if done {
            return Ok(Response::Json(Value::Array(staged)));
        }
        page += 1;
        advance(&mut req, page)?;
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    fn simulate(
        op: &str,
        raw: bool,
        fetch: impl FnMut(&host::HttpRequest) -> Result<host::HttpResponse, String>,
    ) -> Result<Value, String> {
        let routes: Value = serde_json::from_str(include_str!("routes.json")).unwrap();
        let route = &routes[op];
        let config =
            json!({"allPages":true,"owner":"one","repository":"two","title":"Test","q":"a + b"});
        let req = crate::request(
            Url::parse("https://git.example/forge").unwrap(),
            route,
            &config,
            |name| Ok(config[name].clone()),
        )?;
        let Response::Json(data) = send(req, route, raw, &config, &mut 16, fetch)? else {
            panic!()
        };
        Ok(data)
    }

    fn reply(status: u16, body: &str) -> host::HttpResponse {
        host::HttpResponse {
            status,
            body: body.as_bytes().to_vec(),
            headers: vec![
                (
                    "Content-Type".into(),
                    "application/json; charset=utf-8".into(),
                ),
                ("Set-Cookie".into(), "canary".into()),
            ],
        }
    }

    #[test]
    fn validate_shape_in_both_modes_and_status_before_parsing() {
        for raw in [false, true] {
            for (op, data) in [
                ("issues", "{}"),
                ("repoSearch", r#"{"ok":false,"data":[]}"#),
                ("repoSearch", r#"{"ok":true}"#),
                ("ListActionRuns", r#"{"workflow_runs":null}"#),
                ("repository", "[]"),
            ] {
                assert!(simulate(op, raw, |_| Ok(reply(200, data))).is_err());
            }
            for code in [301, 304, 401, 403, 404, 409, 422, 429, 500, 503] {
                let err = simulate("issues", raw, |_| Ok(reply(code, "canary"))).unwrap_err();
                assert!(err.contains(&code.to_string()) && !err.contains("canary"));
            }
            let err = simulate("createIssue", raw, |_| Ok(reply(201, "bad"))).unwrap_err();
            assert!(err.contains("before retrying"));
            assert!(
                simulate("repository", raw, |_| {
                    let mut bad = reply(200, "{}");
                    bad.headers[0].1 = "text/html".into();
                    Ok(bad)
                })
                .is_err()
            );
        }
        let row = simulate("repository", true, |_| Ok(reply(200, "{}"))).unwrap();
        assert!(!row.to_string().contains("canary"));
    }

    #[test]
    fn pagination_stops_at_budget_or_inconsistent_continuation() {
        let mut calls = 0;
        let err = simulate("repoSearch", false, |req| {
            calls += 1;
            assert!(
                req.url
                    .starts_with("https://git.example/forge/api/v1/repos/search?q=a+%2B+b")
            );
            if calls > 1 {
                assert!(req.url.ends_with(&format!("&page={calls}")))
            }
            Ok(reply(200, r#"{"ok":true,"data":[1]}"#))
        })
        .unwrap_err();
        assert_eq!(calls, 16);
        assert!(err.contains("page 17"));
        for link in [
            "<https://other.invalid/?page=1>; rel=\"next\"",
            "<https://other.invalid/?page=2&page=2>; rel=next",
            "bad; rel=next",
        ] {
            assert!(next(&[("Link".into(), link.into())], 1).is_err());
        }
    }
}
