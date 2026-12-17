# Forgejo for Wormation

`forgejo` 0.1.0 provides **Integrations → Forgejo** (`forgejo.repository`).
Use a server and workers **newer than v0.32.0** with protocol 0.3,
`forgejo-api`, `required-http-credential`, `binary-download` and
`download-envelope` support. The development reference is core `8f82701`.

## Connect an instance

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

## Operations

| Operation | Input |
| --- | --- |
| `issues` (default) | List issues |
| `createIssue` | JSON `body`, e.g. `{"title":"Check build"}` (default `{}`) |
| `pullRequests` | List pull requests |
| `pullRequest` | Pull request `number` |
| `repository` | Get repository details |
| `file` | Relative `filePath`, e.g. `src/logo.png`, and optional `ref` |

JSON calls preserve ordered `query` pairs and return `status`, `headers`
and `body`. File reads ignore `query`; pass an unescaped branch name such
as `feature/a` or leave `ref` empty for the default branch. Paths allow
64 segments and 4096 bytes; empty segments, traversal, backslashes and
control characters fail. The worker stores bytes and returns `status`,
`headers` and `binary` (`id`, `size`). Use `{{ $json.binary.id }}` in
**JSON and Base64 File → Encode Base64** to read the bytes downstream.

Expressions render per item. The non-batched host allows 16 requests,
2 MiB per JSON response and 64 MiB total downloads per invocation. Larger
input sets fail before dispatch. Keep native flows needing higher limits or
unsupported URLs. Review replacement in a draft, verify the pin and grants,
then publish separately. Restore and republish the native revision to roll
back. Keep pinned versions available for pending runs. Check Forgejo before
retrying an uncertain issue creation; retrying can duplicate writes.

## Build and verify

Use Rust with `wasm32-unknown-unknown`, SDK 0.2.0 (locked), `wasm-tools`
and a compatible packer. Installed parity needs Docker, Python 3 and the
core checkout's debug server, Admin UI `buf` and isolated loopback worker
from `crates/plugin-host/fixtures/mock_worker.py`.

```sh
cargo test --locked
cargo clippy --locked --all-targets -- -D warnings
sh build.sh
core=../../wormation-forge-233
"$core/target/debug/wormation-server" plugin pack --manifest manifest.toml \
  --component plugin.wasm --output target/forgejo.wormation-plugin
python3 parity.py --wormation "$core"
```

CI uploads `forgejo-candidate`. Use `--bundle PATH --export-smoke smoke.json`
to verify its installed pin and export the import fixture. Add `--migration`
on a host with the official replacement pin to exercise editor and MCP
review, publication, restore and version isolation. Service calls use the
loopback fixture. `--marketplace` additionally requires a published package
and fetches it for provenance verification. Version tags use the shared
[release workflow](https://github.com/wormation/plugin-release-action).
