"""Verify the standalone plugin with a packaged SDK distribution."""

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
assert release["version"] == "0.7.0"
package = "wormation-plugin-sdk-" + release["version"]
crate = args.dist / (package + ".crate")
assert hashlib.sha256(crate.read_bytes()).hexdigest() == release["files"][crate.name]
target = Path("target").resolve()
target.mkdir(exist_ok=True)
with tempfile.TemporaryDirectory(dir=target) as work:
    root = Path(work)
    with tarfile.open(crate) as archive:
        archive.extractall(root, filter="data")
    wit = root / package / "wit-v3/node.wit"
    assert (
        hashlib.sha256(wit.read_bytes()).hexdigest()
        == release["extensions"]["wit-v3"]["sha256"]
    )
    for file in ("Cargo.lock", "manifest.toml"):
        shutil.copyfile(file, root / file)
    shutil.copytree("src", root / "src")
    cargo = Path("Cargo.toml").read_text()
    pin = f'version = "={release["version"]}"'
    assert cargo.count(pin) == 1
    (root / "Cargo.toml").write_text(cargo.replace(pin, f'{pin}, path = "{package}"'))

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
