# Forgejo for Wormation

## Guided catalog · 1.0.0 development

This candidate maps all [512 inventoried operations](PROVENANCE.md)
across 64 node types, including dedicated credential consumers. The
[operation index](OPERATIONS.md) lists each selector, filter and result.
For local verification use the packer, server, worker and editor at
Wormation `85d8f4c0ce24de08271675166faac6fd070b45cb` or a compatible
successor. `smoke.json` contains five inactive drafts pinned to the local
component. Use a disposable Forgejo instance for testing.

Approve the instance hostname and HTTP credentials. For **Forgejo**, approve
`forgejo-api` and `binary-download`. **Forgejo · Comments** needs `forgejo-api`
and uses batched execution. Both use `automatic_retry = false`. Choose optional
lookup permissions per field; type or map the values when those are unavailable.
Use a saved `forgejoApi` account, enter the matching instance URL including any
subpath, and start with **Account → Get current user**. Check `{{ $json.login }}`.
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

Use the combined **Owner/Repository** mode for branch and label lookups.
For expressions or separate fields, enter a branch or label manually. Start
with one page. **Return all pages** stages each input's rows until completion,
subject to 16 total requests. Use a Loop for larger inputs. Raw mode always
returns a single page. Check the downstream count before enabling a write.
Both writes in the examples are disabled. Rebind the connection and inspect
the instance, repository and data before enabling them. Verify any uncertain
write directly in Forgejo before retrying.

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
- **Set repository secret** requires an approved protected input. **Create
  access token** and **Register repository runner** require protected capture.
  An administrator binds a dedicated connection, exact target and source or
  new destination in the plugin settings. Review and confirm the same
  binding in the flow. Outputs are public receipts only. After an uncertain
  write, ask an administrator to verify or revoke it and reconcile the
  binding before retrying.
- Account token creation and revocation use separate origin-bound Basic
  connections. Revoke by numeric ID. Never enter token text in a workflow.
  Check whether the instance requires an additional authentication factor;
  this build has no interactive second-factor prompt.

### Protected bindings

In the plugin settings choose **Protected HTTP bindings**, the action,
the exact service root and a dedicated connection. Reusing an ordinary
connection will prevent its use elsewhere. The editor offers approved
targets for the selected connection. Select and confirm the same binding.
These operations have no raw response mode.

- Scoped actions need `protected-forgejo-v2` in addition to the grants
  listed in the operation index. Token lists return IDs only. Hook and
  mirror reads omit scripts, URLs, credentials and errors. The worker
  emits one item per approved record. Use page and limit on the binding.
- Store secret values, passwords and Git hook scripts as `protectedValue`
  inputs. A script runs on the Forgejo server. Review it before binding.
  Webhooks start disabled. Approve the HTTPS destination host separately
  for webhooks, mirrors, repository imports and OAuth redirect URIs.
- Issue tokens with explicit scopes including user read. Use **Verify an
  issued token** to test a captured account. For registration tokens,
  **Enroll with a registration token** must match the original scope and
  runner name. Declare the resulting runner in that scope. Declaration
  sets version `wormation` and clears labels. Confidential OAuth creation
  and updates seal the client ID and secret. **Verify an issued OAuth
  client** authenticates with an inactive introspection token.
- **Read current Actions run ID** accepts a dedicated `forgejoJob` connection
  with an automatic job token for up to 15 minutes after connection creation.
  **Capture GPG challenge** binds a registered 16-digit uppercase key ID.
  Obtain the same challenge as that user directly from Forgejo and sign
  its bytes externally. Bind the original connection, key ID, captured
  challenge and a protected JSON input containing `challenge` and
  `armored_signature` to **Verify external GPG proof**.
- Signed reads and sends require `protected-forgejo-sign`, the receiving
  root and a separate approved actor host. A `forgejoActor` connection
  holds the signing user URL and matching RSA key (base64 PKCS#8 DER).
  Check ownership of the published `#main-key`. The worker sends only
  the approved read or the fixed Announce (instance), Like (repository)
  or Follow (user). Check federation settings on both instances.

### Draft upgrades

Keep old releases installed. In a separate draft, review the target digest
and grants. The upgrade maps `issues` (also the omitted default) and
`createIssue` to Issues, `pullRequests` and `pullRequest` to Pull requests,
`repository` to Repositories and `file` to Code. The six operation values
stay unchanged. Existing create bodies open in JSON mode. A 0.1.0 upgrade
keeps full responses for JSON operations. Review query names, retries and
downstream counts. Remove unsupported query rows or map them explicitly.
Restore the old revision to roll back; avoid replaying writes.

### Reproduce locally

The standalone build uses the released SDK 0.3.0 with `guest-v3` and
`forms`. `check_sdk.py` verifies the same sources against the packaged 0.4.0
candidate in a temporary directory. Pin the published SDK before release.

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
  --component plugin.wasm --output target/forgejo-guided.wormation-plugin
python3 -B parity.py --wormation "$core" --bundle target/forgejo-guided.wormation-plugin
python3 -B forgejo_probe.py
python3 -B federation_probe.py
python3 -B check_sdk.py ../../plugin-sdk/dist "$core/target/debug/wormation-server"
```

Use a fresh pack output path. `parity.py` requires the core debug server,
loopback fixture worker, `buf`, Python 3.11+ with `cryptography` and Docker.
The direct GPG probe also needs `gpg`. Add `--previous-bundle PATH` to
verify an upgrade from 0.1.0 or 0.2.0 and a restore. When the digest changes,
use `--export-smoke smoke.json` to save the tested examples and run again
without that flag. `forgejo_probe.py` starts and removes its own pinned local
Forgejo container. It probes the API directly; the plugin tests use loopback
responses. `federation_probe.py` creates two disposable instances.
`guided_cases.py` checks the initial 13 actions. `installed_cases.py` checks
the other mappings against the pinned API and records their IDs and the
bundle digest in `target/expanded-results.json`. `--expanded-only` runs
that second suite in isolation. See [the usability test script](USABILITY.md).

The tag workflow requires `REQUIRE_FULL_CATALOG=1 python3 -B test_contract.py`.
Keep the 512-operation execution check, the
participant review, sensitive-route review and release approval as separate
requirements before tagging.

## Released plugin · 0.2.0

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
