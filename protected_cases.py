"""Independent Forgejo golden requests for scoped worker operations."""

import base64
import datetime
import email.utils
import hashlib
import json
import re
import uuid

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa

from examples import BASE

TOKEN = "fixture-forgejo-catalog-sentinel"
SECRET = "fixture-protected-secret-sentinel"
ISSUED = "fixture-issued-sentinel"
REGISTRATION = "fixture-registration-sentinel"
UUID = "63da4d4b-5ed1-4f20-a4de-9bf0e1168c6a"
REMOTE = "https://git.example.org/remote/tools.git"
ROOT = "/forge/api/v1"
RUNNER = "/forge/api/actions/runner.v1.RunnerService/"
SCOPE = {
    "repo": "/repos/team/tools",
    "org": "/orgs/team",
    "user": "/user",
    "admin": "/admin",
}
TARGET = {
    "repo": {"owner": "team", "repo": "tools"},
    "org": {"owner": "team"},
    "user": {},
    "admin": {},
}
PAGE = {"page": 2, "limit": 5}
QUERY = "?page=2&limit=5"


class Actor:
    url = "https://sender.example.org/api/v1/activitypub/user-id/4"

    def __init__(self):
        private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        self.public = private.public_key()
        self.encoded = base64.b64encode(
            private.private_bytes(
                serialization.Encoding.DER,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption(),
            )
        ).decode()
        self.signatures = []

    def verify(self, method, path, headers, raw, expected):
        assert headers["Host"] == "git.example.org"
        assert email.utils.parsedate_to_datetime(headers["Date"]).tzinfo
        names = "(request-target) date host"
        message = f"(request-target): {method.lower()} {path}\ndate: {headers['Date']}\nhost: git.example.org"
        if method == "POST":
            assert headers["Content-Type"] == "application/activity+json"
            body = json.loads(raw)
            if body["type"] == "Like":
                assert datetime.datetime.fromisoformat(body.pop("startTime")).tzinfo
            if body["type"] == "Follow":
                assert (
                    uuid.UUID(
                        body.pop("id").removeprefix(self.url + "/follows/")
                    ).version
                    == 4
                )
            assert body == expected
            digest = (
                "SHA-256=" + base64.b64encode(hashlib.sha256(raw).digest()).decode()
            )
            assert headers["Digest"] == digest
            names += " digest"
            message += "\ndigest: " + digest
        else:
            assert not raw and "digest" not in headers
        prefix = f'keyId="{self.url}#main-key",algorithm="rsa-sha256",headers="{names}",signature="'
        match = re.fullmatch(
            re.escape(prefix) + r'([A-Za-z0-9+/=]+)"', headers["Signature"]
        )
        assert match
        self.signatures.append(match[1])
        self.public.verify(
            base64.b64decode(match[1], validate=True),
            message.encode(),
            padding.PKCS1v15(),
            hashes.SHA256(),
        )


