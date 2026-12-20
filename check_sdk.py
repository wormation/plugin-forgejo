"""Verify the standalone prototype with the packaged SDK candidate before publication."""

import argparse
import hashlib
import json
import shutil
import subprocess
import tarfile
import tempfile
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("dist", type=Path, help="Local verified plugin-sdk dist directory")
parser.add_argument("server", type=Path, help="Local compatible Wormation packer")
args = parser.parse_args()
server = args.server.resolve(strict=True)
release = json.loads((args.dist / "release.json").read_text())
assert release["version"] == "0.4.0"
crate = args.dist / "wormation-plugin-sdk-0.4.0.crate"
assert hashlib.sha256(crate.read_bytes()).hexdigest() == release["files"][crate.name]
target = Path("target").resolve()
target.mkdir(exist_ok=True)
with tempfile.TemporaryDirectory(dir=target) as work:
    root = Path(work)
    with tarfile.open(crate) as archive:
        archive.extractall(root, filter="data")
    for file in ("Cargo.lock", "manifest.toml"):
        shutil.copyfile(file, root / file)
    shutil.copytree("src", root / "src")
    cargo = Path("Cargo.toml").read_text()
    assert cargo.count('version = "=0.3.0"') == 1
    (root / "Cargo.toml").write_text(
        cargo.replace(
            'version = "=0.3.0"',
            'version = "=0.4.0", path = "wormation-plugin-sdk-0.4.0"',
        )
    )

    def run(*cmd):
        subprocess.run(cmd, check=True, cwd=root)

    run("cargo", "test", "--offline", "--target-dir", target / "candidate")
    run(
        "cargo",
        "build",
        "--locked",
        "--release",
        "--target",
        "wasm32-unknown-unknown",
        "--target-dir",
        target / "candidate",
    )
    run(
        "wasm-tools",
        "component",
        "new",
        target / "candidate/wasm32-unknown-unknown/release/guest.wasm",
        "-o",
        "plugin.wasm",
    )
    run(
        server,
        "plugin",
        "pack",
        "--manifest",
        "manifest.toml",
        "--component",
        "plugin.wasm",
        "--output",
        "candidate.wormation-plugin",
    )
    shutil.copyfile(
        root / "candidate.wormation-plugin", target / "sdk-candidate.wormation-plugin"
    )
