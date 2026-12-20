use crate::{
    Context, FILE_LIMIT, JSON_LIMIT, NodeError, NodeResult, Response, Source, calls, host, inputs,
};
use serde_json::{Value, json};
use std::collections::BTreeSet;
use url::Url;

pub(super) fn protected(
    action: &str,
    target: &Value,
    ctx: &Context,
) -> Result<NodeResult, NodeError> {
    // The host substitutes the approved public target for the entire config,
    // checks this exact request, performs dispatch and owns the returned items.
    let field = |k: &str| target[k].as_str().unwrap_or_default();
    let action = if action == "scoped" {
        field("action")
    } else {
        action
    };
    let base = field("baseUrl");
    let root = format!("{base}/api/v1");
    let repo = format!("{root}/repos/{}/{}/actions", field("owner"), field("repo"));
    let name = field("name");
    let account = field("account");
    let endpoint = field("endpoint");
    let rpc = format!("{base}/api/actions/runner.v1.RunnerService");
    let (method, url, body) = match action {
        "verifyToken" => ("GET", format!("{root}/user"), Value::Null),
        "userVerifyGPGKey" => (
            "POST",
            format!("{root}/user/gpg_key_verify"),
            json!({"key_id":name}),
        ),
        "verifyOAuthClient" => (
            "POST",
            format!("{base}/login/oauth/introspect"),
            Value::Null,
        ),
        "userCreateOAuth2Application" | "userUpdateOAuth2Application" => {
            let body = json!({"name":name,"confidential_client":true,"redirect_uris":[endpoint]});
            let url = format!("{root}/user/applications/oauth2");
            if action == "userCreateOAuth2Application" {
                ("POST", url, body)
            } else {
                ("PATCH", format!("{url}/{account}"), body)
            }
        }
        "declareRepoRunner" | "declareUserRunner" | "declareOrgRunner" | "declareAdminRunner" => (
            "POST",
            format!("{rpc}/Declare"),
            json!({"version":"wormation","labels":[]}),
        ),
        "enrollRepoRunner" | "enrollUserRunner" | "enrollOrgRunner" | "enrollAdminRunner" => (
            "POST",
            format!("{rpc}/Register"),
            json!({"name":name,"version":"wormation","labels":[]}),
        ),
        "updateRepoSecret" => ("PUT", format!("{repo}/secrets/{name}"), json!({})),
        "registerRepoRunner" => ("POST", format!("{repo}/runners"), json!({"name":name})),
        "userCreateToken" => (
            "POST",
            format!("{root}/users/{}/tokens", field("account")),
            json!({"name":name,"scopes":target["scopes"]}),
        ),
        _ => {
            let invalid = || NodeError::Config("Unknown protected action".into());
            let route: Value =
                serde_json::from_str(crate::registry::route(action).ok_or_else(invalid)?)
                    .map_err(|_| invalid())?;
            if route["codec"] != "protected" {
                return Err(invalid());
            }
            let mut path = route["path"].as_str().ok_or_else(invalid)?.to_owned();
            for (key, value) in [
                ("org", field("owner")),
                ("owner", field("owner")),
                ("repo", field("repo")),
                ("username", account),
                ("user-id", account),
                ("repository-id", account),
                ("activity-id", name),
                ("id", name),
                ("name", name),
                ("secretname", name),
            ] {
                path = path.replace(&format!("{{{key}}}"), value);
            }
            let mut url = format!("{root}{path}");
            for key in ["page", "limit"] {
                if let Some(n) = target[key].as_u64().filter(|n| *n != 0) {
                    url.push(if url.contains('?') { '&' } else { '?' });
                    url.push_str(&format!("{key}={n}"));
                }
            }
            let method = match route["method"].as_str() {
                Some("GET") => "GET",
                Some("POST") => "POST",
                Some("PATCH") => "PATCH",
                Some("PUT") => "PUT",
                _ => return Err(invalid()),
            };
            let body = match action {
                "updateOrgSecret" | "updateUserSecret" | "repoEditGitHook" => json!({}),
                "registerOrgRunner" | "registerAdminRunner" | "registerUserRunner" => {
                    json!({"name":name})
                }
                "adminCreateUserAccessToken" => json!({"name":name,"scopes":target["scopes"]}),
                "adminCreateUser" => {
                    json!({"username":account,"email":field("email"),"must_change_password":true})
                }
                "adminEditUser" => json!({"must_change_password":true}),
                "repoAddPushMirror" => {
                    json!({"remote_address":endpoint,"remote_username":account,"interval":"8h0m0s","sync_on_commit":false})
                }
                "repoMigrate" => {
                    json!({"service":"git","clone_addr":endpoint,"auth_username":account,"repo_owner":field("owner"),"repo_name":field("repo"),"private":true})
                }
                _ if action.ends_with("CreateHook") || action.ends_with("EditHook") => {
                    let mut b =
                        json!({"active":false,"config":{"url":endpoint,"content_type":"json"}});
                    if method == "POST" {
                        b["type"] = json!("forgejo");
                    }
                    b
                }
                _ if method == "GET" || action.starts_with("activitypub") => Value::Null,
                _ => return Err(invalid()),
            };
            (method, url, body)
        }
    };
    let req = host::HttpRequest {
        method: method.into(),
        url,
        headers: vec![],
        body: (!body.is_null()).then(|| body.to_string().into_bytes()),
        timeout_ms: 30000,
        max_response_bytes: JSON_LIMIT,
    };
    for port in &ctx.inputs {
        let items: Vec<serde::de::IgnoredAny> = serde_json::from_str(&port.items)
            .map_err(|_| NodeError::Config("Invalid protected input".into()))?;
        for _ in items {
            host::http_fetch(&req).map_err(NodeError::Execution)?;
        }
    }
    Ok(NodeResult::Output(vec![]))
}

