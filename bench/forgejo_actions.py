"""Use the disposable runner protocol to provide a real failed job, log and artifact.

No commands from a workflow are executed. The private bench state holds
runner and job tokens for the final leak check until teardown.
"""

import base64
import hashlib
import json
from datetime import UTC, datetime
from urllib.parse import urlsplit

from forgejo import PROJECT, api, request, require

import bench


def fixture(s, headers, run_id, job_id):
    root = PROJECT + "/actions"
    runs = root + "/runs/" + str(run_id)
    jobs = root + "/jobs/" + str(job_id)
    run = {"pathRunId": str(run_id)}
    job = {"pathJobId": str(job_id)}

    def rpc(action, body):
        status, data = request(
            "/api/actions/runner.v1.RunnerService/" + action,
            method="POST",
            body=body,
            headers=headers,
        )
        require(status == 200, f"runner {action} HTTP {status}")
        return json.loads(data)

    def fail(artifact=False):
        task = bench.wait(lambda: rpc("FetchTask", {}).get("task"), seconds=15)
        require(str(task["context"]["run_id"]) == str(run_id), "wrong run")
        (bench.STATE / f"fj-job-{int(task['id'])}").write_text(task["context"]["token"])
        instant = datetime.now(UTC).isoformat()
        if artifact:
            auth = {"Authorization": "Bearer " + task["context"]["token"]}
            prefix = (
                f"/api/actions_pipeline/_apis/pipelines/workflows/{run_id}/artifacts"
            )
            code, data = request(
                prefix, method="POST", body={"name": "result"}, headers=auth
            )
            require(code == 200, "artifact reservation")
            path = urlsplit(json.loads(data)["fileContainerResourceUrl"]).path
            require(
                path.startswith(prefix + "/") and path.endswith("/upload"),
                "unexpected artifact path",
            )
            # Forgejo requires the base64 MD5 checksum of each upload chunk.
            checksum = base64.b64encode(
                hashlib.md5(b"test", usedforsecurity=False).digest()
            ).decode()
            code, _ = request(
                path + "?itemPath=result/sample.txt",
                method="PUT",
                body="test",
                media="application/octet-stream",
                headers={
                    **auth,
                    "Content-Range": "bytes 0-3/4",
                    "x-actions-results-md5": checksum,
                    "x-tfs-filelength": "4",
                },
            )
            require(code == 200, "artifact upload")
            require(
                request(
                    prefix + "?artifactName=result",
                    method="PATCH",
                    body={"size": 4},
                    headers=auth,
                )[0]
                == 200,
                "artifact confirmation",
            )
        ack = rpc(
            "UpdateLog",
            {
                "taskId": task["id"],
                "rows": [{"time": instant, "content": "Fixture output"}],
                "noMore": True,
            },
        )
        require(int(ack["ackIndex"]) == 1, "missing runner log")
        rpc(
            "UpdateTask",
            {
                "state": {
                    "id": task["id"],
                    "result": "RESULT_FAILURE",
                    "startedAt": instant,
                    "stoppedAt": datetime.now(UTC).isoformat(),
                }
            },
        )
        bench.wait(lambda: api(runs)["status"] == "failure", seconds=15)

    fail(True)
    (artifact,) = api(root + "/artifacts")
    require(
        artifact["size_in_bytes"] == 4 and artifact["name"] == "result",
        "wrong artifact",
    )
    path = root + "/artifacts/" + str(artifact["id"])
    args = {"pathArtifactId": str(artifact["id"])}
    for kind in ("actions", "downloads"):
        s.pick(kind, "pathArtifactId", artifact["id"])
    s.read("ListActionArtifacts", root + "/artifacts")
    s.read("ListActionRunArtifacts", runs + "/artifacts", **run)
    s.read("GetActionArtifact", path, **args)
    s.read("DownloadActionArtifact", path + "/zip", **args)
    # A rerun removes the previous attempt's artifacts.
    s.write("DeleteActionArtifact", path, None, "artifact deleted", wait=5, **args)
    s.read("repoGetActionJobLogs", jobs + "/logs", **job)
    s.read("repoGetActionRunLogs", runs + "/logs", **run)
    if s.write(
        "repoRerunActionJob",
        runs,
        lambda x: x["status"] in ("waiting", "running"),
        "job requeued",
        wait=8,
        **job,
    ):
        fail()
    s.write(
        "RerunActionRun",
        runs,
        lambda x: x["status"] in ("waiting", "running"),
        "run requeued",
        wait=8,
        **run,
    )


def discard(s, run):
    root = PROJECT + "/actions"
    s.write(
        "DeleteActionRun",
        root + "/runs/" + run,
        None,
        "run deleted",
        pathRunId=run,
        wait=5,
    )
