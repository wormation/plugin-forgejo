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

fn decode(route: &Value, reply: host::HttpResponse, raw: bool) -> Result<Response, String> {
    let status = reply.status;
    let codec = route["codec"].as_str().ok_or("Unknown response format")?;
    let id = route["id"].as_str().unwrap_or_default();
    if codec == "predicate"
        && (status == 204
            || status == 404
                && matches!(
                    id,
                    "orgIsMember" | "orgIsPublicMember" | "repoPullRequestIsMerged"
                ))
    {
        return Ok(crate::envelope(
            reply,
            if raw {
                Value::Null
            } else {
                Value::Bool(status == 204)
            },
            raw,
        ));
    }
    if !route["status"]
        .as_array()
        .is_some_and(|codes| codes.iter().any(|v| *v == status))
    {
        return Err(http_error(status));
    }
    let shape = &route["responses"][status.to_string()];
    if matches!(id, "getSigningKey" | "repoSigningKey")
        && status == 200
        && reply.body.is_empty()
        && !reply
            .headers
            .iter()
            .any(|(name, _)| name.eq_ignore_ascii_case("content-type"))
    {
        // Forgejo returns an empty 200 without Content-Type when no GPG key is configured.
        return Ok(crate::envelope(reply, Value::String(String::new()), raw));
    }
    if reply.body.is_empty() && shape == "unspecified" {
        return response(reply, raw);
    }
    let mut media = reply
        .headers
        .iter()
        .filter(|(k, _)| k.eq_ignore_ascii_case("content-type"));
    let mime = media
        .next()
        .map(|(_, v)| {
            v.split(';')
                .next()
                .unwrap_or_default()
                .trim()
                .to_ascii_lowercase()
        })
        .unwrap_or_default();
    let expected = match codec {
        "logs" => matches!(mime.as_str(), "text/plain" | "application/x-ndjson"),
        "text" | "jsonld" => route["media"]
            .as_array()
            .is_some_and(|values| values.iter().any(|v| v == &mime)),
        _ => mime == "application/json",
    };
    if !expected || media.next().is_some() {
        return Err("Unexpected Forgejo response media type".into());
    }
    if matches!(codec, "text" | "logs") {
        let text = std::str::from_utf8(&reply.body).map_err(|_| "Invalid response encoding")?;
        let body = if mime == "application/x-ndjson" && !raw {
            let mut rows = vec![];
            for line in text.lines() {
                if rows.len() == MAX_ITEMS {
                    return Err("Too many log records".into());
                }
                rows.push(serde_json::from_str(line).map_err(|_| "Malformed log record")?);
            }
            Value::Array(rows)
        } else {
            Value::String(text.to_owned())
        };
        return Ok(crate::envelope(reply, body, raw));
    }
    let Response::Json(mut data) = response(reply, raw)? else {
        unreachable!()
    };
    let body = if raw { &mut data["body"] } else { &mut data };
    if matches!(id, "repoSearch" | "userSearch" | "teamSearch") && body["ok"] != true {
        return Err("Forgejo reported a failed search".into());
    }
    let key = route["collection"].as_str().unwrap_or_default();
    // These list endpoints serialize nil slices as JSON null on Forgejo 17.
    // Preserve the wire value in raw mode and stop the direct branch.
    if key == "[]"
        && body.is_null()
        && matches!(
            id,
            "adminGetActionRunJobs"
                | "adminSearchRunJobs"
                | "orgSearchRunJobs"
                | "repoSearchRunJobs"
                | "userSearchRunJobs"
                | "issueGetCommentsAndTimeline"
                | "issueGetIssueReactions"
                | "repoGetIssueTemplates"
                | "issueGetCommentReactions"
        )
    {
        if !raw {
            data = Value::Array(Vec::new());
        }
        return Ok(Response::Json(data));
    }
    if key == "[]" && !body.is_array() {
        return Err("Expected a list from Forgejo".into());
    }
    if key.is_empty()
        && ((shape == "object"
            && !(body.is_object() || id == "repoGetContents" && body.is_array()))
            || shape == "boolean" && !body.is_boolean())
    {
        return Err("Unexpected Forgejo response shape".into());
    }
    if !key.is_empty() && key != "[]" {
        if !body[key].is_array() {
            return Err(format!("Expected a list in {key}"));
        }
        if !raw {
            data = body[key].take();
        }
    }
    Ok(Response::Json(data))
}

