"""Exercise signed requests between two disposable Forgejo instances.

Run with `uv run --with cryptography python -B federation_probe.py`.
Only the fixture sender permits unsigned actor discovery. The receiver
enforces signed requests, including during the negative control.
"""

import base64
import contextlib
import datetime
import email.utils
import hashlib
import json
import secrets
import sqlite3
import tempfile
import urllib.error
import urllib.request
import uuid
from pathlib import Path

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa

from forgejo_probe import IMAGE, VERSION, NoRedirect, docker

AP = "/api/v1/activitypub"
CLIENT = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())


def b64(value):
    return base64.b64encode(value).decode()


def ready(container):
    docker(
        "exec",
        container,
        "sh",
        "-ec",
        "for i in $(seq 1 40); do wget -qO- http://127.0.0.1:3000/api/v1/version 2>/dev/null && exit 0; sleep 1; done; exit 1",
    )
    return "http://" + docker("port", container, "3000/tcp")


def request(base, path, body=None, headers=None, status=200):
    headers = {"Content-Type": "application/json", **(headers or {})}
    req = urllib.request.Request(base + path, data=body, headers=headers)
    with CLIENT.open(req, timeout=20) as res:
        assert res.status == status, (path, res.status)
        data = res.read(1024 * 1024)
        obj = json.loads(data) if data else {}
        if path.startswith(AP):
            print(
                req.get_method(),
                path,
                res.status,
                res.headers.get_content_type(),
                obj.get("type"),
                obj.get("id"),
                flush=True,
            )
        return obj


def start(stack, network, host, sender=False):
    root = f"http://{host}:3000"
    cid = docker(
        "run",
        "-d",
        "--network",
        network,
        "--network-alias",
        host,
        "-p",
        "127.0.0.1::3000",
        "-e",
        "FORGEJO__security__INSTALL_LOCK=true",
        "-e",
        "FORGEJO__database__DB_TYPE=sqlite3",
        "-e",
        "FORGEJO__database__PATH=/var/lib/gitea/test.db",
        "-e",
        "FORGEJO__server__ROOT_URL=" + root + "/",
        "-e",
        "FORGEJO__server__DOMAIN=" + host,
        "-e",
        "FORGEJO__federation__ENABLED=true",
        "-e",
        "FORGEJO__federation__INSECURE_ALLOW_INVALID_HOSTS=true",
        "-e",
        "FORGEJO__federation__SIGNATURE_ENFORCED=" + ("false" if sender else "true"),
        IMAGE,
    )
    stack.callback(docker, "rm", "-fv", cid)
    base = ready(cid)
    assert request(base, "/api/v1/version")["version"] == VERSION
    password = secrets.token_urlsafe(32)
    docker(
        "exec",
        cid,
        "forgejo",
        "admin",
        "user",
        "create",
        "--username",
        "fixture",
        "--email",
        "fixture@" + host,
        "--password",
        password,
        "--must-change-password=false",
        "--admin",
    )
    auth = {"Authorization": "Basic " + b64(("fixture:" + password).encode())}
    user = request(base, "/api/v1/user", headers=auth)
    return cid, base, root, auth, user["id"]


