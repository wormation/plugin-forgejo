use serde_json::{Value, json};
use url::Url;
use wormation_plugin_sdk::guest_v3::{self as api, *};

const KIND: &str = "forgejo.repository";
const JSON_LIMIT: u32 = 2 * 1024 * 1024;
const FILE_LIMIT: u32 = 64 * 1024 * 1024;
const OPERATIONS: [(&str, &str); 6] = [
    ("issues", "List issues"),
    ("createIssue", "Create issue"),
    ("pullRequests", "List pull requests"),
    ("repository", "Get repository"),
    ("pullRequest", "Get pull request"),
    ("file", "Read repository file"),
];
struct Forgejo;

impl api::exports::wormation::node::node::Guest for Forgejo {
    fn descriptors() -> Vec<Descriptor> {
        let options: Vec<_> = OPERATIONS
            .iter()
            .map(|(value, label)| json!({"value":value,"label":label}))
            .collect();
        let fields = json!([
            {"name":"operation","label":"Operation","type":"select","options":options,"default":"issues","runtimeExpression":false},
            {"name":"baseUrl","label":"Forgejo instance URL","type":"string","required":true,"runtimeExpression":false,"placeholder":"https://git.example.org"},
            {"name":"owner","label":"Owner","type":"string","expression":true,"required":true},
            {"name":"repository","label":"Repository","type":"string","expression":true,"required":true},
            {"name":"number","label":"Pull request number","type":"string","expression":true,"required":true,"showIf":{"field":"operation","values":["pullRequest"]}},
            {"name":"filePath","label":"File path","type":"string","expression":true,"required":true,"showIf":{"field":"operation","values":["file"]}},
            {"name":"ref","label":"Ref (optional)","type":"string","expression":true,"showIf":{"field":"operation","values":["file"]}},
            {"name":"query","label":"Query parameters","type":"keyValue","templateKeyValues":true,"expression":true,"showIf":{"field":"operation","values":["issues","createIssue","pullRequests","repository","pullRequest"]}},
            {"name":"body","label":"JSON payload","type":"code","expression":true,"default":"{}","showIf":{"field":"operation","values":["createIssue"]}}
        ]);
        vec![Descriptor {kind:KIND.into(),display_name:"Forgejo".into(),category:"Integrations".into(),
            description:"Read repositories, files and pull requests or list and create issues.".into(),
            icon:"brand:forgejo".into(),inputs:vec!["main".into()],outputs:vec!["main".into()],
            dynamic_outputs:false,automatic_retry:true,requires:vec![Capability::BinaryDownload,Capability::Http,Capability::Expressions],
            config_schema:json!({"requiredHttpCredential":true,"forgeCredential":"forgejoApi","downloadEnvelope":true,"fields":fields}).to_string()}]
    }
    fn output_ports(_: String, _: String) -> Vec<String> {
        vec!["main".into()]
    }
    fn execute(kind: String, ctx: Context) -> Result<NodeResult, NodeError> {
        if kind != KIND || ctx.resumed {
            return Err(NodeError::Config(
                "Expected a fresh Forgejo invocation".into(),
            ));
        }
        let config: Value = serde_json::from_str(&ctx.config)
            .map_err(|_| NodeError::Config("Invalid configuration".into()))?;
        let (base, operation) = validate(&config).map_err(NodeError::Config)?;
        let mut rows = Vec::new();
        for port in ctx.inputs.iter().filter(|p| p.port == "main") {
            let items: Vec<serde::de::IgnoredAny> = serde_json::from_str(&port.items)
                .map_err(|_| NodeError::Config("Invalid input".into()))?;
            if items.len() > 16 {
                return Err(NodeError::Config(
                    "Forgejo accepts up to 16 items per invocation".into(),
                ));
            }
            for index in 0..items.len() {
                let source = Source {
                    port: "main".into(),
                    index: index as u32,
                };
                let result = request(base.clone(), operation, &config, |field| {
                    serde_json::from_str(&host::render(field, &source)?)
                        .map_err(|_| format!("Invalid {field}"))
                })
                .and_then(|req| {
                    if operation == "file" {
                        host::download(&req)
                    } else {
                        host::http_fetch(&req).and_then(envelope)
                    }
                });
                match result {
                    Ok(item) => rows.push(Outcome::Item(OutputItem {
                        port: "main".into(),
                        item,
                        origin: Some(source),
                    })),
                    Err(message) => {
                        rows.push(Outcome::Failure(ItemError {
                            origin: source,
                            message,
                        }));
                        if !ctx.collect_item_errors {
                            break;
                        }
                    }
                }
            }
        }
        Ok(NodeResult::Output(rows))
    }
}
api::export_v3!(Forgejo with_types_in api);

