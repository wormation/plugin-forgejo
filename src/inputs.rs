use crate::{FILE_LIMIT, JSON_LIMIT, host};
use serde_json::{Value, json};
use std::collections::BTreeSet;
use url::Url;

pub(super) fn segment(value: &str) -> Result<&str, String> {
    if matches!(value, "" | "." | "..")
        || value.contains(['\\', '/'])
        || value.chars().any(char::is_control)
    {
        return Err("Check the path for empty segments, slashes or traversal".into());
    }
    Ok(value)
}

pub(super) fn positive(value: &str, key: &str) -> Result<(), String> {
    if !value.bytes().all(|c| c.is_ascii_digit()) || !matches!(value.parse::<i64>(), Ok(1..)) {
        return Err(format!("Enter a positive decimal {key}"));
    }
    Ok(())
}

pub(super) fn value(input: Value, key: &str) -> Result<String, String> {
    match input {
        Value::String(s) => Ok(s),
        Value::Number(n) => Ok(n.to_string()),
        Value::Bool(v) => Ok(v.to_string()),
        _ => Err(format!("Enter a single value for {key}")),
    }
}

pub(super) fn query_value(param: &Value, key: &str, v: &str) -> Result<(), String> {
    if param.is_null() || v.chars().any(char::is_control) {
        return Err("Unsupported query parameter. Review Additional options.".into());
    }
    let options = if param["type"] == "array" {
        &param["items"]
    } else {
        param
    };
    for part in v.split(',') {
        if options["enum"]
            .as_array()
            .is_some_and(|allowed| !allowed.iter().any(|a| a == part))
        {
            return Err(format!("Select a supported {key}"));
        }
        if options["type"] == "integer" {
            if key == "limit" && part == "0" && options["minimum"] == 0 {
                continue;
            }
            if matches!(key, "page" | "limit" | "per_page" | "labels") {
                positive(part, key)?
            } else if part.parse::<i64>().is_err() {
                return Err(format!("Enter an integer for {key}"));
            }
        }
        if options["type"] == "boolean" && !matches!(part, "true" | "false") {
            return Err(format!("Choose true or false for {key}"));
        }
    }
    if v.contains(',')
        && (param["collectionFormat"] == "multi"
            || (param["type"] != "array"
                && (param["enum"].is_array() || param["type"] != "string")))
    {
        return Err(format!("Enter each {key} separately"));
    }
    Ok(())
}

fn issue(config: &Value, render: &impl Fn(&str) -> Result<Value, String>) -> Result<Value, String> {
    // Historical create bodies have no mode. An explicit selection always
    // wins over hidden fields retained by the editor.
    let payload = match config.get("payloadMode").map(|v| v.as_str().unwrap_or("")) {
        Some("fields") => false,
        Some("json") => true,
        None => config.get("resource").is_none() && config.get("body").is_some(),
        _ => return Err("Select Fields or JSON".into()),
    };
    let body = if payload {
        match render("body")? {
            Value::String(s) => serde_json::from_str(&s).map_err(|_| "Invalid issue JSON")?,
            v => v,
        }
    } else {
        let mut v = json!({"title":render("title")?});
        if config.get("description").is_some() {
            v["body"] = render("description")?;
        }
        v
    };
    if body["title"].as_str().is_none_or(|s| s.trim().is_empty()) {
        return Err("Enter the issue title".into());
    }
    for (name, v) in body.as_object().ok_or("Expected an issue object")? {
        let valid = match name.as_str() {
            "title" | "body" | "assignee" | "ref" => v.is_string(),
            "due_date" => v.is_null() || v.is_string(),
            "closed" => v.is_boolean(),
            "milestone" => v.as_i64().is_some_and(|n| n >= 0),
            "labels" => v
                .as_array()
                .is_some_and(|ids| ids.iter().all(|id| id.as_i64().is_some_and(|n| n > 0))),
            "assignees" => v
                .as_array()
                .is_some_and(|users| users.iter().all(Value::is_string)),
            _ => false,
        };
        if !valid {
            return Err("Check issue JSON field names and types".into());
        }
    }
    Ok(body)
}