pub(super) fn send(
    mut req: host::HttpRequest,
    route: &Value,
    raw: bool,
    config: &Value,
    budget: &mut usize,
    mut fetch: impl FnMut(&host::HttpRequest) -> Result<host::HttpResponse, String>,
) -> Result<Response, String> {
    let binary = route["codec"] == "download";
    let paged =
        req.method == "GET" && !route["query"]["page"].is_null() && route["collection"].is_string();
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
    let first = page;
    let mut tree_total = None;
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
        let mut more = if all && (200..300).contains(&reply.status) {
            next(&reply.headers, page)?
        } else {
            None
        };
        if all && route["id"] == "GetTree" && reply.status == 200 {
            #[derive(serde::Deserialize)]
            struct Tree {
                total_count: u64,
            }
            let total = serde_json::from_slice::<Tree>(&reply.body)
                .map_err(|_| "Missing tree total")?
                .total_count;
            if tree_total.replace(total).is_some_and(|v| v != total) {
                return Err("Tree size changed while paging".into());
            }
        }
        let Response::Json(data) = decode(route, reply, raw).map_err(|err| {
            if req.method == "GET" || err.starts_with("Forgejo HTTP ") {
                err
            } else {
                "Unexpected write receipt. Verify it in Forgejo before retrying.".into()
            }
        })?
        else {
            unreachable!()
        };
        if !all {
            return Ok(Response::Json(data));
        }
        let Value::Array(mut rows) = data else {
            return Err("Expected a list for paging".into());
        };
        if first == 1
            && let Some(total) = tree_total
        {
            let count = (staged.len() + rows.len()) as u64;
            if count > total || more.is_some_and(|v| v != (count < total)) {
                return Err("Inconsistent tree continuation".into());
            }
            more = Some(count < total);
        }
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
    fn only_explicit_negative_predicates_treat_a_missing_record_as_false() {
        for (name, negative) in [
            ("orgIsMember", true),
            ("repoPullRequestIsMerged", true),
            ("repoCheckFlag", false),
            ("userCheckFollowing", false),
            ("issues", false),
        ] {
            let route: Value = serde_json::from_str(crate::registry::route(name).unwrap()).unwrap();
            let result = decode(&route, reply(404, "private message"), false);
            if negative {
                assert!(matches!(result, Ok(Response::Json(Value::Bool(false)))));
            } else {
                assert!(result.err().unwrap().contains("404"));
            }
        }
    }

    #[test]
    fn observed_write_receipts_keep_status_and_shape_checks() {
        let routes: Value = serde_json::from_str(include_str!("routes.json")).unwrap();
        assert_eq!(
            decode(&routes["repoCreateKey"], reply(401, "canary"), false)
                .err()
                .unwrap(),
            http_error(401)
        );
        for op in ["adminRemoveRuleFromQuotaGroup", "unlinkPackage"] {
            assert!(matches!(decode(&routes[op], reply(204, ""), true),
                Ok(Response::Json(row)) if row["status"]==204 && row["body"].is_null()));
        }
        for op in [
            "issueRemoveIssueBlocking",
            "issueRemoveIssueDependencies",
            "repoTransfer",
            "repoApplyDiffPatch",
        ] {
            assert!(
                matches!(decode(&routes[op], reply(201, r#"{"id":7}"#), false),
                Ok(Response::Json(row)) if row["id"]==7)
            );
            assert!(decode(&routes[op], reply(201, "[]"), true).is_err());
            assert!(decode(&routes[op], reply(204, ""), false).is_err());
        }
        assert!(decode(&routes["repository"], reply(201, "{}"), true).is_err());
    }

    #[test]
    fn empty_forgejo_responses_are_route_specific() {
        let routes: Value = serde_json::from_str(include_str!("routes.json")).unwrap();
        let jobs = &routes["repoSearchRunJobs"];
        assert!(
            matches!(decode(jobs, reply(200, "null"), false), Ok(Response::Json(rows)) if rows==json!([]))
        );
        assert!(
            matches!(decode(jobs, reply(200, "null"), true), Ok(Response::Json(row)) if row["body"].is_null())
        );
        assert!(decode(&routes["issues"], reply(200, "null"), false).is_err());
        let mut empty = reply(200, "");
        empty.headers.clear();
        assert!(
            matches!(decode(&routes["getSigningKey"], empty, false), Ok(Response::Json(v)) if v=="")
        );
        let mut bad = reply(200, "html");
        bad.headers.clear();
        assert!(decode(&routes["repoSigningKey"], bad, false).is_err());
    }

    #[test]
    fn actor_accepts_profiled_json_ld_only_on_its_own_route() {
        let routes: Value = serde_json::from_str(include_str!("routes.json")).unwrap();
        let actor = &routes["activitypubInstanceActor"];
        let mime = r#"application/ld+json; profile="https://www.w3.org/ns/activitystreams""#;
        let response = |body: &str| {
            let mut r = reply(200, body);
            r.headers[0].1 = mime.into();
            r
        };
        for raw in [false, true] {
            let body =
                r#"{"type":"Application","id":"https://git.example/api/v1/activitypub/actor"}"#;
            for r in [response(body), reply(200, body)] {
                let Response::Json(row) = decode(actor, r, raw).unwrap() else {
                    panic!()
                };
                assert_eq!(
                    if raw { &row["body"] } else { &row },
                    &serde_json::from_str::<Value>(body).unwrap()
                );
            }
            let mut duplicate = response(body);
            duplicate.headers.push(("Content-Type".into(), mime.into()));
            assert!(decode(actor, duplicate, raw).is_err());
            let mut html = response(body);
            html.headers[0].1 = "text/html".into();
            assert!(decode(actor, html, raw).is_err());
            assert!(decode(actor, response("{"), raw).is_err());
            assert!(decode(&routes["repository"], response(body), raw).is_err());
        }
    }

    #[test]
    fn log_media_and_partial_status_are_checked_before_projection() {
        let route: Value =
            serde_json::from_str(crate::registry::route("repoGetActionJobLogs").unwrap()).unwrap();
        let log = |text: &str, status, raw| {
            let mut r = reply(status, text);
            r.headers[0].1 = "application/x-ndjson; charset=UTF-8".into();
            decode(&route, r, raw)
        };
        let text = "{\"n\":1}\n{\"n\":1}\n";
        assert!(
            matches!(log(text,206,false),Ok(Response::Json(rows)) if rows==json!([{"n":1},{"n":1}]))
        );
        assert!(
            matches!(log(text,206,true),Ok(Response::Json(row)) if row["body"]==text && row["status"]==206)
        );
        assert!(log("{", 200, false).is_err());
        assert!(log("{", 403, false).err().unwrap().contains("403"));
        assert!(decode(&route, reply(200, "{}"), false).is_err());
    }

    #[test]
    fn tree_total_ends_paging_even_when_forgejo_keeps_truncated_true() {
        let route: Value =
            serde_json::from_str(crate::registry::route("GetTree").unwrap()).unwrap();
        let req = host::HttpRequest {
            url: "https://git.example/forge/api/v1/repos/a/b/git/trees/main?per_page=1".into(),
            method: "GET".into(),
            body: None,
            headers: vec![],
            timeout_ms: 30000,
            max_response_bytes: crate::JSON_LIMIT,
        };
        let mut count = 0;
        let data = send(
            req,
            &route,
            false,
            &json!({"allPages":true}),
            &mut 16,
            |req| {
                count += 1;
                if count == 2 {
                    assert!(req.url.ends_with("per_page=1&page=2"));
                }
                Ok(reply(
                    200,
                    &json!({"tree":[count],"truncated":true,"total_count":2}).to_string(),
                ))
            },
        );
        assert!(matches!(data,Ok(Response::Json(rows)) if rows==json!([1,2])));
        assert_eq!(count, 2);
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
