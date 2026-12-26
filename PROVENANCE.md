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
place in a workflow. Version 3 maps 454 operations. The remaining 58
appear only in the inventory and index: three require Basic or reverse-proxy authentication,
one needs a job token, ten use federation signatures and 44 require
protected handling of sensitive inputs or results.

## API observations and version boundaries

The 2.1 candidate bench found an authentication restriction missing from
the snapshot. On 17.0.4 both an administrator and a regular account with
`write:user` received 401 `auth method not allowed` on `POST /user/keys`.
The [router](https://codeberg.org/forgejo/forgejo/src/tag/v17.0.4/routers/api/v1/api.go)
requires `reqBasicOrRevProxyAuth()` for `user.CreatePublicKey`. The token
connection cannot satisfy it. Version 3 retires `userCurrentPostKey` and
keeps the original endpoint in the inventory as unavailable. A separately
seeded public key allows independent read and delete tests.

The generated routes retain the documented success codes and additionally
recognize these 17.0.4 responses:

| Operation | Observed receipt |
|---|---|
| `adminRemoveRuleFromQuotaGroup`, `unlinkPackage` | 204, empty |
| `issueRemoveIssueBlocking`, `issueRemoveIssueDependencies` | 201, issue object |
| `repoTransfer` to a user who must accept | 201, repository with pending transfer |
| `repoApplyDiffPatch` with a plain unified diff | 201, file response |

The instance actor returns a profiled JSON-LD document on both 15.0.2
and 17.0.4. Only this route also accepts `application/ld+json`. Empty GPG
signing key responses can have no media type. Some list endpoints return
JSON `null` when empty, including job searches, timelines, reactions and
issue templates. `src/calls.rs` limits this exception to named routes;
raw mode retains `null` and direct mode emits zero rows.

The `AccessToken` and `OAuth2Application` header descriptions alone cannot
establish where issued secrets appear. The core disposable Forgejo probe
(`crates/plugin-host/fixtures/forgejo_contract.py`) found `sha1` in the
token creation response body and `token` and `uuid` in the repository runner
registration body. Version 1 used approved worker capture for these operations.

`forgejo_probe.py` checks the same 17.0.4 build on loopback. On a private
repository it verified repository search `data` and `ok`, issue and comment
creation (201), Link paging, empty pull requests, the empty `workflow_runs`
array, the raw README response (`text/plain`), release ID and asset listing.
Raw and named form file uploads and an `external_url` form each returned
201. Both file sizes matched the 256-byte sample. Creating a confidential
OAuth application returned `client_secret` in JSON; its subsequent GET did
not return a usable secret. Keep this route out of ordinary HTTP.

The same probe verifies issue and issue-comment `attachment` forms with
`review.txt` (201, size and ID checked against the list). A `form.bin`
octet-stream part on an issue received 422 on the default instance. Verify
the instance's attachment settings before retrying. Contents returns an
object for a file and an array for a directory. Empty tasks use
`workflow_runs: []`, topic lists and searches use `topics`, and wiki history
uses `commits`. A two-entry tree with `per_page=1` returned `truncated: true`
and `total_count: 2` even on page two. Check the total before requesting
another page.

With federation enabled, the instance actor returned `application/ld+json`.
The user outbox rejected Basic authentication with 400 and required a
request signature. The instance and repository outboxes returned 405 with
`Allow: GET` on POST. The [17.0.4 router](https://codeberg.org/forgejo/forgejo/src/tag/v17.0.4/routers/api/v1/api.go)
registers both as GET. `operations.jsonl` preserves the two Swagger POST
entries and marks both operations unavailable.

`federation_probe.py` provisioned a temporary signing key on a fresh
sender and checked the published actor, owner and public key. The receiving
17.0.4 instance rejected the unsigned control and verified RSA-SHA256 on
seven GETs (two actors, three outboxes, a Note and its Create activity)
and three POSTs (instance Announce 204, repository Like 204, user Follow
202). Outboxes returned `OrderedCollection` as `application/ld+json`.
The fixture uses HTTP on a disposable Docker network and permits unsigned
discovery on the sender. This direct probe is independent of the token plugin.

The extended probe confirms that PATCH of a confidential OAuth application
also returned `client_secret` in JSON. User and organization secret PUTs
returned empty 201 and 204 replies on creation and update. User, organization,
repository and administrator runner registrations all returned `id`, `uuid`
and `token`; lists did not expose a usable token. All four corresponding
registration-token reads returned JSON `token`. Enrollment and declaration
also worked for the legacy administrator registration token.

Administrator issuance returned `sha1` in the body. Both administrator and
account token lists exposed the last eight characters in `token_last_eight`.
With an all-scopes token, listing the owner's tokens succeeded, while
creating and deleting them returned 401. Basic authentication returned
201 and 204 respectively. The separate administrator DELETE endpoint
accepted the admin's token and returned 204. The disposable account has no
second factor. The probe never prints credentials or response bodies.

Both OAuth responses authenticated at `/login/oauth/introspect` with a
fixed inactive token. A fresh Actions job token read its own run. The
64-byte GPG challenge was signed using a disposable external key; Forgejo
returned 200 with the verified key. Other direct checks covered disabled
webhooks at all four scopes, account creation and reset, Git hook reads
and edit, a private import, and push mirror creation, list and get.
`parity.py` uses synthetic responses for the 454 supported operations.
The [separate live matrix](bench/README.md) runs each operation through
the installed plugin on a disposable Forgejo instance. Direct probes also
cover excluded operations to document why they need additional safeguards.
