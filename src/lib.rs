use serde_json::{Value, json};
use url::Url;
use wormation_plugin_sdk::guest_v3::{self as api, *};

const KIND: &str = "forgejo.repository";
const JSON_LIMIT: u32 = 2 * 1024 * 1024;
const FILE_LIMIT: u32 = 64 * 1024 * 1024;
const MAX_ITEMS: usize = 100_000;
const MAX_OUTPUT_BYTES: usize = 16 * 1024 * 1024;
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
            {"name":"body","label":"JSON payload","type":"code","expression":true,"default":"{}","showIf":{"field":"operation","values":["createIssue"]}},
            {"name":"useRawData","label":"Raw data (full response)","type":"boolean","widget":"checkbox","default":false,"runtimeExpression":false,
             "description":"Include status, headers and body in one item per request. By default, each list entry becomes an item.",
             "showIf":{"field":"operation","values":["issues","createIssue","pullRequests","repository","pullRequest"]}}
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
        if kind != KIND || ctx.resumed || ctx.batch.is_some() {
            return Err(NodeError::Config(
                "Expected a fresh Forgejo invocation".into(),
            ));
        }
        let config: Value = serde_json::from_str(&ctx.config)
            .map_err(|_| NodeError::Config("Invalid configuration".into()))?;
        let (base, operation, raw) = validate(&config).map_err(NodeError::Config)?;
        // This kind has no batch capability: all requests share one output budget.
        let mut output = Output::default();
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
                        host::download(&req).map(Response::Download)
                    } else {
                        host::http_fetch(&req).and_then(|reply| response(reply, raw))
                    }
                });
                match result {
                    Ok(response) => output.append(response, source)?,
                    Err(message) => {
                        output.rows.push(Outcome::Failure(ItemError {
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
        Ok(NodeResult::Output(output.rows))
    }
}
api::export_v3!(Forgejo with_types_in api);

fn validate(config: &Value) -> Result<(Url, &str, bool), String> {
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
    let full_response = match (op, config.get("useRawData")) {
        ("file", _) | (_, None) => false,
        (_, Some(Value::Bool(value))) => *value,
        _ => return Err("useRawData must be a boolean".into()),
    };
    Ok((url, op, full_response))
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

enum Response {
    Download(String),
    Json(Value),
}

fn response(reply: host::HttpResponse, raw: bool) -> Result<Response, String> {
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
    if !raw {
        return Ok(Response::Json(body));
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
    let mut envelope = json!({"status":reply.status,"headers":headers});
    envelope["body"] = body;
    Ok(Response::Json(envelope))
}

#[derive(Default)]
struct Output {
    rows: Vec<Outcome>,
    items: usize,
    bytes: usize,
}

impl Output {
    fn append(&mut self, response: Response, source: Source) -> Result<(), NodeError> {
        let count = match &response {
            Response::Json(Value::Array(entries)) => entries.len(),
            _ => 1,
        };
        if count > MAX_ITEMS - self.items {
            return Err(NodeError::Execution(
                "Forgejo output exceeds 100,000 items".into(),
            ));
        }
        match response {
            Response::Download(reference) => self.push(reference, source),
            Response::Json(Value::Array(entries)) => {
                for entry in entries {
                    self.push(item(entry), source.clone())?;
                }
                Ok(())
            }
            Response::Json(Value::Null) => self.push("{}".into(), source),
            Response::Json(value) => self.push(item(value), source),
        }
    }

    fn push(&mut self, item: String, source: Source) -> Result<(), NodeError> {
        // Count UTF-8 bytes after escaping, including commas and both array delimiters.
        self.bytes += item.len() + usize::from(self.items != 0);
        if self.bytes > MAX_OUTPUT_BYTES - 2 {
            return Err(NodeError::Execution("Forgejo output exceeds 16 MiB".into()));
        }
        self.items += 1;
        self.rows.push(Outcome::Item(OutputItem {
            port: "main".into(),
            item,
            origin: Some(source),
        }));
        Ok(())
    }
}

fn item(value: Value) -> String {
    if value.is_object() {
        value.to_string()
    } else {
        format!(r#"{{"value":{value}}}"#)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use api::exports::wormation::node::node::Guest;

    fn source(index: u32) -> Source {
        Source {
            port: "main".into(),
            index,
        }
    }

    fn reply(status: u16, body: &[u8]) -> host::HttpResponse {
        host::HttpResponse {
            status,
            body: body.to_vec(),
            headers: vec![("x-id".into(), "a".into()), ("x-id".into(), "b".into())],
        }
    }

    fn items(output: &Output) -> Vec<(u32, Value)> {
        output
            .rows
            .iter()
            .map(|row| {
                let Outcome::Item(row) = row else {
                    panic!("expected an item")
                };
                let origin = row.origin.as_ref().unwrap();
                assert_eq!(row.port, "main");
                assert_eq!(origin.port, "main");
                (origin.index, serde_json::from_str(&row.item).unwrap())
            })
            .collect()
    }

    #[test]
    fn static_output_control_is_only_for_json() {
        let schema: Value = serde_json::from_str(&Forgejo::descriptors()[0].config_schema).unwrap();
        let fields = schema["fields"].as_array().unwrap();
        let flag = fields.last().unwrap();
        assert_eq!(flag["name"], "useRawData");
        assert_eq!(flag["label"], "Raw data (full response)");
        assert_eq!(flag["type"], "boolean");
        assert_eq!(flag["widget"], "checkbox");
        assert_eq!(flag["default"], false);
        assert_eq!(flag["runtimeExpression"], false);
        assert_eq!(flag["showIf"]["field"], "operation");
        for (op, _) in OPERATIONS {
            let mut config = fixture();
            config["operation"] = json!(op);
            config["number"] = json!("2");
            let visible = flag["showIf"]["values"]
                .as_array()
                .unwrap()
                .contains(&json!(op));
            assert_eq!(visible, op != "file");
            assert!(!validate(&config).unwrap().2);
            for value in [true, false] {
                config["useRawData"] = json!(value);
                assert_eq!(validate(&config).unwrap().2, visible && value);
            }
            for value in [json!("false"), json!(null), json!(1), json!([]), json!({})] {
                config["useRawData"] = value;
                assert_eq!(validate(&config).is_err(), visible);
            }
        }
    }

    #[test]
    fn response_shapes_and_full_envelopes() {
        let issue = json!({"id":7,"body":"note","headers":[],"status":"open"});
        let page = json!({"items":[1,2],"next":"p"});
        for (body, expected) in [
            (issue.clone(), json!([issue])),
            (page.clone(), json!([page])),
            (
                json!([{"id":1},2,null,[3],2]),
                json!([{"id":1},{"value":2},{"value":null},{"value":[3]},{"value":2}]),
            ),
            (json!([]), json!([])),
            (json!(null), json!([{}])),
            (json!(false), json!([{"value":false}])),
            (json!("ok"), json!([{"value":"ok"}])),
            (json!(""), json!([{"value":""}])),
        ] {
            let bytes = serde_json::to_vec(&body).unwrap();
            let mut output = Output::default();
            output
                .append(response(reply(200, &bytes), false).unwrap(), source(4))
                .unwrap();
            assert_eq!(
                items(&output),
                expected
                    .as_array()
                    .unwrap()
                    .iter()
                    .cloned()
                    .map(|row| (4, row))
                    .collect::<Vec<_>>()
            );
            assert_eq!(output.bytes + 2, expected.to_string().len());
            let mut full = Output::default();
            full.append(response(reply(201, &bytes), true).unwrap(), source(4))
                .unwrap();
            assert_eq!(
                items(&full),
                [(
                    4,
                    json!({"status":201,"headers":{"x-id":"a, b"},"body":body})
                )]
            );
        }
    }

    #[test]
    fn no_content_and_failures() {
        for raw in [false, true] {
            let mut out = Output::default();
            out.append(response(reply(204, b""), raw).unwrap(), source(0))
                .unwrap();
            let expected = if raw {
                json!({"status":204,"headers":{"x-id":"a, b"},"body":null})
            } else {
                json!({})
            };
            assert_eq!(items(&out), [(0, expected)]);
            assert_eq!(
                response(reply(200, b"{"), raw).err().unwrap(),
                "response is not valid JSON"
            );
            assert!(
                response(reply(404, b"{}"), raw)
                    .err()
                    .unwrap()
                    .contains("404")
            );
        }
    }

    #[test]
    fn empty_inputs_and_duplicate_entries_retain_request_indices() {
        let mut output = Output::default();
        for (index, body) in [
            (0, json!([])),
            (1, json!([1, 1])),
            (15, json!({"number":42})),
        ] {
            output.append(Response::Json(body), source(index)).unwrap();
        }
        assert_eq!(
            items(&output),
            [
                (1, json!({"value":1})),
                (1, json!({"value":1})),
                (15, json!({"number":42}))
            ]
        );
    }

    #[test]
    fn count_checked_before_expansion_across_responses() {
        let mut output = Output::default();
        output
            .append(Response::Json(json!([1])), source(0))
            .unwrap();
        let overflow = Value::Array(vec![Value::Null; MAX_ITEMS]);
        assert!(
            matches!(output.append(Response::Json(overflow), source(1)), Err(NodeError::Execution(e)) if e.contains("100,000"))
        );
        assert_eq!(output.rows.len(), 1);
        output
            .append(
                Response::Json(Value::Array(vec![Value::Null; MAX_ITEMS - 2])),
                source(1),
            )
            .unwrap();
        output
            .append(Response::Json(json!([2])), source(2))
            .unwrap();
        output.append(Response::Json(json!([])), source(3)).unwrap();
        assert!(
            output
                .append(Response::Json(json!(null)), source(4))
                .is_err()
        );
    }

    #[test]
    fn serialized_bytes_include_escaping_separators_and_brackets() {
        let value = json!("é\n\"");
        let size = json!([{}, {"value":value}]).to_string().len();
        for extra in [0, 1] {
            let mut output = Output {
                bytes: MAX_OUTPUT_BYTES - size + extra,
                ..Default::default()
            };
            output.append(Response::Json(json!({})), source(0)).unwrap();
            let result = output.append(Response::Json(json!([value])), source(1));
            if extra == 0 {
                result.unwrap();
                assert_eq!(output.bytes + 2, MAX_OUTPUT_BYTES);
            } else {
                assert!(matches!(result, Err(NodeError::Execution(e)) if e.contains("16 MiB")));
            }
        }
    }

    #[test]
    fn byte_limit_is_shared_by_all_requests() {
        let body = serde_json::to_vec(&json!([{"id":"a".repeat(1_900_000)}])).unwrap();
        assert!(body.len() < JSON_LIMIT as usize);
        let mut output = Output::default();
        for index in 0..9 {
            let result = output.append(response(reply(200, &body), false).unwrap(), source(index));
            if index < 8 {
                result.unwrap();
            } else {
                assert!(matches!(result, Err(NodeError::Execution(e)) if e.contains("16 MiB")));
            }
        }
        assert_eq!(output.rows.len(), 8);
    }

    fn build(config: Value) -> Result<host::HttpRequest, String> {
        let (base, op, _) = validate(&config)?;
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

    #[test]
    fn response_selection_preserves_create_payload_and_query_order() {
        let mut config = fixture();
        config["operation"] = json!("createIssue");
        config["body"] = json!(r#"{"title":"Test","body":"note"}"#);
        config["query"] = json!([
            {"name":"labels","value":"a b"},
            {"name":"labels","value":"b+c"}
        ]);
        for raw in [true, false] {
            config["useRawData"] = json!(raw);
            let request = build(config.clone()).unwrap();
            assert_eq!(request.method, "POST");
            assert_eq!(
                request.url,
                "https://git.example.org/sub/api/v1/repos/a%2Fb/r%20%23/issues?labels=a+b&labels=b%2Bc"
            );
            assert_eq!(
                serde_json::from_slice::<Value>(&request.body.unwrap()).unwrap(),
                json!({"title":"Test","body":"note"})
            );
            assert_eq!(request.max_response_bytes, JSON_LIMIT);
            assert_eq!(request.timeout_ms, 30_000);
        }
    }
}
