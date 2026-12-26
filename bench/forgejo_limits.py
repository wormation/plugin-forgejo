"""Transfer and request budgets on an isolated Forgejo installation."""

import hashlib
import json
import re
import subprocess
from urllib.parse import urlsplit

import bench


def seed(api):
    api(
        "/orgs/team/repos",
        "seed",
        "POST",
        {"name": "limits", "auto_init": True, "default_branch": "main"},
    )
    # Commit sparse zero-filled files locally. The API's JSON size ceiling
    # would otherwise prevent creating the test inputs.
    subprocess.run(
        [
            "docker",
            "exec",
            "-i",
            "-u",
            "git",
            "forgejo-plugin-bench-forgejo-1",
            "sh",
            "-eu",
        ],
        check=True,
        input=b"""
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT
git clone -q /var/lib/gitea/git/repositories/team/limits.git "$dir"
cd "$dir"
for n in 5000000 5000001 67108864 67108865; do
  truncate -s "$n" "$n.bin"
done
git add '*.bin'
git -c user.name=Bench -c user.email=bench@example.test commit -qm Limits
git push -q origin main
""",
    )
    release = api(
        "/repos/team/limits/releases",
        "seed",
        "POST",
        {"tag_name": "limits", "target_commitish": "main", "name": "Limits"},
    )
    for i in range(16):
        api("/repos/team/limits/issues", "seed", "POST", {"title": f"Limit case {i}"})
    return release["id"]


def checksum(size):
    sha = hashlib.sha256()
    while size:
        block = min(size, 65536)
        sha.update(bytes(block))
        size -= block
    return sha.hexdigest()


def counts():
    logs = bench.compose("logs", "--no-color", "forgejo")
    return len(
        re.findall(
            r"(?:GET|POST) /api/v1/repos/team/limits/(?:issues|raw/|releases/)", logs
        )
    )


def run(suite, api, request, require, safe_error, binary_digest):
    release = seed(api)
    assets = f"/repos/team/limits/releases/{release}/assets"
    records = []

    def check(mode, size):
        flow = bench.call("FlowService/CreateFlow", name=f"Limit: {mode} {size}")[
            "flow"
        ]
        step = flow["nodes"][0]["id"]

        def append(name, op, **args):
            nonlocal step
            kind, config = suite.config(op, "work", repository="limits", **args)
            flow["nodes"].append(
                {"id": name, "type": kind, "configJson": json.dumps(config)}
            )
            flow.setdefault("edges", []).append({"from": step, "to": name})
            step = name

        filename = f"{mode}-{size}.bin"
        upload = mode in ("form", "raw")
        if mode == "pages":
            append("pages", "issues", limit="1", allPages=True, issueType="issues")
        else:
            append("download", "file", filePath=f"{size}.bin")
        if upload:
            append(
                "upload",
                "repoCreateReleaseAttachment",
                pathId=str(release),
                filename=filename,
                uploadMode=mode,
            )
        before = counts()
        status, rows, error = bench.execute(flow, step=step)
        requests = counts() - before
        peak = int(
            bench.compose("exec", "-T", "worker", "cat", "/sys/fs/cgroup/memory.peak")
        )
        over = (
            size
            > {"pages": 16, "download": 67108864, "raw": 5000000, "form": 5000000}[mode]
        )
        records.append(
            {
                "digest": suite.digest,
                "service": suite.service,
                "mode": mode,
                "size": size,
                "status": status,
                "requests": requests,
                "peak_bytes": peak,
                "error": safe_error(error) if error else "",
            }
        )
        (bench.STATE / "forgejo-limits.json").write_text(
            json.dumps(records, indent=2) + "\n"
        )
        require(
            status == ("failed" if over else "succeeded"),
            f"{mode} {size}: {safe_error(error)}",
        )
        require(
            requests == (16 if mode == "pages" else 1 + int(upload and not over)),
            "unexpected request count",
        )
        if over:
            require(not rows and error, "partial result or missing error")
            if mode == "pages":
                require("before page 17" in error, "wrong paging error")
            if upload:
                require(
                    all(a["name"] != filename for a in api(assets)),
                    "oversized upload stored",
                )
            require(
                suite.run("userGetCurrent", "work")[0]["login"] == "ada",
                "worker recovery failed",
            )
        elif mode == "pages":
            require(
                [r["number"] for r in rows] == list(range(16, 0, -1)), "paging order"
            )
        elif upload:
            (asset,) = [a for a in api(assets) if a["name"] == filename]
            url = urlsplit(asset["browser_download_url"])
            code, data = request(url.path, "work")
            require(
                code == 200
                and rows[0]["id"] == asset["id"]
                and hashlib.sha256(data).hexdigest() == checksum(size),
                "attachment mismatch",
            )
        else:
            require(
                binary_digest(rows[0]["binary"]["id"]) == checksum(size),
                "download checksum",
            )

    for mode in ("raw", "form"):
        for size in (5000000, 5000001):
            check(mode, size)
    for size in (67108864, 67108865):
        check("download", size)
    check("pages", 16)
    api("/repos/team/limits/issues", "seed", "POST", {"title": "Overflow"})
    check("pages", 17)
    return "Stored checksums matched; oversized transfers and page 17 rejected"