def sender_key(cid, base, root, user):
    path = f"{AP}/user-id/{user}"
    assert request(base, path)["id"] == root + path
    key = rsa.generate_private_key(public_exponent=65537, key_size=3072)
    public = (
        key.public_key()
        .public_bytes(
            serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
        )
        .decode()
    )
    private = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.TraditionalOpenSSL,
        serialization.NoEncryption(),
    ).decode()
    # Provision our own test key on the stopped, newly created instance.
    wal = docker(
        "exec",
        cid,
        "sh",
        "-c",
        "if test -f /var/lib/gitea/test.db-wal; then echo yes; fi",
    )
    docker("stop", cid)
    with tempfile.TemporaryDirectory() as home:
        file = Path(home) / "test.db"
        remote = cid + ":/var/lib/gitea/test.db"
        docker("cp", remote, str(file))
        if wal:
            import subprocess

            subprocess.run(
                ["docker", "cp", remote + "-wal", str(file) + "-wal"], check=False
            )
        with contextlib.closing(sqlite3.connect(file)) as db:
            for value, kind in (
                (public, "activitypub.pub_pem"),
                (private, "activitypub.priv_pem"),
            ):
                replaced = db.execute(
                    "UPDATE user_setting SET setting_value=? WHERE user_id=? AND setting_key=?",
                    (value, user, kind),
                )
                assert replaced.rowcount == 1, kind
            db.commit()
        docker("cp", str(file), remote)
        docker(
            "run",
            "--rm",
            "--network",
            "none",
            "--volumes-from",
            cid,
            "--user",
            "0:0",
            "--entrypoint",
            "sh",
            IMAGE,
            "-ec",
            "rm -f /var/lib/gitea/test.db-wal /var/lib/gitea/test.db-shm\nchown 1000:1000 /var/lib/gitea/test.db",
        )
    docker("start", cid)
    actor = request(ready(cid), path)
    assert actor["publicKey"]["owner"] == actor["id"] == root + path
    assert actor["publicKey"]["publicKeyPem"] == public
    return key, actor["id"], actor["publicKey"]["id"]


def verify(stack):
    network = "forgejo-" + uuid.uuid4().hex
    docker("network", "create", network)
    stack.callback(docker, "network", "rm", network)
    cid, base, root, _, user = start(stack, network, "sender.example.test", True)
    key, actor, key_id = sender_key(cid, base, root, user)
    print("Sender owns", key_id)
    _, base, root, auth, user = start(stack, network, "receiver.example.test")
    repo = request(
        base,
        "/api/v1/user/repos",
        b'{"name":"sample","auto_init":true,"private":false}',
        auth,
        201,
    )
    project = f"{AP}/repository-id/{repo['id']}"
    person = f"{AP}/user-id/{user}"
    authority = root.removeprefix("http://")

    def signed(path, activity=None, status=200):
        body = (
            json.dumps(activity, separators=(",", ":")).encode() if activity else None
        )
        method = "get" if body is None else "post"
        date = email.utils.formatdate(usegmt=True)
        headers = {
            "Host": authority,
            "Date": date,
            "Content-Type": "application/activity+json",
        }
        names = "(request-target) date host"
        message = f"(request-target): {method} {path}\ndate: {date}\nhost: {authority}"
        if body is not None:
            digest = "SHA-256=" + b64(hashlib.sha256(body).digest())
            headers["Digest"] = digest
            names += " digest"
            message += "\ndigest: " + digest
        sig = key.sign(message.encode(), padding.PKCS1v15(), hashes.SHA256())
        headers["Signature"] = (
            f'keyId="{key_id}",algorithm="rsa-sha256",headers="{names}",signature="{b64(sig)}"'
        )
        return request(base, path, body, headers, status)

    try:
        request(base, AP + "/actor/outbox")
    except urllib.error.HTTPError as e:
        assert e.code == 400
    else:
        raise AssertionError("Receiver accepted unsigned request")
    for path in (AP + "/actor/outbox", project + "/outbox", person + "/outbox"):
        assert signed(path)["type"] == "OrderedCollection"
    assert signed(project)["type"] == "Repository"
    assert signed(person)["type"] == "Person"
    items = request(base, "/api/v1/users/fixture/activities/feeds", headers=auth)
    assert items
    activity = person + "/activities/" + str(items[0]["id"])
    assert signed(activity)["type"] == "Note"
    assert signed(activity + "/activity")["type"] == "Create"
    for path, kind, status in (
        (AP + "/actor", "Announce", 204),
        (project, "Like", 204),
        (person, "Follow", 202),
    ):
        payload = {
            "@context": "https://www.w3.org/ns/activitystreams",
            "type": kind,
            "actor": actor,
            "object": root + path,
        }
        if kind == "Like":
            payload["startTime"] = (
                datetime.datetime.now(datetime.UTC).isoformat().replace("+00:00", "Z")
            )
        if kind == "Follow":
            payload["id"] = actor + "/follows/" + str(uuid.uuid4())
        result = signed(path + "/inbox", payload, status)
        assert result == ({"status": "Accepted"} if status == 202 else {})


if __name__ == "__main__":
    with contextlib.ExitStack() as cleanup:
        verify(cleanup)