pub(super) fn request(
    mut url: Url,
    route: &Value,
    config: &Value,
    render: impl Fn(&str) -> Result<Value, String>,
) -> Result<host::HttpRequest, String> {
    let read = |key: &str| -> Result<String, String> {
        if config.get(key).is_none() {
            return Err(format!("Fill in {key}"));
        }
        value(render(key)?, key)
    };
    let template = route["path"].as_str().ok_or("Unknown route")?;
    let repo = if template.contains("{owner}") {
        match config
            .get("address")
            .map(|mode| mode.as_str().unwrap_or(""))
            .unwrap_or("separate")
        {
            "separate" => (read("owner")?, read("repository")?),
            "combined" => {
                let pair = read("repo")?;
                let (owner, repo) = pair.split_once('/').ok_or("Enter owner/repository")?;
                (owner.to_owned(), repo.to_owned())
            }
            _ => return Err("Choose a repository input mode".into()),
        }
    } else {
        Default::default()
    };
    {
        let mut path = url.path_segments_mut().map_err(|_| "Invalid Forgejo URL")?;
        path.pop_if_empty().extend(["api", "v1"]);
        for token in template[1..].split('/') {
            match token {
                "{owner}" => {
                    path.push(segment(&repo.0)?);
                }
                "{repo}" => {
                    path.push(segment(&repo.1)?);
                }
                "{index}" | "{id}" => {
                    let name = if token == "{index}" {
                        "number"
                    } else {
                        "releaseId"
                    };
                    let id = read(name)?;
                    positive(&id, name)?;
                    path.push(&id);
                }
                "{filepath}" => {
                    let file = read("filePath")?;
                    if file.len() > 4096 || file.split('/').count() > 64 {
                        return Err("Use up to 64 segments and 4096 bytes".into());
                    }
                    for part in file.split('/') {
                        path.push(segment(part)?);
                    }
                }
                _ if token.contains('{') => return Err("Unsupported route parameter".into()),
                _ => {
                    path.push(token);
                }
            }
        }
    }
    let mut supplied = BTreeSet::new();
    let params = &route["query"];
    for key in [
        "q", "type", "state", "labels", "status", "ref", "page", "limit",
    ] {
        let spec = &params[key];
        let field = match key {
            "type" => "issueType",
            "labels" if spec["type"] == "array" => "labelId",
            _ => key,
        };
        if spec.is_null() || config.get(field).is_none() {
            continue;
        }
        let v = if matches!(field, "issueType" | "state" | "status") {
            config[field]
                .as_str()
                .ok_or("Select a literal filter")?
                .to_owned()
        } else {
            read(field)?
        };
        if v.is_empty() {
            continue;
        }
        query_value(spec, key, &v)?;
        supplied.insert(key);
        url.query_pairs_mut().append_pair(key, &v);
    }
    if !params["page"].is_null() && config.get("query").is_some() {
        let extra = render("query")?;
        let mut singletons = BTreeSet::new();
        for pair in extra.as_array().ok_or("Enter query pairs")? {
            let key = pair["name"].as_str().ok_or("Invalid query name")?;
            if key.trim().is_empty() {
                continue;
            }
            if supplied.contains(key)
                || (matches!(key, "page" | "limit") && !singletons.insert(key))
            {
                return Err("Remove duplicate filters from Additional options".into());
            }
            let v = value(pair["value"].clone(), "query")?;
            query_value(&params[key], key, &v)?;
            url.query_pairs_mut().append_pair(key, &v);
        }
    }
    let method = route["method"].as_str().ok_or("Missing method")?;
    let mut req = host::HttpRequest {
        url: url.into(),
        method: method.into(),
        headers: vec![],
        body: None,
        timeout_ms: 30000,
        max_response_bytes: if route["id"] == "repoGetRawFile" {
            FILE_LIMIT
        } else {
            JSON_LIMIT
        },
    };
    if method == "POST" {
        let body = match route["id"].as_str() {
            Some("issueCreateIssue") => issue(config, &render)?,
            Some("issueCreateComment") => {
                let message = read("message")?;
                if message.trim().is_empty() {
                    return Err("Enter a comment".into());
                }
                json!({"body":message})
            }
            _ => return Err("Unsupported write".into()),
        };
        let bytes = body.to_string().into_bytes();
        if bytes.len() > JSON_LIMIT as usize {
            return Err("Issue payload exceeds 2 MiB".into());
        }
        req.body = Some(bytes);
        req.headers
            .push(("content-type".into(), "application/json".into()));
    }
    Ok(req)
}
