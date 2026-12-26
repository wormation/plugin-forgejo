use serde_json::{Value, json};
use url::Url;
use wormation_plugin_sdk::guest_v3::{self as api, *};

mod calls;
mod inputs;
mod operations;
mod registry;
use inputs::request;

const KIND: &str = "forgejo.repository";
const COMMENTS: &str = "forgejo.comments";
const JSON_LIMIT: u32 = 2 * 1024 * 1024;
const FILE_LIMIT: u32 = 64 * 1024 * 1024;
const MAX_ITEMS: usize = 100_000;
const MAX_OUTPUT_BYTES: usize = 16 * 1024 * 1024;
struct Forgejo;

impl api::exports::wormation::node::node::Guest for Forgejo {
    fn descriptors() -> Vec<Descriptor> {
        registry::FORMS
            .iter()
            .map(|&(kind, name, mode, schema)| {
                let mut requires = vec![Capability::Http];
                match mode {
                    "download" => {
                        requires.extend([Capability::BinaryDownload, Capability::Expressions])
                    }
                    "upload" => {
                        requires.extend([Capability::BinaryUpload, Capability::Expressions])
                    }
                    "batch" => requires.extend([Capability::Batch, Capability::Expressions]),
                    "ordinary" => requires.push(Capability::Expressions),
                    _ => unreachable!("unknown generated execution mode"),
                }
                let description = match kind {
                    KIND => "Find repositories, triage issues, inspect builds and download files."
                        .into(),
                    COMMENTS => "Add one comment per incoming issue or pull request.".into(),
                    _ => format!(
                        "Choose an action in {name} and check its result before connecting a write."
                    ),
                };
                Descriptor {
                    kind: kind.into(),
                    display_name: name.into(),
                    category: "Integrations".into(),
                    description,
                    icon: "brand:forgejo".into(),
                    inputs: vec!["main".into()],
                    outputs: vec!["main".into()],
                    dynamic_outputs: false,
                    automatic_retry: false,
                    requires,
                    config_schema: schema.trim_end().into(),
                }
            })
            .collect()
    }
    fn output_ports(_: String, _: String) -> Vec<String> {
        vec!["main".into()]
    }
    fn execute(kind: String, ctx: Context) -> Result<NodeResult, NodeError> {
        let mode = registry::FORMS
            .iter()
            .find(|f| f.0 == kind)
            .ok_or_else(|| NodeError::Config("Unknown kind".into()))?
            .2;
        if ctx.resumed || ctx.batch.is_some() != (mode == "batch") {
            return Err(NodeError::Config(
                "Expected a fresh Forgejo invocation".into(),
            ));
        }
        let config: Value = serde_json::from_str(&ctx.config)
            .map_err(|_| NodeError::Config("Invalid configuration".into()))?;
        let key = config
            .get("operation")
            .and_then(Value::as_str)
            .unwrap_or("issues");
        if key == "userCurrentPostKey" {
            return Err(NodeError::Config(
                "Personal SSH key creation was retired in v3. Remove this step and manage keys in Forgejo account settings.".into(),
            ));
        }
        let route: Value = serde_json::from_str(
            registry::route(key)
                .ok_or_else(|| NodeError::Config("Select a supported operation".into()))?,
        )
        .expect("generated route");
        let (base, operation, raw) = validate(&kind, &config, &route).map_err(NodeError::Config)?;
        let route = &route;
        let mut budget = 16;
        let offset = ctx.batch.as_ref().map_or(0, |batch| batch.offset);
        let mut output = Output::default();
        for port in ctx.inputs.iter().filter(|p| p.port == "main") {
            #[derive(serde::Deserialize, Default)]
            struct File {
                id: Option<String>,
            }
            #[derive(serde::Deserialize)]
            struct Input {
                binary: Option<File>,
            }
            let items: Vec<Option<String>> = if mode == "upload" {
                serde_json::from_str::<Vec<Input>>(&port.items).map(|items| {
                    items
                        .into_iter()
                        .map(|item| item.binary.unwrap_or_default().id)
                        .collect()
                })
            } else {
                serde_json::from_str::<Vec<serde::de::IgnoredAny>>(&port.items)
                    .map(|items| vec![None; items.len()])
            }
            .map_err(|_| NodeError::Config("Invalid input".into()))?;
            if items.len() > 16 {
                return Err(NodeError::Config(
                    "Forgejo accepts up to 16 items per invocation".into(),
                ));
            }
            for (index, binary) in items.iter().enumerate() {
                let source = Source {
                    port: "main".into(),
                    index: offset + index as u32,
                };
                let render = |field: &str| {
                    serde_json::from_str(
                        &host::render(field, &source)
                            .map_err(|_| format!("Check the value or expression for {field}"))?,
                    )
                    .map_err(|_| format!("Invalid {field}"))
                };
                let result = if route["group"] == true {
                    operations::Request {
                        route,
                        config: &config,
                        render,
                    }
                    .run(
                        base.clone(),
                        raw,
                        &source,
                        binary.as_deref(),
                        &mut budget,
                    )
                } else {
                    request(base.clone(), route, &config, render).and_then(|req| {
                        calls::send(req, route, raw, &config, &mut budget, host::http_fetch)
                    })
                };
                match result {
                    Ok(response) => output.append(response, source)?,
                    Err(message) => {
                        output.rows.push(Outcome::Failure(ItemError {
                            origin: source,
                            message: format!("{operation}: {message}"),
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

fn validate<'a>(
    kind: &str,
    config: &'a Value,
    route: &Value,
) -> Result<(Url, &'a str, bool), String> {
    let op = config.get("operation").unwrap_or(&Value::Null);
    let op = if kind == KIND && config.get("operation").is_none() {
        "issues"
    } else {
        op.as_str().ok_or("Select an operation")?
    };
    if route["kind"] != kind
        || config
            .get("resource")
            .is_some_and(|r| *r != route["resource"])
    {
        return Err("select a supported operation".into());
    }
    let connection = &config["credential"];
    if connection["type"] != "connection" {
        return Err("Select the Forgejo connection required by this node".into());
    }
    let raw = connection["url"]
        .as_str()
        .ok_or("Select a Forgejo connection with an instance URL")?
        .trim_end_matches('/');
    let url = Url::parse(raw).map_err(|_| "Check the Forgejo connection URL")?;
    if url.scheme() != "https"
        || url.path().ends_with("/api/v1")
        || url.host_str().is_none()
        || raw.contains("{{")
        || raw.contains(['@', '?', '#', '\\', '%'])
        || raw.chars().any(|c| c.is_whitespace() || c.is_control())
        || raw.len() > 2048
        || !raw.split_once("://").is_some_and(|(_, rest)| {
            !rest.starts_with('/')
                && rest.split('/').skip(1).all(|s| {
                    !matches!(s, "" | "." | "..")
                        && s.len() <= 255
                        && s.bytes()
                            .all(|b| b.is_ascii_alphanumeric() || b"._-~".contains(&b))
                })
        })
    {
        return Err(
            "Use a fixed HTTPS Forgejo instance URL without credentials, query or fragment".into(),
        );
    }
    if route["confirm"] == true && config[format!("confirm_{op}")] != op {
        return Err("Confirm the selected action and verify the target".into());
    }
    let full_response = match (route["codec"] == "download", config.get("useRawData")) {
        (true, _) | (_, None) => false,
        (_, Some(Value::Bool(value))) => *value,
        _ => return Err("useRawData must be a boolean".into()),
    };
    Ok((url, op, full_response))
}

enum Response {
    Download(String),
    Json(Value),
}

fn response(reply: host::HttpResponse, raw: bool) -> Result<Response, String> {
    if !(200..300).contains(&reply.status) {
        return Err(calls::http_error(reply.status));
    }
    if reply.body.len() > JSON_LIMIT as usize {
        return Err("Forgejo JSON response exceeds 2 MiB".into());
    }
    let body: Value = if reply.body.is_empty() {
        Value::Null
    } else {
        serde_json::from_slice(&reply.body).map_err(|_| "response is not valid JSON")?
    };
    Ok(envelope(reply, body, raw))
}

fn envelope(reply: host::HttpResponse, body: Value, raw: bool) -> Response {
    if !raw {
        return Response::Json(body);
    }
    let mut headers = std::collections::BTreeMap::<String, String>::new();
    for (name, value) in reply.headers {
        if matches!(
            name.to_ascii_lowercase().as_str(),
            "set-cookie"
                | "set-cookie2"
                | "authorization"
                | "proxy-authorization"
                | "authentication-info"
                | "x-csrf-token"
        ) {
            continue;
        }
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
    Response::Json(envelope)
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
    fn retired_personal_key_creation_cannot_fall_back_to_another_action() {
        assert!(registry::route("userCurrentPostKey").is_none());
        let ctx = Context {
            node_id: "step".into(),
            run_id: "fixture".into(),
            config: json!({"operation":"userCurrentPostKey", "resource":"keys",
                           "confirm_userCurrentPostKey":"userCurrentPostKey"})
            .to_string(),
            batch: None,
            inputs: vec![],
            resumed: false,
            collect_item_errors: false,
        };
        assert!(matches!(
            Forgejo::execute("forgejo.identity".into(), ctx),
            Err(NodeError::Config(message)) if message.contains("retired in v3")
        ));
    }

    #[test]
    fn json_response_budget_includes_whitespace() {
        let mut bytes = vec![b' '; JSON_LIMIT as usize];
        bytes[..2].copy_from_slice(b"{}");
        assert!(response(reply(200, &bytes), false).is_ok());
        bytes.push(b' ');
        assert!(response(reply(200, &bytes), true).is_err());
    }

    #[test]
    fn declared_lookups_round_trip_through_sdk() {
        for descriptor in Forgejo::descriptors() {
            let schema: Value = serde_json::from_str(&descriptor.config_schema).unwrap();
            let mut form = schema.clone();
            if let Some(routes) = form.as_object_mut().unwrap().remove("lookups") {
                for (field, route) in routes.as_object().unwrap() {
                    form = wormation_plugin_sdk::forms::with_lookup(form, field, route.clone())
                        .unwrap_or_else(|e| panic!("{}.{field}: {e}", descriptor.kind));
                }
                assert_eq!(form, schema);
            }
        }
    }

    #[test]
    fn static_output_control_is_only_for_json() {
        for descriptor in Forgejo::descriptors() {
            let schema = serde_json::from_str(&descriptor.config_schema).unwrap();
            wormation_plugin_sdk::forms::schema(schema).unwrap();
            assert!(!descriptor.automatic_retry);
        }
        let routes: Value = serde_json::from_str(include_str!("routes.json")).unwrap();
        let schema: Value = serde_json::from_str(&Forgejo::descriptors()[0].config_schema).unwrap();
        let fields = schema["fields"].as_array().unwrap();
        let flag = fields.last().unwrap();
        assert_eq!(flag["name"], "useRawData");
        assert_eq!(flag["label"], "Raw data (full response)");
        assert_eq!(flag["type"], "boolean");
        assert_eq!(flag["widget"], "checkbox");
        assert_eq!(flag["default"], false);
        assert_eq!(flag["runtimeExpression"], false);
        for (op, route) in routes.as_object().unwrap() {
            if route["kind"] != KIND {
                continue;
            }
            let mut config = fixture();
            config["operation"] = json!(op);
            config["number"] = json!("2");
            let visible = flag["showIf"]["operation"]
                .as_array()
                .unwrap()
                .contains(&json!(op));
            assert_eq!(visible, op != "file");
            assert!(!validate(KIND, &config, route).unwrap().2);
            for value in [true, false] {
                config["useRawData"] = json!(value);
                assert_eq!(validate(KIND, &config, route).unwrap().2, visible && value);
            }
            for value in [json!("false"), json!(null), json!(1), json!([]), json!({})] {
                config["useRawData"] = value;
                assert_eq!(validate(KIND, &config, route).is_err(), visible);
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
        let route: Value =
            serde_json::from_str(registry::route(config["operation"].as_str().unwrap()).unwrap())
                .unwrap();
        let (base, _, _) = validate(KIND, &config, &route)?;
        request(base, &route, &config, |k| Ok(config[k].clone()))
    }
    fn fixture() -> Value {
        json!({"credential":{"type":"connection","url":"https://git.example.org/sub/"},"owner":"a","repository":"r #","operation":"file","filePath":"dir/file %2F","ref":"feature/a +","query":[{"name":"bad","value":"ignored"}]})
    }
    #[test]
    fn nested_file() {
        let mut config = fixture();
        config["baseUrl"] = json!("https://stale.example.org");
        let r = build(config).unwrap();
        assert_eq!(
            r.url,
            "https://git.example.org/sub/api/v1/repos/a/r%20%23/raw/dir/file%20%252F?ref=feature%2Fa+%2B"
        );
        assert_eq!(r.max_response_bytes, FILE_LIMIT);
        assert!(r.body.is_none());
    }
    #[test]
    fn requires_the_plugin_connection_even_with_a_legacy_url() {
        for credential in [
            Value::Null,
            json!("saved-id"),
            json!({"type":"connection"}),
            json!({"type":"httpBearer","url":"https://git.example.org"}),
            json!({"type":"forgejoApi","url":"https://git.example.org"}),
        ] {
            let mut config = fixture();
            config["baseUrl"] = json!("https://git.example.org");
            config["credential"] = credential;
            assert!(build(config).is_err());
        }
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
    fn combined_address_and_visible_issue_mode_are_authoritative() {
        let mut c = json!({"credential":{"type":"connection","url":"https://git.example.org/forge"},"resource":"issues",
            "operation":"createIssue","address":"combined","repo":"team/tools",
            "owner":"stale","repository":"ignored","body":"{\"title\":\"hidden\"}",
            "title":"visible","description":""});
        let req = build(c.clone()).unwrap();
        assert_eq!(
            req.url,
            "https://git.example.org/forge/api/v1/repos/team/tools/issues"
        );
        assert_eq!(
            serde_json::from_slice::<Value>(&req.body.unwrap()).unwrap(),
            json!({"title":"visible","body":""})
        );
        for bad in [
            "team", "a/b/c", "../tools", "team/", "/tools", "a\\b/c", "a/\nb",
        ] {
            c["repo"] = json!(bad);
            assert!(build(c.clone()).is_err());
        }
    }

    #[test]
    fn additional_options_preserve_repeated_values_and_reject_collisions() {
        let mut c = json!({"credential":{"type":"connection","url":"https://git.example.org"},"operation":"pullRequests",
            "owner":"team","repository":"tools","limit":"0","query":[
                {"name":"labels","value":"9007199254740993"},{"name":"labels","value":"2"}]});
        assert!(
            build(c.clone())
                .unwrap()
                .url
                .ends_with("?limit=0&labels=9007199254740993&labels=2")
        );
        c["labelId"] = json!("7");
        assert!(build(c.clone()).is_err());
        for bad in ["sudo", "access_token", "token", "limit", "unsupported"] {
            c["query"] = json!([{"name":bad,"value":"3"}]);
            assert!(build(c.clone()).is_err());
        }
    }
    #[test]
    fn fixed_instance() {
        for base in [
            "https://git.example/forge/api/v1/",
            "http://git.example",
            "https://x@y",
            "https://x/?a",
            "https://x/#f",
            "https://{{ $json.host }}",
            "https://x/../y",
        ] {
            let mut c = fixture();
            c["credential"]["url"] = json!(base);
            assert!(build(c).is_err());
        }
    }
    #[test]
    fn create_requires_title_and_ignores_hidden_query() {
        let mut c = fixture();
        c["operation"] = json!("createIssue");
        assert!(build(c.clone()).is_err());
        c["title"] = json!("Build failed");
        let r = build(c).unwrap();
        assert_eq!(r.method, "POST");
        assert!(r.url.ends_with("/issues"));
        assert_eq!(r.body.unwrap(), br#"{"title":"Build failed"}"#);
    }

    #[test]
    fn response_selection_preserves_create_payload_and_hides_list_filters() {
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
                "https://git.example.org/sub/api/v1/repos/a/r%20%23/issues"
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