fn check(shape: &Value, v: &Value) -> bool {
    if shape["enum"]
        .as_array()
        .is_some_and(|options| !options.contains(v))
    {
        return false;
    }
    match shape["type"].as_str() {
        Some("object") => v.as_object().is_some_and(|obj| {
            shape["required"].as_array().is_none_or(|keys| {
                keys.iter()
                    .all(|key| obj.contains_key(key.as_str().unwrap_or("")))
            }) && obj.iter().all(|(k, val)| {
                if let Some(sub) = shape["properties"].get(k) {
                    // IssueLabelsOption declares items: {} and documents two
                    // homogeneous alternatives: positive IDs or names.
                    if k == "labels" && sub["items"] == json!({}) {
                        return val.as_array().is_some_and(|labels| {
                            labels.iter().all(|v| v.as_i64().is_some_and(|n| n > 0))
                                || labels
                                    .iter()
                                    .all(|v| v.as_str().is_some_and(|s| !s.trim().is_empty()))
                        });
                    }
                    (k == "due_date" && val.is_null()) || check(sub, val)
                } else {
                    shape
                        .get("additionalProperties")
                        .is_some_and(|s| check(s, val))
                }
            })
        }),
        Some("array") => v
            .as_array()
            .is_some_and(|items| items.iter().all(|item| check(&shape["items"], item))),
        Some("string") => v.is_string(),
        Some("boolean") => v.is_boolean(),
        Some("integer") => v.as_i64().is_some_and(|n| {
            shape["minimum"].as_i64().is_none_or(|min| n >= min)
                && shape["maximum"].as_i64().is_none_or(|max| n <= max)
        }),
        Some("number") => v.is_number(),
        _ => false,
    }
}

pub(super) struct Request<'a, F> {
    pub route: &'a Value,
    pub config: &'a Value,
    pub render: F,
}

