"""Prepare a fresh, read-only Forgejo connection for a supervised picker review."""

import argparse
import base64
import hashlib
import json
from pathlib import Path

from forgejo import check_policy, require

import bench


def prepare(bundle):
    data = bundle.read_bytes()
    package = json.loads(data)
    manifest = package["manifest"]
    check_policy(manifest)
    require(manifest["version"] == "3.0.0", "expected Forgejo 3.0.0")
    require(
        not bench.call("PluginService/ListPlugins").get("plugins"),
        "review requires a fresh tenant",
    )
    plugin = bench.call(
        "PluginService/UploadPlugin",
        manifestJson=json.dumps(manifest),
        component=package["component"],
    )["plugin"]
    digest = hashlib.sha256(base64.b64decode(package["component"], validate=True))
    require(plugin["digest"] == digest.hexdigest(), "wrong installed component")
    plugin = bench.activate(plugin)
    # Keep the seeding and administrative credentials out of the editor.
    token = bench.compose(
        "exec",
        "-T",
        "-u",
        "git",
        "forgejo",
        "forgejo",
        "admin",
        "user",
        "generate-access-token",
        "--username",
        "bea",
        "--raw",
        "--token-name",
        "participant",
        "--scopes",
        "read:repository,read:issue,read:user,read:organization",
    )
    credential = bench.credential(
        plugin,
        "Forgejo",
        "Forgejo review",
        origin="https://forgejo.bench.test",
        token=token,
    )
    choices = bench.choices(
        bench.node(plugin, "repository"),
        "number",
        credential,
        {"owner": "team", "repository": "tools"},
    )
    require(
        any(
            c["value"] == "3" and c["label"] == "Add guide" for c in choices["choices"]
        ),
        "missing pull request fixture",
    )
    print("Bundle SHA-256:", hashlib.sha256(data).hexdigest())
    print("Component SHA-256:", digest.hexdigest())
    print("Review environment ready. No test evidence is collected.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    prepare(parser.parse_args().bundle)