def check(
    api,
    call,
    plugin,
    kinds,
    binding,
    dedicated,
    basic,
    secret,
    run,
    credential,
    sent,
    actor,
):
    actor_key = credential(
        "forgejoActor", baseUrl=BASE, actor=actor.url, privateKey=actor.encoded
    )
    challenge = "c" * 64
    signature = (
        "-----BEGIN PGP SIGNATURE-----\n\n" + SECRET + "\n-----END PGP SIGNATURE-----\n"
    )
    key_id = "0123456789ABCDEF"
    captured = None

    def destination(config):
        response = call(
            "PluginService/ListProtectedBindings", installation=plugin["installation"]
        )
        clean(response)
        return next(
            b["destination"]
            for b in response["bindings"]
            if b["id"] == config["binding"] and b["state"] == "filled"
        )

    def clean(data):
        assert not any(
            v in str(data)
            for v in (
                SECRET,
                ISSUED,
                TOKEN,
                UUID,
                REGISTRATION,
                ISSUED[-8:],
                challenge,
                actor.encoded,
                *actor.signatures,
            )
        )

    def deny(fn):
        try:
            fn()
        except RuntimeError as err:
            clean(err)
            return
        raise AssertionError("Unexpected authorization")

    def execute(
        group,
        action,
        target,
        method,
        path,
        body,
        status,
        reply,
        expected,
        *,
        key=dedicated,
        source="",
        auth="token " + TOKEN,
        headers=None,
        repeat=False,
    ):
        kind = kinds["forgejo." + group]
        fields = binding(kind, action, key, source, **target)
        if action == "adminListUserAccessTokens":
            deny(lambda: api.run(call, kind, dict(fields, useRawData=True), [{}]))
        data = run(
            kind, fields, method, path, body, status, reply, auth, headers or {}, repeat
        )
        clean(data)
        assert data["status"] == "succeeded", (action, data.get("error"))
        assert json.loads(data.get("itemsJson", "[]")) == expected, action
        return fields

    def get(group, action, target, path, payload, expected, **kwargs):
        return execute(
            group,
            action,
            target,
            "GET",
            ROOT + path,
            None,
            200,
            payload,
            expected,
            **kwargs,
        )

    def declare(scope, key):
        target = dict(TARGET[scope], name="builder")
        if scope == "org":
            deny(
                lambda: binding(
                    kinds["forgejo.declarations"],
                    "declareOrgRunner",
                    key,
                    owner="other",
                    name="builder",
                )
            )
        execute(
            "declare" if scope == "repo" else "declarations",
            "declare" + scope.capitalize() + "Runner",
            target,
            "POST",
            RUNNER + "Declare",
            {"version": "wormation", "labels": []},
            200,
            {"runner": {"id": "7", "uuid": UUID, "token": ISSUED}},
            [{"id": 7, "declared": True}],
            key=key,
            auth=None,
            headers={
                "X-Runner-UUID": UUID,
                "X-Runner-Token": ISSUED,
                "Connect-Protocol-Version": "1",
            },
        )

    def exercise(op):
        nonlocal captured
        if op.startswith("activitypub"):
            resource = op.removeprefix("activitypub")
            target = {"endpoint": actor.url}
            path = "/activitypub/"
            if resource.startswith("Instance"):
                path += "actor"
            else:
                target["account"] = "7"
                path += (
                    "repository-id/7"
                    if resource.startswith("Repository")
                    else "user-id/7"
                )
            if resource.endswith("Inbox"):
                verb = {
                    "RepositoryInbox": "Like",
                    "PersonInbox": "Follow",
                    "InstanceActorInbox": "Announce",
                }[resource]
                body = {
                    "@context": "https://www.w3.org/ns/activitystreams",
                    "type": verb,
                    "object": BASE + "/api/v1" + path,
                    "actor": actor.url,
                }
                status = 202 if verb == "Follow" else 204
                execute(
                    "inbox",
                    op,
                    target,
                    "POST",
                    ROOT + path + "/inbox",
                    body,
                    status,
                    {"status": "Accepted"} if status == 202 else b"",
                    [{"status": status}],
                    key=actor_key,
                    auth=None,
                )
                return
            if resource.endswith(("Feed", "Outbox")):
                path += "/outbox"
                kind = "OrderedCollection"
            elif "Activity" in resource:
                target["name"] = "9"
                path += "/activities/9"
                kind = "Note"
                if resource.endswith("Activity"):
                    path += "/activity"
                    kind = "Create"
            else:
                kind = resource
            row = {"id": BASE + "/api/v1" + path, "type": kind}
            reply = dict(row, content=SECRET)
            expected = [row]
            if kind == "OrderedCollection":
                expected = []
                if resource == "PersonFeed":
                    note = actor.url + "/activities/11"
                    reply["orderedItems"] = [{"id": note, "content": SECRET}] * 2
                    expected = [{"id": note, "activityId": "11"}] * 2
            if resource == "InstanceActorOutbox":
                deny(
                    lambda: binding(
                        kinds["forgejo.actorreads"],
                        op,
                        actor_key,
                        endpoint=actor.url + "5",
                    )
                )
            get(
                "actorreads",
                op,
                target,
                path,
                reply,
                expected,
                key=actor_key,
                auth=None,
            )
        elif op == "getActionsRun":
            job = credential("forgejoJob", baseUrl=BASE, token=TOKEN)
            cfg = get(
                "job",
                op,
                {},
                "/actions/run",
                {"id": 7, "event_payload": SECRET},
                [{"id": 7}],
                key=job,
            )
            call.sql(
                f"UPDATE credentials SET created_at=now()-interval '16 minutes' WHERE id='{job}'"
            )
            before = len(sent)
            data = api.run(call, kinds["forgejo.job"], cfg, [{}])
            clean(data)
            assert data["status"] == "failed" and len(sent) == before
        elif op == "getVerificationToken":
            captured = destination(
                get(
                    "challenge",
                    op,
                    {"name": key_id},
                    "/user/gpg_key_token",
                    challenge.encode(),
                    [{"captured": True}],
                )
            )
        elif op == "userVerifyGPGKey":
            assert captured
            target = {"name": key_id, "challenge": captured}

            def proof(c):
                return credential(
                    "protectedValue",
                    "Proof " + c[:1] + " ",
                    value=json.dumps({"challenge": c, "armored_signature": signature}),
                )

            source = proof(challenge)
            kind = kinds["forgejo.proof"]
            deny(
                lambda: binding(
                    kind, op, dedicated, source, **dict(target, name="A" * 16)
                )
            )
            mismatch = binding(kind, op, dedicated, proof("a" * 64), **target)
            before = len(sent)
            data = api.run(call, kind, mismatch, [{}])
            clean(data)
            assert data["status"] == "failed" and len(sent) == before
            execute(
                "proof",
                op,
                target,
                "POST",
                ROOT + "/user/gpg_key_verify",
                {"key_id": key_id, "armored_signature": signature},
                200,
                {"id": 7, "key_id": key_id, "verified": True},
                [{"id": 7, "verified": True}],
                source=source,
            )
        elif op.endswith("OAuth2Application"):
            target = {"name": "sample", "endpoint": "https://git.example.org/callback"}
            body = {
                "name": "sample",
                "confidential_client": True,
                "redirect_uris": [target["endpoint"]],
            }
            create = op == "userCreateOAuth2Application"
            if not create:
                target["account"] = "7"
            cfg = execute(
                "oauthclient",
                op,
                target,
                "POST" if create else "PATCH",
                ROOT + "/user/applications/oauth2" + ("" if create else "/7"),
                body,
                201 if create else 200,
                dict(body, id=7, client_id=UUID, client_secret=ISSUED),
                [{"id": 7, "captured": True}],
            )
            auth = "Basic " + base64.b64encode((UUID + ":" + ISSUED).encode()).decode()
            execute(
                "clientcheck",
                "verifyOAuthClient",
                {"name": "sample"},
                "POST",
                "/forge/login/oauth/introspect",
                b"token=wormation-validation",
                200,
                {"active": False},
                [{"authenticated": True}],
                key=destination(cfg),
                auth=auth,
            )
        elif op in ("updateOrgSecret", "updateUserSecret"):
            scope = "org" if op == "updateOrgSecret" else "user"
            execute(
                "scopedsecrets",
                op,
                dict(TARGET[scope], name="CI_KEY"),
                "PUT",
                ROOT + SCOPE[scope] + "/actions/secrets/CI_KEY",
                {"data": SECRET},
                204,
                b"",
                [{"status": 204, "target": "CI_KEY"}],
                source=secret,
            )
        elif op in ("adminListUserAccessTokens", "userGetTokens"):
            admin = op.startswith("admin")
            row = {
                "id": 7,
                "token_last_eight": ISSUED[-8:],
                "sha1": ISSUED,
                "name": SECRET,
            }
            get(
                "admintokens" if admin else "tokens",
                op,
                dict(PAGE, account="fixture"),
                ("/admin" if admin else "") + "/users/fixture/tokens" + QUERY,
                [row, row],
                [{"id": 7}, {"id": 7}],
                key=dedicated if admin else basic,
                auth="token " + TOKEN
                if admin
                else "Basic "
                + base64.b64encode(("fixture:" + TOKEN).encode()).decode(),
                repeat=admin,
            )
        elif op == "adminCreateUserAccessToken":
            body = {"name": "review", "scopes": ["read:user"]}
            cfg = execute(
                "issuance",
                op,
                dict(body, account="fixture"),
                "POST",
                ROOT + "/admin/users/fixture/tokens",
                body,
                201,
                {"id": 7, "sha1": ISSUED},
                [{"id": 7, "captured": True}],
            )
            get(
                "verify",
                "verifyToken",
                {},
                "/user",
                {"id": 7},
                [{"id": 7}],
                key=destination(cfg),
                auth="token " + ISSUED,
            )
        elif op.endswith("RegistrationToken"):
            scope = op.split("Get")[0]
            route = (
                SCOPE[scope]
                + (
                    "/runners"
                    if op == "adminGetRegistrationToken"
                    else "/actions/runners"
                )
                + "/registration-token"
            )
            target = dict(TARGET[scope], name="builder")
            cfg = get(
                "registration",
                op,
                target,
                route,
                {"token": REGISTRATION},
                [{"captured": True}],
            )
            key = destination(cfg)
            deny(
                lambda: binding(
                    kinds["forgejo.enroll"],
                    "enroll" + scope.capitalize() + "Runner",
                    key,
                    **dict(target, name="other"),
                )
            )
            cfg = execute(
                "enroll",
                "enroll" + scope.capitalize() + "Runner",
                target,
                "POST",
                RUNNER + "Register",
                {
                    "name": "builder",
                    "version": "wormation",
                    "labels": [],
                    "token": REGISTRATION,
                },
                200,
                {"runner": {"id": "7", "uuid": UUID, "token": ISSUED}},
                [{"id": 7, "captured": True}],
                key=key,
                auth=None,
                headers={"Connect-Protocol-Version": "1"},
            )
            declare(scope, destination(cfg))
        elif op.startswith("register"):
            scope = op[8:-6].lower()
            cfg = execute(
                "registrationdirect",
                op,
                dict(TARGET[scope], name="builder"),
                "POST",
                ROOT + SCOPE[scope] + "/actions/runners",
                {"name": "builder"},
                201,
                {"id": 7, "uuid": UUID, "token": ISSUED},
                [{"id": 7, "captured": True}],
            )
            declare(scope, destination(cfg))
        elif op in ("adminCreateUser", "adminEditUser"):
            create = op == "adminCreateUser"
            target = {"account": "example"}
            body = {"password": SECRET, "must_change_password": True}
            if create:
                target["email"] = "example@example.test"
                body.update(username="example", email=target["email"])
            execute(
                "passwords",
                op,
                target,
                "POST" if create else "PATCH",
                ROOT + "/admin/users" + ("" if create else "/example"),
                body,
                201 if create else 200,
                {"id": 7, "login": "example", "password": SECRET},
                [{"id": 7}],
                source=secret,
            )
        elif "GitHook" in op:
            path = SCOPE["repo"] + "/hooks/git"
            row = {"name": "pre-receive", "is_active": True}
            payload = dict(row, content=SECRET)
            if op == "repoListGitHooks":
                get("gitinfo", op, TARGET["repo"], path, [payload], [row])
            else:
                target = dict(TARGET["repo"], name=row["name"])
                path += "/pre-receive"
                if op == "repoEditGitHook":
                    execute(
                        "script",
                        op,
                        target,
                        "PATCH",
                        ROOT + path,
                        {"content": SECRET},
                        200,
                        payload,
                        [row],
                        source=secret,
                    )
                else:
                    get("gitinfo", op, target, path, payload, [row])
        elif "Hook" in op:
            scope = next(s for s in SCOPE if op.startswith(s))
            path = SCOPE[scope] + "/hooks"
            row = {"id": 7, "active": False}
            payload = dict(row, config={"secret": SECRET}, authorization_header=ISSUED)
            if "List" in op:
                items = [] if scope == "admin" else [payload, payload]
                get(
                    "hookinfo",
                    op,
                    dict(TARGET[scope], **PAGE),
                    path + QUERY,
                    items,
                    [row] * len(items),
                )
            elif "Get" in op:
                get(
                    "hookinfo",
                    op,
                    dict(TARGET[scope], name="7"),
                    path + "/7",
                    payload,
                    [row],
                )
            else:
                create = "Create" in op
                target = dict(
                    TARGET[scope], endpoint="https://git.example.org/callback"
                )
                body = {
                    "active": False,
                    "config": {
                        "url": target["endpoint"],
                        "content_type": "json",
                        "secret": SECRET,
                    },
                }
                if create:
                    body["type"] = "forgejo"
                else:
                    target["name"] = "7"
                execute(
                    "webhooks",
                    op,
                    target,
                    "POST" if create else "PATCH",
                    ROOT + path + ("" if create else "/7"),
                    body,
                    201 if create else 200,
                    payload,
                    [row],
                    source=secret,
                )
        elif op == "repoMigrate":
            target = dict(TARGET["repo"], account="importer", endpoint=REMOTE)
            execute(
                "migration",
                op,
                target,
                "POST",
                ROOT + "/repos/migrate",
                {
                    "service": "git",
                    "clone_addr": REMOTE,
                    "auth_username": "importer",
                    "auth_password": SECRET,
                    "repo_owner": "team",
                    "repo_name": "tools",
                    "private": True,
                },
                201,
                {"id": 7, "private": True, "full_name": "team/tools", "url": SECRET},
                [{"id": 7}],
                source=secret,
            )
        elif "PushMirror" in op:
            path = SCOPE["repo"] + "/push_mirrors"
            row = {"remote_name": "remote_mirror_example", "sync_on_commit": False}
            payload = dict(row, last_error=SECRET, remote_address=ISSUED)
            if op == "repoAddPushMirror":
                target = dict(TARGET["repo"], account="mirror", endpoint=REMOTE)
                deny(
                    lambda: binding(
                        kinds["forgejo.pushmirror"],
                        op,
                        dedicated,
                        secret,
                        **dict(target, endpoint="https://other.example.org/unapproved"),
                    )
                )
                execute(
                    "pushmirror",
                    op,
                    target,
                    "POST",
                    ROOT + path,
                    {
                        "remote_address": REMOTE,
                        "remote_username": "mirror",
                        "remote_password": SECRET,
                        "interval": "8h0m0s",
                        "sync_on_commit": False,
                    },
                    200,
                    payload,
                    [row],
                    source=secret,
                )
            elif op == "repoListPushMirrors":
                get(
                    "mirrorinfo",
                    op,
                    dict(TARGET["repo"], **PAGE),
                    path + QUERY,
                    [payload],
                    [row],
                )
            else:
                get(
                    "mirrorinfo",
                    op,
                    dict(TARGET["repo"], name=row["remote_name"]),
                    path + "/" + row["remote_name"],
                    payload,
                    [row],
                )
        else:
            raise AssertionError(op)

    return exercise


def mixed_workers(call, activate, capability="host:protected-forgejo-v2"):
    legacy = str(uuid.uuid4())
    call.sql(f"""SET wormation.behavior_epoch='1'; SET wormation.plugin_protocol='0.3.0';
                SET wormation.plugin_dev_builds='1';
                INSERT INTO worker_registrations SELECT (jsonb_populate_record(w,
                jsonb_build_object('instance_id','{legacy}','worker_id','old-worker',
                'node_capabilities',array_remove(node_capabilities,'{capability}')))).*
                FROM worker_registrations w WHERE NOT stopped LIMIT 1""")
    try:
        activate()
    except RuntimeError as err:
        assert "upgrade all live workers" in str(err)
    else:
        raise AssertionError("Mixed fleet accepted")
    finally:
        call.sql(f"DELETE FROM worker_registrations WHERE instance_id='{legacy}'")
