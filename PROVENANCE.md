# Forgejo API snapshot

`swagger.v1.json` is the project-supplied Swagger 2.0 document for Forgejo
17.0.4+gitea-1.22.0, base path `/api/v1`. Its embedded license notice reads:

> This file is distributed under the MIT license for the purpose of interoperability

See [MIT](https://opensource.org/licenses/MIT). The snapshot is unchanged.
SHA-256: `d8223d2e7ab7d69c7963139309e262d5d1ffbf00eeba45b426b410c14ab19c98`.

Run `python3 -B catalog.py` to regenerate `operations.jsonl` and
`python3 -B catalog.py --check` to compare it. Each line records a distinct
operation, including parameter constraints and the response schema or local
reference for each success status. Resolve definition references in the pinned
input. The review column flags candidate risks for manual review. A row is
neither an execution grant nor a claim of passing integration tests.

The declared 512 operations include 10 deprecated operations. There are 141
array responses, 104 page/limit pairs, one page/per_page and one page-only
route. Only the first tag counts. No fetch or schema interpretation takes
place in a workflow.

## Evidence required before release

The `AccessToken` and `OAuth2Application` header descriptions alone cannot
establish where issued secrets appear. The core disposable Forgejo probe
(`crates/plugin-host/fixtures/forgejo_contract.py`) found `sha1` in the
token creation response body and `token` and `uuid` in the repository runner
registration body. These operations need approved worker capture. Verify
additional sensitive routes independently. Also confirm ActivityPub inbox
bodies, `ForgeOutbox` collections, media and pagination against the same
server version before enabling them.
