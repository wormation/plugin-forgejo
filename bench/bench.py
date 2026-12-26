"""Start and remove the plugin test bench.

  python3 bench.py up [SERVICE ...]   stock Wormation plus services from compose.yml
  python3 bench.py down               remove all containers, volumes, keys and passwords

Import this file to call the Wormation API from a test: see the functions below.
Needs Docker, openssl and a Wormation checkout for its API definition
(WORMATION_CHECKOUT, default ../../wormation from this repository).
"""

import json
import os
import secrets
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
STATE = HERE / ".state"
CORE = Path(os.environ.get("WORMATION_CHECKOUT", HERE.parents[2] / "wormation"))
VERSION = os.environ.get("WORMATION_VERSION", "v0.68.0")
URL = "http://127.0.0.1:" + os.environ.get("BENCH_UI_PORT", "18484")
TLS_PORT = os.environ.get("BENCH_TLS_PORT", "18443")
SUBNET = os.environ.get("BENCH_SUBNET", "172.30.77.0/24")
EMAIL = "bench@example.test"
token = ""


def sh(*args, stdin=None, check=True):
    p = subprocess.run(
        [str(a) for a in args], input=stdin, text=True, capture_output=True, check=False
    )
    if check and p.returncode:
        raise RuntimeError(f"{args[0]} {args[1]}: {p.stderr[-1500:]}{p.stdout[-500:]}")
    return p.stdout.strip()


def env():
    return dict(line.split("=", 1) for line in (STATE / "env").read_text().splitlines())


def compose(*args, **options):
    return sh(
        "docker",
        "compose",
        "-p",
        "forgejo-plugin-bench",
        "-f",
        HERE / "compose.yml",
        "--env-file",
        STATE / "env",
        "--profile",
        "*",
        *args,
        **options,
    )


def prepare():
    if (STATE / "env").exists():
        return
    os.umask(0o077)
    tls = STATE / "tls"
    tls.mkdir(parents=True)
    (STATE / "oidc").mkdir()
    # The containers run as other users, so the mounted folders are readable.
    for folder in (tls, STATE / "oidc"):
        folder.chmod(0o755)
    worker = f"ghcr.io/wormation/wormation-worker:{VERSION}"
    keys = sh(
        "docker",
        "run",
        "--rm",
        "--log-driver",
        "none",
        "--entrypoint",
        "sh",
        worker,
        "-ec",
        "wormation-worker credentials keygen --private-key-file /tmp/key; cat /tmp/key",
    ).split()
    system = sh(
        "docker",
        "run",
        "--rm",
        "--entrypoint",
        "cat",
        worker,
        "/etc/ssl/certs/ca-certificates.crt",
    )
    curve = ["-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256", "-nodes"]
    sh(
        "openssl",
        "req",
        "-x509",
        *curve,
        "-days",
        "30",
        "-subj",
        "/CN=Plugin bench",
        "-keyout",
        STATE / "ca.key",
        "-out",
        tls / "ca.crt",
    )
    sh(
        "openssl",
        "req",
        *curve,
        "-subj",
        "/CN=bench.test",
        "-keyout",
        tls / "server.key",
        "-out",
        STATE / "server.csr",
    )
    (STATE / "ext").write_text(
        "subjectAltName=DNS:*.bench.test\nbasicConstraints=CA:FALSE\nextendedKeyUsage=serverAuth\n"
    )
    sh(
        "openssl",
        "x509",
        "-req",
        "-in",
        STATE / "server.csr",
        "-CA",
        tls / "ca.crt",
        "-CAkey",
        STATE / "ca.key",
        "-CAcreateserial",
        "-days",
        "30",
        "-extfile",
        STATE / "ext",
        "-out",
        tls / "server.crt",
    )
    (tls / "ca-bundle.crt").write_text(system + "\n" + (tls / "ca.crt").read_text())
    for name in ("ca.crt", "ca-bundle.crt", "server.crt", "server.key"):
        (tls / name).chmod(0o644)
    values = {
        "WORMATION_VERSION": VERSION,
        "POSTGRES_PASSWORD": secrets.token_hex(16),
        "WORMATION_BOOTSTRAP_ADMIN_EMAIL": EMAIL,
        "WORMATION_BOOTSTRAP_ADMIN_PASSWORD": secrets.token_hex(16),
        "WORMATION_CREDENTIALS_PUBLIC_KEY": keys[0],
        "WORMATION_CREDENTIALS_PRIVATE_KEY": keys[1],
    }
    (STATE / "env").write_text("".join(f"{k}={v}\n" for k, v in values.items()))


