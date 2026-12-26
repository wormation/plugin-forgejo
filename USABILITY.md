# Forgejo guided workflow test

Invite a participant unfamiliar with the Forgejo REST API. Start each task
from an empty canvas. Keep the operation index and example drafts out of
view until after the first attempt.

## Facilitator setup

From the plugin checkout, use the [local build](README.md#reproduce-locally)
and the core checkout with its debug server, installed Admin UI dependencies
and disposable worker from `crates/plugin-host/fixtures/mock_worker.py`.
Start Docker and use a private terminal:

```sh
python3 -B review.py target/forgejo-3.0.0.wormation-plugin
```

For a fresh build substitute its actual bundle path. The launcher creates
a disposable Postgres database, loopback worker, temporary editor and
saved **Forgejo review** connection. Open the printed local editor in a
private window. Use the temporary sign-in shown in the terminal. Give the
participant only the connection name, repository `team/tools`,
label `Review`, file `src/guide.md` and branch
`feature/a`. The issue and comment writes increment counters in the terminal;
they never reach Forgejo. Use State = Closed for the empty case. The synthetic
responses support the tasks below; they do not model general Forgejo state.
Press Enter in the terminal to stop the session and delete the test data.
`--check` exercises startup, filtering and simulated comments, then exits.
For the facilitator: three issues are open, two have the Review label and
none are closed. Only one of the two workflow runs failed. Keep these counts
private until the participant has predicted the downstream writes.

For the live picker task, stop the simulation and use the same bundle:

```sh
bash bench/check-forgejo.sh --review target/forgejo-3.0.0.wormation-plugin
```

Follow the [bench prerequisites](bench/README.md). The facilitator signs in
privately at the printed loopback address with the temporary bootstrap password
from `bench/.state/env`. Keep the terminal and credentials out of view. There
is one saved **Forgejo review** connection with read-only scopes. Start a new
flow and supervise the session. Press Enter in the terminal to remove the
bench. This mode reports the two digests and collects no participant data.

## Participant tasks

1. Find open issues. Keep only the ones needing a review. Comment on each
   with its title. Repeat with no matches and inspect the call count.
2. Find your repositories, then list the pull requests in each.
3. Find failed workflow runs. Prepare an issue with the run title and URL.
4. List the files attached to the latest release. Download a repository
   file from a branch with a slash in its name.

Try **Look up** for `team/tools` in combined mode. In separate mode pick
`team`, `tools`, then `Review` or `feature/a`. Verify the value after saving
and reopening. Repeat with manual values and the field grant disabled.

On the [disposable Forgejo bench](bench/README.md), use the pull request titled **Add
guide**. Its local number is 3 and its database ID is different. Ask the
participant to choose it by title, save, reopen, and check that the value is
`3`. Change the repository to `site` and check for the stale choice warning.
Repeat with a mapped number. Check both inspector sizes for clipped help on
the longest forms (Issues and Projects), protected file patterns, mirror
intervals, and IDs shared across resources. Check that the account's SSH
key actions allow listing, reading and deleting keys only. Verify that the
participant can find the migration instructions for a v2 creation step.

Ask the participant to predict how many times the next node will run before
enabling a write. Try both the sidebar and expanded view. Change resource,
switch repository input modes, save, reopen, then repeat using the keyboard.
Ask which identifiers were unclear and where help was needed. Record the
task, selected labels, expected and actual output, points of confusion and
needed hints. Exclude credentials, account names and private project data.

Revise the affected labels, hints, defaults or examples and repeat the
affected tasks before generating the remaining forms. Record the tested
component digest and anonymized observations with the plan.

| Task | Found unaided? | Predicted / observed items or writes | Confusing fields, labels or hints | Retest result |
|---|---|---|---|---|
| Issue triage | | | | |
| My work | | | | |
| Failed build | | | | |
| Release and file | | | | |
| Live pull request picker and parent changes | | | | |
| Field help, keyboard and SSH key migration | | | | |