impl<F: Fn(&str) -> Result<Value, String>> Request<'_, F> {
    fn read(&self, key: &str, shape: &Value) -> Result<Value, String> {
        let v = self
            .config
            .get(key)
            .ok_or_else(|| format!("Fill in {key}"))?;
        if shape["enum"].is_array() || shape["type"] == "boolean" {
            return Ok(v.clone());
        }
        (self.render)(key)
    }
    fn text(&self, key: &str) -> Result<String, String> {
        inputs::value(self.read(key, &Value::Null)?, key)
    }
    fn path(&self, url: &mut Url) -> Result<(), String> {
        let r = self.route;
        let mut path = url.path_segments_mut().map_err(|_| "Invalid instance")?;
        path.pop_if_empty().extend(["api", "v1"]);
        let address = if r["pathArgs"].get("repo").is_some() {
            Some(
                match self
                    .config
                    .get("address")
                    .map(Value::as_str)
                    .unwrap_or(Some("separate"))
                {
                    Some("combined") => {
                        let pair = self.text("repo")?;
                        let (owner, repo) = pair.split_once('/').ok_or("Enter owner/repository")?;
                        (owner.to_string(), repo.to_string())
                    }
                    Some("separate") => (self.text("owner")?, self.text("repository")?),
                    _ => return Err("Select a repository input".into()),
                },
            )
        } else {
            None
        };
        for token in r["path"].as_str().ok_or("Missing path")?[1..].split('/') {
            if !token.contains('{') {
                path.push(token);
                continue;
            }
            let mut segment = String::new();
            for arg in token.split('.') {
                let key = arg
                    .strip_prefix('{')
                    .and_then(|v| v.strip_suffix('}'))
                    .ok_or("Bad route")?;
                let shape = &r["pathArgs"][key];
                let value = match (&address, key) {
                    (Some((owner, _)), "owner" | "org") => owner.clone(),
                    (Some((_, repo)), "repo") => repo.clone(),
                    _ => {
                        let field = r["pathFields"][key].as_str().ok_or("Unknown path field")?;
                        inputs::value(self.read(field, shape)?, field)?
                    }
                };
                if shape["type"] == "integer" || key == "token" {
                    inputs::positive(&value, key)?;
                }
                if shape["enum"]
                    .as_array()
                    .is_some_and(|opts| !opts.iter().any(|v| v == &value))
                {
                    return Err(format!("Select a supported {key}"));
                }
                if matches!(
                    key,
                    "filepath" | "ref" | "branch" | "tag" | "archive" | "basehead"
                ) {
                    if value.len() > 4096 || value.split('/').count() > 64 {
                        return Err("Use up to 64 segments and 4096 bytes".into());
                    }
                    for part in value.split('/') {
                        inputs::segment(part)?;
                    }
                    if key == "filepath" {
                        path.extend(value.split('/'));
                        continue;
                    }
                } else {
                    inputs::segment(&value)?;
                }
                if !segment.is_empty() {
                    segment.push('.');
                }
                segment.push_str(&value);
            }
            if !segment.is_empty() {
                path.push(&segment);
            }
        }
        Ok(())
    }
    fn query(&self, url: &mut Url) -> Result<(), String> {
        let params = self.route["query"]
            .as_object()
            .ok_or("Unknown parameters")?;
        let upload = self.route["codec"] == "upload";
        let mut supplied = BTreeSet::new();
        for (key, shape) in params {
            let field = if upload && key == "name" {
                "filename"
            } else {
                self.route["queryFields"][key].as_str().unwrap_or(key)
            };
            if self.config.get(field).is_none() {
                continue;
            }
            let v = inputs::value(self.read(field, shape)?, key)?;
            if v.is_empty() {
                continue;
            }
            supplied.insert(key.as_str());
            if shape["collectionFormat"] == "multi" {
                for part in v.split(',') {
                    inputs::query_value(shape, key, part)?;
                    url.query_pairs_mut().append_pair(key, part);
                }
            } else {
                inputs::query_value(shape, key, &v)?;
                url.query_pairs_mut().append_pair(key, &v);
            }
        }
        let mut extra = BTreeSet::new();
        if !params.is_empty() && !upload && self.config.get("query").is_some() {
            for pair in (self.render)("query")?
                .as_array()
                .ok_or("Use query pairs")?
            {
                let key = pair["name"].as_str().ok_or("Invalid query name")?;
                if key.is_empty() {
                    continue;
                }
                let shape = params.get(key).ok_or("Unsupported query name")?;
                if supplied.contains(key)
                    || (!extra.insert(key.to_owned()) && shape["type"] != "array")
                {
                    return Err("Remove duplicate filters".into());
                }
                let v = inputs::value(pair["value"].clone(), "query")?;
                inputs::query_value(shape, key, &v)?;
                url.query_pairs_mut().append_pair(key, &v);
            }
        }
        for (key, shape) in params {
            if shape["required"] == true && !supplied.contains(key.as_str()) && !extra.contains(key)
            {
                return Err(format!("Fill in {key}"));
            }
        }
        Ok(())
    }
    fn payload(&self) -> Result<Value, String> {
        let r = self.route;
        let shape = &r["body"];
        let body = match self
            .config
            .get("payloadMode")
            .map(Value::as_str)
            .unwrap_or(Some("fields"))
        {
            Some("fields") => {
                let mut obj = json!({});
                for (key, field) in r["bodyFields"].as_object().ok_or("Invalid body fields")? {
                    let field = field.as_str().ok_or("Missing field")?;
                    if self.config.get(field).is_none() {
                        continue;
                    }
                    let part = &shape["properties"][key];
                    let mut v = self.read(field, part)?;
                    if let Some(text) = v.as_str() {
                        if text.is_empty() && (part["type"] == "boolean" || part["enum"].is_array())
                        {
                            continue;
                        }
                        if part["type"] == "integer" || part["type"] == "boolean" {
                            v = serde_json::from_str(text)
                                .map_err(|_| format!("Invalid value for {key}"))?;
                        }
                    }
                    obj[key] = v;
                }
                obj
            }
            Some("json") => {
                self.read(r["jsonField"].as_str().ok_or("Missing JSON field")?, shape)?
            }
            _ => return Err("Choose Fields or JSON".into()),
        };
        if !check(shape, &body) {
            return Err("Check required fields, names and types in the request body".into());
        }
        Ok(body)
    }
    fn prepare(&self, mut url: Url) -> Result<(host::HttpRequest, Option<Value>), String> {
        self.path(&mut url)?;
        self.query(&mut url)?;
        let r = self.route;
        let mut req = host::HttpRequest {
            method: r["method"].as_str().ok_or("Unknown method")?.into(),
            url: url.into(),
            headers: vec![],
            body: None,
            timeout_ms: 30000,
            max_response_bytes: JSON_LIMIT,
        };
        let mut file = None;
        let mut content_type = "application/json";
        match r["codec"].as_str() {
            Some("download") => req.max_response_bytes = FILE_LIMIT,
            Some("upload") => {
                req.max_response_bytes = 65536;
                let name = self.text("filename")?;
                inputs::segment(&name)?;
                let mode = if r["id"] == "repoCreateReleaseAttachment" {
                    self.config
                        .get("uploadMode")
                        .map(Value::as_str)
                        .unwrap_or(Some("form"))
                } else {
                    Some("form")
                };
                match mode {
                    Some("url") => {
                        let text = self.text("externalUrl")?;
                        let link = Url::parse(&text).map_err(|_| "Enter a public HTTPS link")?;
                        if link.scheme() != "https"
                            || !link.username().is_empty()
                            || link.password().is_some()
                            || link.query().is_some()
                            || link.fragment().is_some()
                            || text.chars().any(char::is_control)
                        {
                            return Err(
                                "Use a public HTTPS link without credentials, query or fragment"
                                    .into(),
                            );
                        }
                        content_type = "multipart/form-data; boundary=wormation-link";
                        req.body=Some(format!("--wormation-link\r\nContent-Disposition: form-data; name=\"external_url\"\r\n\r\n{link}\r\n--wormation-link--\r\n").into_bytes());
                    }
                    Some("raw") => {
                        file = Some(json!({"format":"raw","mediaType":"application/octet-stream"}))
                    }
                    Some("form") => {
                        let media = if self.config.get("mediaType").is_some() {
                            self.text("mediaType")?
                        } else {
                            "application/octet-stream".into()
                        };
                        file = Some(
                            json!({"format":"form-data","field":"attachment","filename":name,"mediaType":media}),
                        );
                    }
                    _ => return Err("Choose a supported upload mode".into()),
                }
            }
            _ if r["id"] == "renderMarkdownRaw" => {
                content_type = "text/plain";
                req.body = Some(self.text("markdown")?.into_bytes());
            }
            _ if r.get("body").is_some() => {
                req.body = Some(self.payload()?.to_string().into_bytes())
            }
            _ => {}
        }
        if let Some(body) = &req.body {
            if body.len() > JSON_LIMIT as usize {
                return Err("Request body exceeds 2 MiB".into());
            }
            req.headers
                .push(("content-type".into(), content_type.into()));
        }
        Ok((req, file))
    }
    pub fn run(
        &self,
        url: Url,
        raw: bool,
        source: &Source,
        binary: Option<&str>,
        budget: &mut usize,
    ) -> Result<Response, String> {
        let (req, file) = self.prepare(url)?;
        if let Some(metadata) = file {
            let id = binary.ok_or("Connect a file input with binary.id")?;
            calls::send(req, self.route, raw, self.config, budget, |req| {
                host::upload(req, source, id, &metadata.to_string())
            })
        } else {
            calls::send(req, self.route, raw, self.config, budget, host::http_fetch)
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{registry, validate};

    fn prepare(op: &str, mut config: Value) -> Result<host::HttpRequest, String> {
        let route: Value = serde_json::from_str(registry::route(op).unwrap()).unwrap();
        config["operation"] = json!(op);
        config["baseUrl"] = json!("https://git.example/forge");
        let (url, _, _) = validate(route["kind"].as_str().unwrap(), &config, &route)?;
        Request {
            route: &route,
            config: &config,
            render: |key: &str| Ok(config[key].clone()),
        }
        .prepare(url)
        .map(|p| p.0)
    }

    #[test]
    fn indexed_routes_match_every_contract() {
        let routes: Value = serde_json::from_str(include_str!("routes.json")).unwrap();
        for (op, route) in routes.as_object().unwrap() {
            let actual: Value = serde_json::from_str(registry::route(op).unwrap()).unwrap();
            assert_eq!(route, &actual);
        }
        assert!(registry::route("custom").is_none());
    }

    #[test]
    fn composite_and_tree_paths() {
        let mut cfg = json!({"address":"combined","repo":"team/tools","pathIndex":"9007199254740993","pathDiffType":"patch"});
        let req = prepare("repoDownloadPullDiffOrPatch", cfg.clone()).unwrap();
        assert_eq!(
            req.url,
            "https://git.example/forge/api/v1/repos/team/tools/pulls/9007199254740993.patch"
        );
        cfg["pathDiffType"] = json!("unknown");
        assert!(prepare("repoDownloadPullDiffOrPatch", cfg.clone()).is_err());
        cfg["pathFilepath"] = json!("src/a %2F.md");
        assert!(
            prepare("repoGetContents", cfg.clone())
                .unwrap()
                .url
                .ends_with("/contents/src/a%20%252F.md")
        );
        cfg["pathFilepath"] = json!("src/../file");
        assert!(prepare("repoGetContents", cfg).is_err());
    }

    #[test]
    fn advanced_options_do_not_replace_active_filters() {
        let mut cfg = json!({"filterSubjectType":"issue,pull","filterAll":"false","query":[
            {"name":"status-types","value":"unread"},{"name":"status-types","value":"read"}]});
        let req = prepare("notifyGetList", cfg.clone()).unwrap();
        assert!(req.url.ends_with(
            "?all=false&subject-type=issue&subject-type=pull&status-types=unread&status-types=read"
        ));
        for name in ["all", "subject-type", "sudo", "token", "access_token"] {
            cfg["query"][0]["name"] = json!(name);
            assert!(prepare("notifyGetList", cfg.clone()).is_err());
        }
    }

    #[test]
    fn revocation_accepts_only_numeric_ids() {
        let mut cfg = json!({"pathUsername":"fixture","pathToken":"7","confirm_userDeleteAccessToken":"userDeleteAccessToken"});
        assert!(
            prepare("userDeleteAccessToken", cfg.clone())
                .unwrap()
                .url
                .ends_with("/users/fixture/tokens/7")
        );
        for invalid in ["fixture-secret", "0", "../7", "-1"] {
            cfg["pathToken"] = json!(invalid);
            assert!(prepare("userDeleteAccessToken", cfg.clone()).is_err());
        }
    }

    #[test]
    fn confirmed_delete_has_a_typed_body() {
        let mut cfg = json!({"owner":"team","repository":"tools","pathIndex":"8","bodyIndexRequired":"9",
            "bodyOwnerRequired":"team","bodyRepoRequired":"other","confirm_issueRemoveIssueBlocking":"issueRemoveIssueDependencies"});
        let op = "issueRemoveIssueBlocking";
        assert!(prepare(op, cfg.clone()).is_err());
        cfg["confirm_issueRemoveIssueBlocking"] = json!(op);
        let req = prepare(op, cfg.clone()).unwrap();
        assert_eq!(req.method, "DELETE");
        assert_eq!(
            serde_json::from_slice::<Value>(&req.body.unwrap()).unwrap(),
            json!({"index":9,"owner":"team","repo":"other"})
        );
        cfg["bodyIndexRequired"] = json!("9.1");
        assert!(prepare(op, cfg).is_err());
    }

    #[test]
    fn field_and_json_modes_preserve_clears_and_reject_unknown_keys() {
        let mut cfg = json!({"owner":"team","repository":"tools","pathIndex":"2","bodyBody":"",
            "bodyAssignees":[],"bodyMilestone":"0","bodyUnsetDueDate":"false","confirm_issueEditIssue":"issueEditIssue",
            "payload_issueEditIssue":{"due_date":null}});
        let build = |c| {
            prepare("issueEditIssue", c)
                .map(|req| serde_json::from_slice::<Value>(&req.body.unwrap()).unwrap())
        };
        assert_eq!(
            build(cfg.clone()).unwrap(),
            json!({"body":"","assignees":[],"milestone":0,"unset_due_date":false})
        );
        cfg["payloadMode"] = json!("json");
        assert_eq!(build(cfg.clone()).unwrap(), json!({"due_date":null}));
        cfg["payload_issueEditIssue"]["unknown"] = json!("value");
        assert!(build(cfg).is_err());
    }

    #[test]
    fn validated_label_alternatives_and_nested_required_properties() {
        let mut cfg = json!({"owner":"team","repository":"tools","pathIndex":"42","confirm_issueAddLabel":"issueAddLabel"});
        for labels in [json!([]), json!(["help"]), json!([9007199254740993u64])] {
            cfg["bodyLabels"] = labels;
            assert!(prepare("issueAddLabel", cfg.clone()).is_ok());
        }
        for labels in [json!([true]), json!([0]), json!([7, "bug"])] {
            cfg["bodyLabels"] = labels;
            assert!(prepare("issueAddLabel", cfg.clone()).is_err());
        }
        cfg["confirm_repoChangeFiles"] = json!("repoChangeFiles");
        cfg["bodyFilesRequired"] = json!([{"operation":"create"}]);
        assert!(prepare("repoChangeFiles", cfg.clone()).is_err());
        cfg["bodyFilesRequired"][0]["path"] = json!("file.md");
        assert!(prepare("repoChangeFiles", cfg).is_ok());
    }
}
