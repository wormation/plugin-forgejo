# Forgejo integration tests

Use the reviewed checkout for the bundle. This test grants all declared
operations on a disposable installation, creates test accounts and performs
destructive writes. Never point it at production. It requires Docker, `curl`,
`ssh-keygen`, `openssl`, `gpg`, Python 3.11+, `uv`, Playwright Chromium and a
Wormation checkout matching the images. Set `WORMATION_CHECKOUT` to its
absolute path (default `../../wormation` from this repository) and run
`pnpm install --frozen-lockfile` there to install the `buf` client.
Run from the plugin root, with no other `forgejo-plugin-bench` project or
`bench/.state` present:

```sh
uv run --with playwright playwright install chromium
gh release download v2.0.0 -R wormation/plugin-forgejo \
  -p forgejo-2.0.0.wormation-plugin -D target/baseline446
bash bench/check-forgejo.sh . target/forgejo-3.0.0.wormation-plugin \
  target/baseline446/forgejo-2.0.0.wormation-plugin
```

The script defaults to Wormation v0.68.0 for the review comment lookup.
If a separate Docker project
already occupies the default loopback ports or subnet, export `BENCH_UI_PORT`,
`BENCH_TLS_PORT` and `BENCH_SUBNET` with unused values first. Use a /24 subnet
reserved for this bench. The wrapper prints a private temporary directory,
copies just the results, limit measurements, lookup counts, form coverage, supplementary
checks and two screenshots, and removes the containers, volumes and
credentials on exit. Review the
evidence before sharing. A nonzero exit means the check is incomplete or
failed. Never merge receipts from separate executions or different builds.

The main instance and peer use Forgejo 17.0.4. Forgejo 15.0.2 exercises the
instance actor regression. The services share an internal network through
the TLS proxy. Private IP federation, Git hook editing and local migrations
are for these fixtures only. Only a comment is installed as the Git hook.
Runner RPCs produce a controlled failure, log and artifact without executing
workflow code. The peer accepts mirror updates and ActivityPub deliveries.
An independent read or delivery check verifies each write. Setup calls
cannot earn operation coverage. The signed-in UI check uses one pull request
whose database ID and local number differ.

`fj-seed` creates the initial fixtures. `fj-work` runs the example flows;
`fj-account` adds account, organization, package, notification and federation
access. `fj-reviewer` belongs to the second user. `fj-manage` is for the
administrator API, and `fj-flags` combines repository and administrator scopes
for repository flags. The peer and legacy token files belong to their own
instances. Never include these files or raw API responses in a record.

Version 3 retires `userCurrentPostKey` because Forgejo 17.0.4 rejects token
authentication for `POST /user/keys`. The matrix rejects that mapping and
requires all 454 supported operations (237 GET, 83 POST, 27 PUT, 22 PATCH,
85 DELETE). The admin API seeds a separate personal key for independent
read and delete checks. Setup requests never contribute coverage.

Before installing the candidate, `forgejo_checks.py --baseline` installs
the published v2.0.0 bundle alone, saves a repository read and runs it.
After installing the candidate the suite reruns the same saved node on its
original pin, reviews and executes the upgrade, then restores and runs v2.

`forgejo.py` checks installed permissions against the manifest and selectors
against `src/routes.json`. It records one row per operation and checks choices
for short-lived records before deleting them. For the pending review it
checks the exact file path and decimal comment ID as the reviewer, with
no comment body in the result. For the running stopwatch, direct reads
before and after the node bound its elapsed seconds. The issue, repository
and start time must match both reads. `forgejo_limits.py` measures the worker's
cumulative cgroup peak after each transfer or paged read. `forgejo_checks.py`
exercises the old draft, connection, failures, field grants and five imported
examples. It respects the host's lookup rate limit, requires a nonempty result
for each grant, and scans run data, logs and JSON evidence for the fixture
access tokens, runner and job tokens, Actions secret values and OAuth client secret.
The suite lists secret metadata and OAuth applications before deleting their
fixtures. Only the setup client handles issued secrets. `forgejo_ui.py`
checks the pull request picker, a change of
repository and the scoped label picker after closing and reopening the inspector.
It also selects the review comment in both inspectors and checks the saved
ID after reloading the draft. From an empty canvas it selects Forgejo 3.0.0
with v2 still available, configures a repository read and saves and executes
the draft without triggering any lookups. The final check runs after the browser tests,
compares every report with the input bundle digest, verifies the screenshot
hashes and scans the logs and JSON before copying any evidence.
Its `--forms-only` pass compares field order and unclipped help with the installed
descriptors for every combination of operation, repository mode, payload mode
and upload mode in both inspectors. The drafts are disabled and never run. The
offline inventory and evidence checks run with `python3 tests/test_forgejo.py`.
Candidate results are local development evidence. Published catalog changes
require a separate verification of the released artifact.
