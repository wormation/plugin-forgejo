# Forgejo for Wormation

## Guided catalog · 2.0.0

Forgejo 2.0.0 supports **455 operations across 35 node types** with a single
plugin-defined access token connection. Upgrade the server, editor and all
workers to **Wormation 0.62.0 or later** before installing this version. The
[operation index](OPERATIONS.md) lists each selector, filter and result
and explains why 57 of the [512 inventoried operations](PROVENANCE.md)
are unavailable.
`smoke.json` contains five inactive drafts pinned to a specific component.
Use a disposable Forgejo instance for testing.

Approve the plugin's **Forgejo connection** type. Create a connection with
the HTTPS installation URL on the default port, including any subpath
(for example `https://git.example.org/forge`), and a scoped access token.
Omit `/api/v1`. Select this connection on the node. The host derives the
destination from the connection (`hosts_from_credentials = true`), and the
worker adds `Authorization: token …`. Start with **Account → Get
current user** and check `{{ $json.login }}`.

Approve `binary-download` for **Forgejo**. See [Look up values](#look-up-values)
for optional field permissions.
**Forgejo · Comments** uses batched execution. All nodes disable automatic retries.
Marketplace access and private network policy are separate from API scopes.

| Resource | Operation | Input and output |
|---|---|---|
| Issues | List issues | Select Type = Issues and State = Open. Each matching issue produces one item; `{{ $json.number }}` is its number. |
| Issues | Create issue | Supply Title and optional Description or choose JSON mode. The issue's `body`, `number` and `html_url` stay together. |
| Comments | Add comment | Use the separate Comments node. Map the issue number and message. Each input creates one comment. |
| Repositories | List my repositories, Search repositories | No owner or repository needed. Map `{{ $json.owner.login }}` and `{{ $json.name }}` from each result. |
| Repositories | Get repository | Select Owner/Repository or supply both fields separately. Returns one repository. |
| Pull requests | List pull requests, Get pull request | List entries remain separate. Use the PR number for a single record. |
| Actions | List workflow runs | Choose Failure for failed runs. Map `{{ $json.title }}` and `{{ $json.html_url }}`. |
| Releases | Get latest release, List release attachments | Map the release's `{{ $json.id }}` into Release ID. Each asset is a separate item. |
| Code | Download repository file | Enter a relative path and optional ref. The next node reads `{{ $json.binary.id }}`. |
| Account | Get current user | Verify the selected account before enabling writes. |

Start with one page. **Return all pages** stages each input's rows until completion,
subject to 16 total requests. Use a Loop for larger inputs. Raw mode always
returns a single page. Check the downstream count before enabling a write.
Both writes in the examples are disabled. Rebind the connection and inspect
the instance, repository and data before enabling them. Verify any uncertain
write directly in Forgejo before retrying.

### Look up values

Select your connection first. In **Manage capabilities**, review each
`choices:<field>` permission for the node type and version you use. Each
**Look up**, search refresh or next page makes one authenticated GET under
the connection's installation path. Only the chosen value goes into the
draft. Opening a node or running a workflow makes no lookup requests.

| Input | Field permission | GET under `/api/v1` | Value saved |
|---|---|---|---|
| Owner/Repository | `choices:repo` | `/repos/search` | `team/tools` |
| Owner | `choices:owner` | `/users/search` | Login; enter an organization manually if absent |
| Repository | `choices:repository` | `/users/{owner}/repos` | Name only |
| Branch or ref | `choices:ref`, `choices:pathBranch` | `/repos/{owner}/{repository}/branches` | Branch name |
| Issue labels | `choices:labels` | `/repos/{owner}/{repository}/labels` | One label name; type a comma-separated list for several |
| Pull request label | `choices:labelId` | `/repos/{owner}/{repository}/labels` | Decimal ID |
| Release attachments | `choices:releaseId` | `/repos/{owner}/{repository}/releases` | Decimal ID selected by tag |

Use **Owner/Repository** to search across repositories. For dependent
lookups, choose **Owner and repository**, then set literal values for
both fields. For example, choose `team`, then `tools`, then look up
`feature/a` under **Code → Download repository file**. Review dependent
values after changing the connection or repository. You can always type
or map values, including tags and commit hashes, without lookup grants.

Pages request 25 results. Owner, combined repository and release searches
send `q` to Forgejo. Other searches filter the current page; check the
next page even if no rows match. If access is denied, use manual entry or
check the connection's scopes and the field grant.

### Extended operations and permissions

Find a node by task, such as **Forgejo · Pull requests** or **Forgejo ·
Files**. Select a resource when offered, then choose the operation. For
example, use **Get file or directory** with `team/tools` and `src`. The
directory produces one item per entry. Use `{{ $json.path }}` for its path.
A file gives one record. Verify the count first and confirm the exact action
before enabling any destructive step.

- Use the fields for individual changes or choose JSON for nested objects,
  arrays and explicit clears. Additional options accepts the listed query
  keys. Use one source per filter. Map large integer IDs as decimal text.
- All kinds disable automatic retries. Paged and binary kinds allow 16
  calls per invocation. Batched kinds use windows of 15, with up to 1,024
  inputs. Use a Loop to bound fan-out. Check `manifest.toml` for the
  requirements per kind. API scopes still apply; administration needs
  an instance administrator. Keep these connections separate.
- **Attachment uploads** needs `binary-upload`, `binary-upload-form-data`
  and `binary-upload-raw`. File modes use the current input's `binary.id`.
  The file limit is 5,000,000 bytes and the reply limit is 64 KiB. Match
  the instance's allowed file types. A release can instead link a public
  HTTPS URL without a query string. Downloads require `binary-download`.
- For commit status requests on subpath installations, use a commit SHA
  when the branch name contains `/`. These endpoints require an encoded
  slash, which the host rejects under a credential's service path.
- Operations requiring Basic authentication, job tokens, federation
  signatures or protected handling of sensitive input and output are
  excluded. Keep existing workflows using those operations on v1.
  An administrator with an appropriately scoped token can still revoke
  a user's token by numeric ID via the separate admin endpoint.

### Draft upgrades

Keep previous releases installed for existing flows. In a separate draft,
choose **Review plugin upgrades → Target configuration (JSON)**. Remove
`baseUrl` and set `credential` to the new Forgejo connection ID. Generic HTTP
and built-in `forgejoApi` credentials are incompatible. Never put
the token in the workflow. A stale `baseUrl` is ignored at runtime.
Check the destination, operation and resource before publishing.

When upgrading directly from 0.1.0 or 0.2.0, explicitly select the resource
and operation. Choose JSON mode for existing issue bodies and enable raw
mode for JSON operations that need the 0.1.0 response envelope. Review
query names, retries and downstream counts. Restore the previous revision
to roll back and avoid replaying writes.

### Reproduce locally

The standalone build uses SDK 0.6.0 with `guest-v3` and `forms`.
`check_sdk.py` verifies the same sources against the packaged SDK in
a temporary directory.

```sh
python3 -B catalog.py --check
python3 -B guided.py --check
REQUIRE_FULL_CATALOG=1 python3 -B test_contract.py
cargo fmt --check
cargo test --locked
cargo clippy --locked --all-targets -- -D warnings
sh build.sh
wasm-tools component wit plugin.wasm
core=../../wormation
"$core/target/debug/wormation-server" plugin pack --manifest manifest.toml \
  --component plugin.wasm --output target/forgejo-2.0.0.wormation-plugin
python3 -B parity.py --wormation "$core" --bundle target/forgejo-2.0.0.wormation-plugin \
  --export-smoke target/local-smoke.json
python3 -B forgejo_probe.py
python3 -B check_sdk.py ../../plugin-sdk/dist "$core/target/debug/wormation-server"
```

Use a fresh pack output path. `parity.py` requires the core debug server,
loopback fixture worker, `buf`, Python 3.11+ and Docker.
The direct GPG probe also needs `gpg`. Add `--previous-bundle PATH` to
verify an upgrade from 0.1.0, 0.2.0 or 1.0.0 and a restore. For a published bundle,
add `--marketplace` to verify its origin and digest through the Marketplace.
When the digest changes,
use `--export-smoke smoke.json` to save the tested examples and run again
without that flag. `forgejo_probe.py` starts and removes its own pinned local
Forgejo container. It probes the API directly; the plugin tests use loopback
responses.
`guided_cases.py` checks the initial 13 actions. `installed_cases.py` checks
the other mappings against the pinned API and records their IDs and the
bundle digest in `target/expanded-results.json`. `--expanded-only` runs
that second suite in isolation. See [the usability test script](USABILITY.md).

The tag workflow requires `REQUIRE_FULL_CATALOG=1 python3 -B test_contract.py`.
Keep the 455-operation execution check, the
participant review, sensitive-route review and release approval as separate
requirements before tagging.

## Previous versions

For workflows pinned to 1.0.0, see the [1.0.0 setup and protected
bindings](https://github.com/wormation/plugin-forgejo/blob/v1.0.0/README.md).
The following instructions apply only to the 0.2.0 checkout.

### Version 0.2.0

`forgejo` 0.2.0 provides **Integrations → Forgejo** (`forgejo.repository`).
Use a server and workers **v0.33.0 or later** with protocol 0.3,
`forgejo-api`, `required-http-credential`, `binary-download` and
`download-envelope` support.

### Connect an instance

1. Verify the `.wormation-plugin` checksum and signature according to your
   installation policy. Install it in the target tenant. Approve the exact
   hostname, HTTP credentials and both operations (`forgejo-api` and
   `binary-download`) for this version's qualified kind. Private destinations
   also need the tenant network allowlist.
2. Save a Forgejo API credential with the exact HTTPS instance root, e.g.
   `https://git.example.org/forge`, and a token scoped to the intended
   repositories and operations. Alternatively use a compatible origin-bound
   HTTP credential, such as Bearer, if your instance accepts it. Marketplace
   access does not grant workflow access.
3. Select the credential and set `baseUrl` to the fixed instance root, without
   `/api/v1`, query, fragment or expressions. Supply `owner` and `repository`.
   To try a read, import `smoke.json`, replace the example instance, bind your
   account and pass `[{"owner":"team","repository":"tools"}]`.

### Operations

| Operation | Input |
| --- | --- |
| `issues` (default) | List issues |
| `createIssue` | JSON `body`, e.g. `{"title":"Check build"}` (default `{}`) |
| `pullRequests` | List pull requests |
| `pullRequest` | Pull request `number` |
| `repository` | Get repository details |
| `file` | Relative `filePath`, e.g. `src/logo.png`, and optional `ref` |

JSON calls preserve ordered `query` pairs, including repeated keys.
By default, the next node receives the API data directly. For example, a list
of two issues produces two items. Map `{{ $json.number }}` to each issue's
number and `{{ $json.body }}` to its description. An empty list produces no
items, so downstream actions skip it. Objects keep all their fields, including
`body`, `status`, `headers` and nested arrays. Only the outer array splits;
duplicates and input order are preserved. Non-object entries and scalar
responses use `value`. A top-level JSON `null` or empty response yields `{}`.

Select **Raw data (full response)** (`useRawData: true`) for one item per
successful request with `status`, `headers` and the complete `body`, including
`[]`. This is a fixed boolean; omit it or use `false` for direct items.
The switch leaves outgoing issue payloads and HTTP error handling unchanged.

File reads hide and ignore the switch and `query`. Pass an unescaped branch name such
as `feature/a` or leave `ref` empty for the default branch. Paths allow
64 segments and 4096 bytes; empty segments, traversal, backslashes and
control characters fail. The worker stores bytes and returns `status`,
`headers` and `binary` (`id`, `size`). Use `{{ $json.binary.id }}` in
**JSON and Base64 File → Encode Base64** to read the bytes downstream.

Expressions render per item. The non-batched host allows 16 requests,
2 MiB per JSON response and 64 MiB total downloads per invocation. More
than 16 inputs fail before dispatch. The combined output is limited to
100,000 items and 16 MiB of serialized JSON. Exceeding either limit fails
the execution. Lower host limits still apply. Check Forgejo before retrying
an uncertain issue creation; retrying can duplicate writes.

### Upgrade from 0.1.0 (breaking)

1. Keep the old version, credentials and grants enabled for published flows
   and pending runs. Install, approve and enable 0.2.0 separately. The native
   replacement catalog still targets its approved 0.1.0 package.
2. Upgrade a draft and review its exact package pin. For detail and create
   operations, change `{{ $json.body.id }}` to `{{ $json.id }}`. For lists,
   replace `{{ $json.body[0].number }}` with `{{ $json.number }}` **only if**
   each entry should trigger the next action. To keep the old expressions,
   counts and HTTP metadata, enable **Raw data (full response)**.
3. Save, reopen and test the draft with empty and multi-item responses.
   Review downstream writes before publishing. To roll back, restore and
   republish the previous revision. Avoid replaying completed writes.

### Build and verify the `v0.2.0` checkout

Use Rust with `wasm32-unknown-unknown`, SDK 0.3.0 (locked), `wasm-tools`
and a compatible packer. Installed parity needs Docker, Python 3 and the
core checkout's debug server, Admin UI `buf` and isolated loopback worker
from `crates/plugin-host/fixtures/mock_worker.py`.

```sh
cargo fmt --check
cargo test --locked
cargo clippy --locked --all-targets -- -D warnings
sh build.sh
wasm-tools component wit plugin.wasm
core=../../wormation
"$core/target/debug/wormation-server" plugin pack --manifest manifest.toml \
  --component plugin.wasm --output target/forgejo.wormation-plugin
python3 -B parity.py --wormation "$core"
```

Use a fresh pack output path. The export must be `wormation:node/node@0.3.0`.
CI uploads `forgejo-candidate`. Use `--bundle PATH` to select a bundle.
When the component digest changes, run with `--export-smoke smoke.json`
to refresh the import fixture after verification, then rerun without this
flag to check the saved fixture. Add `--previous-bundle PATH` with the
published 0.1.0 package to verify draft upgrade and rollback.

For the separate native replacement test, pass `--migration --bundle PATH`
with the **official 0.1.0 package**. This checks editor and MCP review,
publication, restore and version isolation. Service calls use the loopback
fixture. `--marketplace` additionally requires a published package and
fetches it for provenance verification. Version tags use the shared
[release workflow](https://github.com/wormation/plugin-release-action).