fn validate(config: &Value) -> Result<(Url, &str), String> {
    let op = config["operation"].as_str().unwrap_or("issues");
    if !OPERATIONS.iter().any(|(id, _)| *id == op) {
        return Err("select a supported operation".into());
    }
    let raw = config["baseUrl"]
        .as_str()
        .unwrap_or_default()
        .trim_end_matches('/');
    let url = Url::parse(raw).map_err(|_| "enter a valid API base URL")?;
    if url.scheme() != "https"
        || url.host_str().is_none()
        || raw.contains("{{")
        || raw.contains(['@', '?', '#', '\\', '%'])
        || raw.chars().any(char::is_whitespace)
        || raw.len() > 2048
        || !raw.split_once("://").is_some_and(|(_, rest)| {
            !rest.starts_with('/')
                && rest.split('/').skip(1).all(|s| {
                    !matches!(s, "" | "." | "..")
                        && s.len() <= 255
                        && s.bytes()
                            .all(|b| b.is_ascii_alphanumeric() || b"._-".contains(&b))
                })
        })
    {
        return Err(
            "Use a fixed HTTPS Forgejo instance URL without credentials, query or fragment".into(),
        );
    }
    for key in ["owner", "repository", "number"] {
        if (key != "number" || op == "pullRequest")
            && config[key].as_str().is_none_or(str::is_empty)
        {
            return Err(format!("fill in `{key}`"));
        }
    }
    if op == "file" && config["filePath"].as_str().is_none_or(str::is_empty) {
        return Err("enter a repository file path".into());
    }
    Ok((url, op))
}

fn text(value: &Value) -> String {
    match value {
        Value::Null => String::new(),
        Value::String(s) => s.clone(),
        other => other.to_string(),
    }
}

fn request(
    mut url: Url,
    operation: &str,
    config: &Value,
    render: impl Fn(&str) -> Result<Value, String>,
) -> Result<host::HttpRequest, String> {
    let method = if operation == "createIssue" {
        "POST"
    } else {
        "GET"
    };
    {
        let mut path = url.path_segments_mut().unwrap();
        path.pop_if_empty().extend(["api", "v1", "repos"]);
        let segment = |key| -> Result<String, String> {
            let value = text(&render(key)?);
            if matches!(value.as_str(), "" | "." | "..") {
                return Err("API path segments cannot be empty or dot segments".into());
            }
            Ok(value)
        };
        path.push(&segment("owner")?).push(&segment("repository")?);
        match operation {
            "issues" | "createIssue" => path.push("issues"),
            "pullRequests" => path.push("pulls"),
            "pullRequest" => path.push("pulls").push(&segment("number")?),
            "file" => path.push("raw"),
            "repository" => &mut path,
            _ => return Err("select a supported operation".into()),
        };
        if operation == "file" {
            let tail = text(&render("filePath")?);
            if tail.len() > 4096 || tail.split('/').count() > 64 {
                return Err("relative API paths allow up to 4096 bytes and 64 segments".into());
            }
            for part in tail.split('/') {
                if matches!(part, "" | "." | "..")
                    || part.contains('\\')
                    || part.chars().any(char::is_control)
                {
                    return Err(
                        "API file paths must be relative and cannot contain traversal segments"
                            .into(),
                    );
                }
                path.push(part);
            }
        }
    }
    if operation == "file" {
        if config["ref"].as_str().is_some_and(|v| !v.is_empty()) {
            let reference = text(&render("ref")?);
            if !reference.is_empty() {
                url.query_pairs_mut().append_pair("ref", &reference);
            }
        }
    } else if let Some(raw) = config["query"].as_array() {
        let rendered = render("query")?;
        let pairs = rendered
            .as_array()
            .filter(|a| a.len() == raw.len())
            .ok_or("Invalid query pairs")?;
        for (original, pair) in raw.iter().zip(pairs) {
            if original["name"]
                .as_str()
                .is_some_and(|s| !s.trim().is_empty())
            {
                url.query_pairs_mut()
                    .append_pair(&text(&pair["name"]), &text(&pair["value"]));
            }
        }
    }
    let mut req = host::HttpRequest {
        url: url.into(),
        method: method.into(),
        headers: vec![],
        body: None,
        timeout_ms: 30000,
        max_response_bytes: if operation == "file" {
            FILE_LIMIT
        } else {
            JSON_LIMIT
        },
    };
    if method == "POST" {
        let raw = if config["body"].is_string() {
            text(&render("body")?)
        } else {
            "{}".into()
        };
        let value: Value = if raw.trim().is_empty() {
            Value::Null
        } else {
            serde_json::from_str(&raw).map_err(|_| "body is not valid JSON")?
        };
        req.body = Some(value.to_string().into_bytes());
        req.headers
            .push(("content-type".into(), "application/json".into()));
    }
    Ok(req)
}

