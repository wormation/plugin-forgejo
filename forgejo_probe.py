"""Verify ambiguous contracts only on a fresh, loopback-only Forgejo fixture."""

import base64
import json
import secrets
import subprocess
import urllib.error
import urllib.request

from catalog import VERSION

IMAGE = "codeberg.org/forgejo/forgejo@sha256:c983feb402213102f5e07dc75df515722ec6f43dc4bef2416cee34d49a699cf7"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def docker(*args):
    return subprocess.check_output(["docker", *args], text=True, timeout=100).strip()


def verify(container):
    address = docker("port", container, "3000/tcp")
    assert address.startswith("127.0.0.1:") and address[10:].isdigit()
    root = f"http://{address}/api/v1"
    client = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    # The disposable container's health check verifies /api/v1/version.
    with client.open(root + "/version", timeout=5) as reply:
        assert json.load(reply)["version"] == VERSION
    password = secrets.token_urlsafe(32)
    docker(
        "exec",
        container,
        "forgejo",
        "admin",
        "user",
        "create",
        "--username",
        "fixture",
        "--email",
        "fixture@example.test",
        "--password",
        password,
        "--must-change-password=false",
        "--admin",
    )
    basic = "Basic " + base64.b64encode(f"fixture:{password}".encode()).decode()

    def call(method, path, status=200, body=None, media="application/json"):
        req = urllib.request.Request(
            root + path,
            method=method,
            headers={"Authorization": basic, "Content-Type": media},
            data=body
            if isinstance(body, bytes) or body is None
            else json.dumps(body).encode(),
        )
        try:
            with client.open(req, timeout=10) as reply:
                assert reply.status == status, (path, reply.status)
                raw = reply.read(2 * 1024 * 1024 + 1)
                assert len(raw) <= 2 * 1024 * 1024
                print(method, path, reply.status, reply.headers.get_content_type())
                data = (
                    json.loads(raw)
                    if reply.headers.get_content_type()
                    in (
                        "application/json",
                        "application/ld+json",
                        "application/activity+json",
                    )
                    and raw
                    else raw
                )
                return data, reply.headers
        except urllib.error.HTTPError as error:
            if status == 400 and error.code == 400:
                return json.loads(error.read(1024)), error.headers
            raise RuntimeError(f"{method} {path}: HTTP {error.code}") from None

    project = "/repos/fixture/tools"
    user, _ = call("GET", "/user")
    assert user["login"] == "fixture"
    call(
        "POST",
        "/user/repos",
        201,
        {"name": "tools", "private": True, "auto_init": True, "default_branch": "main"},
    )
    repos, _ = call("GET", "/user/repos")
    assert repos[0]["full_name"] == "fixture/tools"
    info, _ = call("GET", project)
    assert info["owner"]["login"] == "fixture"
    search, _ = call("GET", "/repos/search?q=tools")
    assert search["ok"] and search["data"][0]["full_name"] == "fixture/tools"
    branches, _ = call("GET", project + "/branches?page=1&limit=25")
    assert branches[0]["name"] == "main"
    call("GET", project + "/labels?page=1&limit=25")
    raw, _ = call("GET", project + "/raw/README.md?ref=main")
    assert isinstance(raw, bytes) and raw
    for i in range(2):
        issue, _ = call(
            "POST", project + "/issues", 201, {"title": f"Task {i}", "body": "sample"}
        )
        assert issue["body"] == "sample" and issue["number"] == i + 1
        comment, _ = call(
            "POST", project + f"/issues/{i + 1}/comments", 201, {"body": "Review"}
        )
        assert comment["body"] == "Review"
    rows, h = call("GET", project + "/issues?type=issues&state=open&limit=1&page=1")
    assert len(rows) == 1 and "next" in h.get("Link", "")
    rows, h = call("GET", project + "/issues?type=issues&state=open&limit=1&page=2")
    assert len(rows) == 1 and "next" not in h.get("Link", "")
    pulls, _ = call("GET", project + "/pulls")
    assert pulls == []
    runs, _ = call("GET", project + "/actions/runs?status=failure")
    assert runs["workflow_runs"] == []
    tasks, _ = call("GET", project + "/actions/tasks")
    assert tasks["workflow_runs"] == []
    contents, _ = call("GET", project + "/contents")
    assert any(entry["name"] == "README.md" for entry in contents)
    readme, _ = call("GET", project + "/contents/README.md")
    assert base64.b64decode(readme["content"]) == raw
    content = base64.b64encode(b"Hello!").decode()
    call("POST", project + "/contents/src/guide.md", 201, {"content": content})
    folder, _ = call("GET", project + "/contents/src")
    assert [entry["name"] for entry in folder] == ["guide.md"]
    tree, _ = call("GET", project + "/git/trees/main?page=1&per_page=1")
    assert len(tree["tree"]) == 1 and tree["truncated"]
    end, _ = call("GET", project + "/git/trees/main?page=2&per_page=1")
    assert len(end["tree"]) == 1 and end["tree"] != tree["tree"]
    assert end["truncated"] and end["total_count"] == 2
    topics, _ = call("GET", project + "/topics")
    assert topics["topics"] == []
    call("PUT", project + "/topics/workflow", 204)
    topics, _ = call("GET", project + "/topics")
    assert topics["topics"] == ["workflow"]
    found, _ = call("GET", "/topics/search?q=workflow")
    assert "topics" in found
    call(
        "POST", project + "/wiki/new", 201, {"title": "Home", "content_base64": content}
    )
    revisions, _ = call("GET", project + "/wiki/revisions/Home?page=1")
    assert len(revisions["commits"]) == 1
    release, _ = call(
        "POST",
        project + "/releases",
        201,
        {"tag_name": "v1", "name": "First", "target_commitish": "main"},
    )
    latest, _ = call("GET", project + "/releases/latest")
    assert latest["id"] == release["id"]
    path = project + f"/releases/{latest['id']}/assets"
    assets, _ = call("GET", path)
    assert assets == []
    binary = bytes(range(256))
    call("POST", path + "?name=raw.bin", 201, binary, "application/octet-stream")
    boundary = "WormationProbe314"
    for filename, key, content in [
        ("form.bin", "attachment", binary),
        ("link.txt", "external_url", b"https://example.org/release.txt"),
    ]:
        disposition = f'Content-Disposition: form-data; name="{key}"'
        if key == "attachment":
            disposition += (
                f'; filename="{filename}"\r\nContent-Type: application/octet-stream'
            )
        payload = (
            f"--{boundary}\r\n{disposition}\r\n\r\n".encode()
            + content
            + f"\r\n--{boundary}--\r\n".encode()
        )
        call(
            "POST",
            path + "?name=" + filename,
            201,
            payload,
            "multipart/form-data; boundary=" + boundary,
        )
        if key == "attachment":
            # Issue assets use the instance attachment type allowlist.
            note = b"review notes"
            issue_part = (
                payload.replace(binary, note)
                .replace(b"form.bin", b"review.txt")
                .replace(b"application/octet-stream", b"text/plain")
            )
            for suffix in (
                "/issues/2/assets",
                f"/issues/comments/{comment['id']}/assets",
            ):
                asset, _ = call(
                    "POST",
                    project + suffix + "?name=review.txt",
                    201,
                    issue_part,
                    "multipart/form-data; boundary=" + boundary,
                )
                assert asset["size"] == len(note) and asset["name"] == "review.txt"
                stored, _ = call("GET", project + suffix)
                assert [entry["id"] for entry in stored] == [asset["id"]]
    assets, _ = call("GET", path)
    assert {a["name"] for a in assets} == {"raw.bin", "form.bin", "link.txt"}
    assert all(a["size"] == len(binary) for a in assets if a["name"].endswith(".bin"))
    app, h = call(
        "POST",
        "/user/applications/oauth2",
        201,
        {
            "name": "Probe",
            "confidential_client": True,
            "redirect_uris": ["https://example.org/callback"],
        },
    )
    assert app["client_secret"] and "client_secret" not in h
    stored, _ = call("GET", "/user/applications/oauth2/" + str(app["id"]))
    assert not stored.get("client_secret")
    applications, _ = call("GET", "/user/applications/oauth2")
    assert any(entry["id"] == app["id"] for entry in applications)
    assert all(not entry.get("client_secret") for entry in applications)
    revised, h = call(
        "PATCH",
        "/user/applications/oauth2/" + str(app["id"]),
        200,
        {
            "name": "Revised",
            "confidential_client": True,
            "redirect_uris": ["https://example.org/callback"],
        },
    )
    assert revised["name"] == "Revised" and "client_secret" not in h
    assert revised["client_secret"]
    call("POST", "/orgs", 201, {"username": "probes"})
    for scope in ("/user", "/orgs/probes"):
        for expected in (201, 204):
            receipt, _ = call(
                "PUT",
                scope + "/actions/secrets/PROBE",
                expected,
                {"data": secrets.token_urlsafe(24)},
            )
            assert not receipt
    for scope in ("/user", "/orgs/probes", project, "/admin"):
        runner, h = call("POST", scope + "/actions/runners", 201, {"name": "checks"})
        assert runner["id"] and runner["uuid"] and runner["token"] and "token" not in h
        runners, _ = call("GET", scope + "/actions/runners")
        assert not any(entry.get("token") for entry in runners)
        token, h = call("GET", scope + "/actions/runners/registration-token")
        assert token["token"] and "token" not in h
    issued, h = call(
        "POST",
        "/admin/users/fixture/tokens",
        201,
        {"name": "probe", "scopes": ["read:user"]},
    )
    assert issued["id"] and issued["sha1"] and "sha1" not in h
    for prefix in ("/admin", ""):
        listed, _ = call("GET", prefix + "/users/fixture/tokens")
        selected = next(entry for entry in listed if entry["id"] == issued["id"])
        assert not selected.get("sha1")
        assert selected["token_last_eight"] == issued["sha1"][-8:]
    call("DELETE", "/users/fixture/tokens/" + str(issued["id"]), 204)
    actor, _ = call("GET", "/activitypub/actor")
    assert actor["id"]
    denial, _ = call("GET", f"/activitypub/user-id/{user['id']}/outbox", 400)
    assert denial["message"] == "request signature verification failed"
    print("Outbox requires a signed request. Its success contract remains unverified.")
    print(
        "Verified guided reads, writes, paging, release uploads and OAuth secret location"
    )


if __name__ == "__main__":
    cid = docker(
        "run",
        "--rm",
        "-d",
        "-p",
        "127.0.0.1::3000",
        "-e",
        "FORGEJO__security__INSTALL_LOCK=true",
        "-e",
        "FORGEJO__actions__ENABLED=true",
        "-e",
        "FORGEJO__federation__ENABLED=true",
        "-e",
        "FORGEJO__database__DB_TYPE=sqlite3",
        IMAGE,
    )
    try:
        docker(
            "exec",
            cid,
            "sh",
            "-ec",
            "for i in $(seq 1 30); do wget -qO- http://127.0.0.1:3000/api/v1/version 2>/dev/null && exit 0; sleep 1; done; exit 1",
        )
        verify(cid)
    finally:
        docker("rm", "-fv", cid)