def call(method, **request):
    """Call one API method and return its answer."""
    global token
    if not token and method != "AuthService/Login":
        token = call(
            "AuthService/Login",
            email=EMAIL,
            password=env()["WORMATION_BOOTSTRAP_ADMIN_PASSWORD"],
        )["token"]
    body, headers = json.dumps(request), []
    if token:
        headers = ["-H", "@-"]
        body = f"Authorization: Bearer {token}\nx-wormation-node-versions: 1\n\n{body}"
    out = sh(
        CORE / "admin-ui/node_modules/.bin/buf",
        "curl",
        "--protocol",
        "grpcweb",
        "--schema",
        CORE / "proto",
        *headers,
        "-d",
        "@-",
        f"{URL}/wormation.v1.{method}",
        stdin=body,
    )
    if method.endswith("WatchRun"):
        return {}
    # A stream returns several JSON objects. Keep the last one.
    decoder, last, at = json.JSONDecoder(), {}, 0
    while at < len(out):
        last, at = decoder.raw_decode(out, at)
        while at < len(out) and out[at].isspace():
            at += 1
    return last


def up(services):
    prepare()
    if "forgejo" in services:
        signing = STATE / "peer-signing"
        if not signing.exists():
            sh(
                "ssh-keygen",
                "-q",
                "-t",
                "ed25519",
                "-N",
                "",
                "-C",
                "bench",
                "-f",
                signing,
            )
            signing.with_suffix(".pub").chmod(0o644)
        services = [*services, "peer", "legacy"]
    base = ["admin-ui", "postgres", "server", "worker", "proxy"]
    compose("up", "-d", "--wait", "--wait-timeout", "400", *base, *services)
    tenant = call("AuthService/GetCurrentUser")["user"]["tenantId"]
    if not any(
        r.get("cidr") == SUBNET
        for r in call("SystemService/ListPluginNetworkRules", tenantId=tenant).get(
            "rules", []
        )
    ):
        call(
            "SystemService/SavePluginNetworkRule",
            tenantId=tenant,
            rule={"enabled": True, "cidr": SUBNET, "description": "Plugin bench"},
        )
    print(f"{URL}  {EMAIL}  password in {STATE / 'env'}")


def wait(check, seconds=120):
    end = time.monotonic() + seconds
    while True:
        try:
            if result := check():
                return result
        except RuntimeError:
            if time.monotonic() > end:
                raise
        if time.monotonic() > end:
            raise TimeoutError("not ready")
        time.sleep(1)


def activate(plugin, lookups=True, hosts=(), operations=True):
    grants = [
        {"kind": o["kind"], "operation": o["operation"], "approved": True}
        for o in plugin.get("operations", [])
        if operations and (lookups or not o["operation"].startswith("choices:"))
    ]
    return call(
        "PluginService/SetPluginActivation",
        package=plugin["package"],
        version=plugin["version"],
        enabled=True,
        installation=plugin["installation"],
        acknowledgeUnsigned=True,
        operations=grants,
        hosts=[*plugin.get("requestedHosts", []), *hosts],
        allowCredential=bool(plugin.get("requestsCredential")),
        approvedTypes=[c["id"] for c in plugin.get("credentialRequests", [])],
    )["plugin"]


def credential(plugin, label, name, **fields):
    kind = next(
        c["id"]
        for c in plugin["credentialRequests"]
        if label.lower() in c["label"].lower()
    )
    return call(
        "CredentialService/CreateCredential", name=name, type=kind, fields=fields
    )["credential"]["id"]


def node(plugin, kind):
    """The full node type of the installed version."""
    return next(k for k in plugin["kinds"] if f".{kind}@" in k)