fn envelope(reply: host::HttpResponse) -> Result<String, String> {
    let body: Value = if reply.body.is_empty() {
        Value::Null
    } else {
        serde_json::from_slice(&reply.body).map_err(|_| "response is not valid JSON")?
    };
    if !(200..300).contains(&reply.status) {
        return Err(format!(
            "request failed with status {}: {}",
            reply.status,
            String::from_utf8_lossy(&reply.body)
                .chars()
                .take(500)
                .collect::<String>()
        ));
    }
    let mut headers = std::collections::BTreeMap::<String, String>::new();
    for (name, value) in reply.headers {
        headers
            .entry(name)
            .and_modify(|previous| {
                previous.push_str(", ");
                previous.push_str(&value);
            })
            .or_insert(value);
    }
    Ok(json!({"status":reply.status,"headers":headers,"body":body}).to_string())
}

#[cfg(test)]
mod tests {
    use super::*;
    fn build(config: Value) -> Result<host::HttpRequest, String> {
        let (base, op) = validate(&config)?;
        request(base, op, &config, |k| Ok(config[k].clone()))
    }
    fn fixture() -> Value {
        json!({"baseUrl":"https://git.example.org/sub/","owner":"a/b","repository":"r #","operation":"file","filePath":"dir/file %2F","ref":"feature/a +","query":[{"name":"bad","value":"ignored"}]})
    }
    #[test]
    fn nested_file() {
        let r = build(fixture()).unwrap();
        assert_eq!(
            r.url,
            "https://git.example.org/sub/api/v1/repos/a%2Fb/r%20%23/raw/dir/file%20%252F?ref=feature%2Fa+%2B"
        );
        assert_eq!(r.max_response_bytes, FILE_LIMIT);
        assert!(r.body.is_none());
    }
    #[test]
    fn invalid_paths() {
        for path in [
            "",
            "/a",
            "a//b",
            "a/..",
            "a/.",
            "a\\b",
            "a\nb",
            &"a/".repeat(65),
            &"b".repeat(4097),
        ] {
            let mut c = fixture();
            c["filePath"] = json!(path);
            assert!(build(c).is_err());
        }
    }
    #[test]
    fn fixed_instance() {
        for base in [
            "http://git.example",
            "https://x@y",
            "https://x/?a",
            "https://x/#f",
            "https://{{ $json.host }}",
            "https://x/../y",
        ] {
            let mut c = fixture();
            c["baseUrl"] = json!(base);
            assert!(build(c).is_err());
        }
    }
    #[test]
    fn create_defaults() {
        let mut c = fixture();
        c["operation"] = json!("createIssue");
        let r = build(c).unwrap();
        assert_eq!(r.method, "POST");
        assert!(r.url.ends_with("/issues?bad=ignored"));
        assert_eq!(r.body.unwrap(), b"{}");
    }
}