def run(kind, config, items=None, limit=500, name="Plugin check", keep=None):
    """Run one node. Returns (status, output items, error text)."""
    flow = call("FlowService/CreateFlow", name=name)["flow"]
    start = flow["nodes"][0]
    flow.update(
        nodes=[start, {"id": "step", "type": kind, "configJson": json.dumps(config)}],
        edges=[{"from": start["id"], "to": "step"}],
    )
    if keep is not None:
        flow = call(
            "FlowService/SaveFlow", flow=flow, expectedDraftVersion=flow["draftVersion"]
        )["flow"]
        keep.append(flow["id"])
    return execute(flow, items, limit)


def execute(flow, items=None, limit=500, step="step"):
    run_id = call(
        "RunService/StartRun",
        flowId=flow["id"],
        draft=flow,
        inputJson=json.dumps(items or [{}]),
    )["runId"]
    call("RunService/WatchRun", runId=run_id)
    state = call("RunService/GetRun", runId=run_id)["state"]["run"]
    if state["status"] != "succeeded":
        return state["status"], [], state.get("error", "")
    rows = []
    while len(rows) < limit:
        data = call(
            "RunService/GetNodeData",
            runId=run_id,
            nodeId=step,
            side="DATA_SIDE_OUTPUT",
            limit=min(500, limit - len(rows)),
            offset=len(rows),
        )
        page = json.loads(data.get("itemsJson") or "[]")
        rows.extend(page)
        if not page or len(rows) >= int(data.get("total", 0)):
            break
    return "succeeded", rows, ""


def upgrade(flow_id, new_kind, new_credential):
    """Rerun the saved version after installation, upgrade and restore it.

    Returns the review status and the results before, after and after the restore.
    """
    flow = call("FlowService/GetFlow", id=flow_id)["flow"]
    before = execute(flow)
    call(
        "VersionService/PublishFlow",
        flowId=flow["id"],
        expectedDraftVersion=flow["draftVersion"],
        expectedPublishedVersion=flow.get("publishedVersion", "0"),
    )
    flow = call("FlowService/GetFlow", id=flow["id"])["flow"]
    saved = flow["draftVersion"]
    step = next(n for n in flow["nodes"] if n["id"] == "step")
    old_kind = step["type"]
    if not old_kind.startswith("tenantpkg.forgejo.forgejo.repository@2.0.0:"):
        raise ValueError("unexpected baseline pin")
    new_config = json.dumps(
        dict(json.loads(step["configJson"]), credential=new_credential)
    )
    review = call(
        "FlowService/ReviewPluginUpgrade",
        flow=flow,
        selection=[
            {
                "nodeId": "step",
                "source": old_kind,
                "target": new_kind,
                "configJson": new_config,
            }
        ],
    )
    status = review["diagnostics"][0]
    if not review.get("review") or not review.get("patch"):
        return status, before, None, None
    if review["patch"][0]["target"] != new_kind:
        raise ValueError("unexpected upgrade pin")
    step.update(
        type=review["patch"][0]["target"], configJson=review["patch"][0]["configJson"]
    )
    updated = call(
        "FlowService/SaveFlow", flow=flow, expectedDraftVersion=flow["draftVersion"]
    )["flow"]
    after = execute(updated)
    restored = call(
        "VersionService/RestoreVersion",
        flowId=flow["id"],
        version=saved,
        expectedDraftVersion=updated["draftVersion"],
    )["flow"]
    original = next(n for n in restored["nodes"] if n["id"] == "step")
    if original["type"] != old_kind:
        raise ValueError("restore changed the original pin")
    return status, before, after, execute(restored)


def test_credential(credential_id):
    """Use Test connection. Returns the last message of the job."""
    job = call("CredentialService/TestCredential", id=credential_id)["jobId"]
    return call("CredentialService/WatchCredentialJob", jobId=job)


def choices(kind, field, credential_id, parents=None, search=""):
    flow = call("FlowService/CreateFlow", name="Lookup check")["flow"]
    return call(
        "PluginService/LookupPluginChoices",
        flowId=flow["id"],
        kind=kind,
        field=field,
        credentialId=credential_id,
        parents=parents or {},
        search=search,
    )


def main():
    command, *rest = sys.argv[1:] or ["help"]
    if command == "up":
        up(rest)
    elif command == "down" and STATE.exists():
        if (STATE / "env").exists():
            compose("down", "--volumes", "--remove-orphans")
        shutil.rmtree(STATE)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
