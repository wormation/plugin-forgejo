"""Compile task-specific controls and closed request shapes from local definitions."""

import json
import re
from collections import defaultdict

from catalog import resolve
from policy import DOWNLOADS, UPLOADS


def words(name):
    return (
        re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name.replace("_", " ").replace("-", " "))
        .capitalize()
        .replace(" id", " ID")
    )


def field(prefix, key):
    return prefix + "".join(
        part[:1].upper() + part[1:] for part in re.split("[-_]", key)
    )


def contract(spec, schema):
    source = resolve(spec, schema)
    result = {
        k: source[k]
        for k in ("type", "enum", "format", "minimum", "maximum", "required")
        if k in source
    }
    for k in ("items", "additionalProperties"):
        if isinstance(source.get(k), dict):
            result[k] = contract(spec, source[k])
    if "properties" in source:
        result["properties"] = {
            name: contract(spec, item) for name, item in source["properties"].items()
        }
    return result


def example(shape):
    if shape.get("enum"):
        return shape["enum"][0]
    return {
        "object": {},
        "boolean": False,
        "integer": 1,
        "array": [],
        "string": "example",
    }.get(shape.get("type"), {})


def control(name, label, shape, *, required=False, description=""):
    kind = shape.get("type")
    f = {"name": name, "label": label, "required": required}
    choices = shape.get("enum")
    if choices or kind == "boolean":
        f.update(
            type="select",
            runtimeExpression=False,
            options=([{"value": "", "label": "Omit"}] if not required else [])
            + [
                {"value": str(k), "label": str(k)} for k in choices or ["true", "false"]
            ],
        )
    elif kind in ("object", "array"):
        f.update(
            type="code",
            expression=True,
            jsonTemplate=True,
            placeholder=json.dumps(example(shape)),
        )
    else:
        f.update(
            type="text"
            if label in ("Body", "Description", "Message", "Text", "Content")
            else "string",
            expression=True,
        )
    if description:
        f["description"] = description
    elif kind == "integer":
        f["description"] = "Use decimal digits. Map large IDs as strings."
    elif shape.get("format") in ("date", "date-time"):
        f["placeholder"] = (
            "2026-01-15" if shape["format"] == "date" else "2026-01-15T12:00:00Z"
        )
    return f


def help_text(schema, group):
    hints = {
        "address": "Choose separate fields to browse repository resources, or enter owner/repository together.",
        "message": "Each input posts one comment. Check the item count before running.",
        "body": 'Enter one issue object per input, e.g. {"title":"Build failed","labels":[4]}. Use repository label IDs.',
        "uploadMode": "Both file modes read binary.id. Choose External link to reference an existing HTTPS file.",
        "bodyReadOnly": "Keep the key read-only unless its holder needs to push changes.",
        "bodyRepoAdminChangeTeamAccess": "Let repository administrators change which teams have access.",
        "bodyEnableRepoUnitHints": "Show Forgejo hints about repository features on your account.",
        "bodyUserName": "Login to record time for, e.g. ada. Leave blank for your own account.",
        "bodyReturnRunInfo": "Request the dispatched run's details so you can use its ID in the next step.",
        "bodyAllowMaintainerEdit": "Let maintainers edit the source branch of this pull request.",
        "bodyForceMerge": "Request a merge despite unmet checks. Verify the head commit and required reviews first.",
        "bodyMergeWhenChecksSucceed": "Schedule the merge for when the checks pass. Verify the final state in Forgejo.",
        "bodyAllowManualMerge": "Allow marking a pull request as merged after merging it outside Forgejo.",
        "bodyAutodetectManualMerge": "Detect merges made outside Forgejo. Check the result if commits were rewritten.",
        "bodyAllowRebaseExplicit": "Allow a rebase followed by a merge commit (--no-ff).",
        "bodyAllowRebaseUpdate": "Allow rebasing a pull request branch onto its updated base.",
        "bodyDefaultAllowMaintainerEdit": "Allow maintainers to edit pull request source branches by default.",
        "bodyGloballyEditableWiki": "Allow edits beyond the repository's usual writers. Review wiki access before enabling.",
        "bodyGitContent": "Copy files from the template repository.",
        "bodyGitHooks": "Copy server-side hooks from the template. Review their code before enabling.",
        "bodyWebhooks": "Copy webhook settings from the template. Check delivery destinations first.",
        "bodyProtectedBranch": "Copy the template's branch protection settings.",
        "bodyAvatar": "Copy the template repository's avatar.",
        "bodyTopics": "Copy the template repository's topics."
        if group == "projects"
        else 'Replace the repository topics with a JSON array, e.g. ["docs","examples"].',
        "bodyBranchName": "Legacy branch protection field. Prefer Rule name for a new rule.",
        "bodyBlockOnOfficialReviewRequests": "Block merging while required review requests are still pending.",
        "bodyBlockOnOutdatedBranch": "Require the pull request branch to be up to date with its base before merging.",
        "bodyDismissStaleApprovals": "Dismiss earlier approvals when new commits are pushed.",
        "bodyIgnoreStaleApprovals": "Exclude approvals of earlier revisions from the required count.",
        "bodyEnableApprovalsWhitelist": "Count approvals only from the listed users and teams.",
        "bodyEnableMergeWhitelist": "Restrict merging to the listed users and teams.",
        "bodyEnablePush": "Allow direct pushes to matching branches, subject to the push restrictions.",
        "bodyEnablePushWhitelist": "Restrict direct pushes to the configured users, teams and allowed deploy keys.",
        "bodyPushWhitelistDeployKeys": "Allow deploy keys with write access to push to the protected branch.",
        "bodyEnableStatusCheck": "Require the checks listed in Status check contexts before merging.",
        "filterAll": "On reads, include notifications already marked as read. On updates, apply the change to all notifications in scope.",
        "filterIncludeDesc": "Search team descriptions as well as team names. Forgejo defaults to true.",
        "filterOnlyPerformedBy": "Limit the feed to actions performed by the requested user.",
        "filterAssigned": "Only items assigned to the connected account.",
        "filterCreated": "Only items opened by the connected account.",
        "filterMentioned": "Only items that mention the connected account.",
        "filterReviewed": "Only pull requests reviewed by the connected account.",
        "filterReviewRequested": "Only pull requests requesting a review from the connected account.",
        "filterBinary": "Include binary file changes in the patch. This can increase the download size.",
        "filterStyle": "Update the pull request branch by merging or rebasing onto the base branch.",
        "filterWhitespace": "Choose how file comparisons handle spaces. Use ignore-eol to ignore trailing whitespace.",
        "filterRecursive": "Include nested files and directories. Check page size for large trees.",
        "filterPath": "Limit the commit history to a repository path, e.g. src/guide.md.",
        "filterPattern": "Search for repositories on disk that Forgejo has not adopted.",
        "bodyAutoInit": "Create an initial commit with the requested template files.",
        "bodyGitignores": "Comma-separated .gitignore template names, e.g. Go,Python. Enable Auto init.",
        "bodyIssueLabels": "Name of a label set from List label templates.",
        "bodyLicense": "License template name from this instance, e.g. MIT. Enable Auto init.",
        "bodyReadme": "README template name, e.g. Default. Enable Auto init.",
        "bodyTemplate": "Allow other repositories to be generated from this repository.",
        "bodyDefaultMergeStyle": "Choose an enabled merge method, e.g. merge, rebase or squash.",
        "bodyDefaultUpdateStyle": "How to update a pull request branch: merge or rebase.",
        "bodyBrowserDownloadUrl": "Only for an existing external attachment. Use a public HTTPS URL with no credentials.",
        "bodyColor": "Six hexadecimal digits, e.g. 009966.",
        "bodyExclusive": "Only one label in this scope can be applied at a time.",
        "bodyState": "Commit check result: pending, success, failure, error, warning or skipped."
        if group == "commits"
        else "Use open to reopen or closed to close.",
        "bodyStateissueEditMilestone": "Use open to reopen or closed to close the milestone.",
        "bodyReason": "Reason for locking the conversation, e.g. resolved.",
        "bodyOldBranchName": "Deprecated. Prefer Old ref name for the source revision.",
        "bodyOldRefName": "Branch, tag or commit to start from, e.g. main.",
        "bodyFromPath": "Original file path when moving or renaming a file, e.g. src/old.md.",
        "bodyForceOverwriteNewBranch": "Replace the target branch even if it already exists. Check its current tip first.",
        "bodySignoff": "Append a Signed-off-by line to the commit message.",
        "bodyPath": "Changed file relative to the repository root, e.g. src/guide.md.",
        "bodyRef": "Git reference associated with the issue, e.g. refs/heads/main.",
        "bodyLanguage": "Locale supported by this instance, e.g. en-US.",
        "bodyDiffViewStyle": "Use split for side-by-side changes or unified for a single column.",
        "bodyMergeMessageField": "Message body for the merge commit.",
        "bodyMergeTitleField": "First line of the merge commit message.",
        "bodyNewOwnerRequired": "Login of the account or organization receiving the repository.",
        "bodyUsernameRequired": "Account or organization login, e.g. ada.",
        "bodyAssignee": "Account login, e.g. ada.",
        "filterSubject": "Quota subject, e.g. size:repos:all for repository storage.",
        "filterFingerprint": "Public key fingerprint as displayed by Forgejo. Never enter private key material.",
        "filterSha": "Branch, tag or commit SHA to start listing commits from.",
        "filterTeam": "Team name, e.g. Editors. Set Owner to the organization login.",
        "filterFiles": "Include the files changed by each commit. Large diffs increase the response size.",
        "filterFormat": "Choose text for log lines or ndjson for one JSON object per line.",
        "filterUser": "Account login, e.g. ada.",
        "pathBase": "Target branch name, e.g. main.",
        "pathHead": "Source branch name, e.g. feature/a.",
        "pathTeam": "Team name in the repository's organization, e.g. Editors.",
        "pathFlag": "Repository flag name, e.g. checked. Requires administrator access.",
        "pathTarget": "Login of the account being followed.",
        "pathUser": "Account login, e.g. ada.",
        "pathType": "Package format, e.g. generic, npm or container.",
        "pathVersion": "Exact published package version, e.g. 1.0.0.",
        "pathCollaborator": "Login of the account with repository access.",
        "pathName": {
            "projects": "Remote name of the push mirror. Verify the destination in repository settings before deleting.",
            "protection": "Name of the existing branch protection rule, e.g. main.",
            "instance": "Use the exact name from the selected template list.",
            "packages": "Package name as published under this owner.",
        }.get(group, ""),
        "externalUrl": "Public HTTPS URL without a query string, e.g. https://example.org/build.zip. Do not include credentials.",
        "bodyIndexRequired": "Issue number in the related repository. For #42 enter 42 or map {{ $json.number }}.",
        "bodyOwnerRequired": "Owner of the related issue, e.g. team."
        if group == "issues"
        else "User or organization that will own the new repository.",
        "bodyRepoRequired": "Project name only, e.g. tools. This can differ from the current repository.",
        "bodyTimeRequired": "Duration in seconds, e.g. 3600 for one hour.",
        "bodyLimit": "Storage limit in bytes, e.g. 5000000 for 5 MB.",
        "bodySubjects": 'JSON array of quota subjects, e.g. ["size:repos:all"].',
        "bodyRules": 'JSON array of quota rules with name, byte limit and subjects, e.g. [{"name":"budget","limit":5000000,"subjects":["size:repos:all"]}].',
        "bodyGroupsRequired": 'JSON array of quota group names, e.g. ["builders"].',
        "bodyArmoredPublicKeyRequired": "Paste the complete ASCII-armored GPG public key block. Never paste a private key.",
        "bodyArmoredSignature": "ASCII-armored signature for the Forgejo verification challenge.",
        "bodyKeyRequired": "One OpenSSH public key line, including the key type. Never supply the private key.",
        "bodyValueRequired": "Plaintext Actions variable. Do not store credentials here.",
        "bodyRequiredApprovals": "Minimum number of approving reviews required before merging.",
        "bodyNamePattern": "Tag name or glob, e.g. v* for version tags.",
        "bodyRuleName": "Branch name or protection pattern, e.g. release/*.",
        "bodyEvent": "Review action, e.g. PENDING for a draft or APPROVED to approve the changes.",
        "bodyPriors": "Also dismiss earlier reviews from this reviewer.",
        "bodyComments": 'JSON array of review comments, e.g. [{"path":"guide.md","new_position":1,"body":"Check this line"}].',
        "bodyNewPosition": "Line number in the new file for the review comment.",
        "bodyOldPosition": "Line number in the original file for a comment on removed code.",
        "bodyExtraLinesCount": "Number of additional lines included in the review comment.",
        "bodyContent": "Reaction name, e.g. +1 for a thumbs-up.",
        "bodyDoRequired": "Merge strategy. Use manually-merged only after merging outside Forgejo.",
        "bodyTargetCommitish": "Branch or commit SHA to tag, e.g. main.",
        "bodyAuthor": 'Commit author as JSON, e.g. {"name":"Ada","email":"ada@example.org"}.',
        "bodyCommitter": 'Committer as JSON, e.g. {"name":"Ada","email":"ada@example.org"}.',
        "bodyDates": 'JSON timestamps for author and committer, e.g. {"author":"2026-01-15T12:00:00Z"}.',
        "bodyUnitsMap": 'JSON permissions by repository unit, e.g. {"repo.code":"read"}.',
        "bodyExternalWiki": 'JSON wiki settings, e.g. {"external_wiki_url":"https://wiki.example.org"}.',
        "bodyExternalTracker": 'JSON issue tracker settings, e.g. {"external_tracker_url":"https://issues.example.org"}.',
        "bodyInternalTracker": 'JSON issue settings, e.g. {"enable_time_tracker":true}.',
        "bodyEnablePrune": "Remove obsolete remote-tracking references when synchronizing the mirror.",
        "bodyTrustModel": "How Forgejo decides whether to trust a signed commit.",
        "bodyObjectFormatName": "Git object hash format. Check client compatibility before choosing SHA-256.",
        "bodyMode": "Markup rendering mode. Omit to use Forgejo's default renderer.",
        "bodyContext": "Repository context for resolving references, e.g. team/tools."
        if group == "instance"
        else "Name of the status check, e.g. ci/test.",
        "bodyBranchPath": "Branch path used to resolve relative links in markup.",
        "filterStep": "Step number from the job details. Step 0 is setup.",
        "filterAttempt": "Attempt number starting at 1. Omit for the latest attempt.",
        "filterQi": "Ignore case when matching the log search text (q).",
        "filterVisible": "Include inherited runners. Choose false to list only directly registered runners.",
        "filterPurge": "Permanently remove the user and associated data.",
        "filterVerification": "Include signature verification results for each commit.",
        "filterStat": "Include diff statistics for each commit. Disable for faster reads.",
        "filterNot": "Exclude commits matching this revision.",
        "filterSkipTo": "Start at this file path, e.g. src/main.rs.",
        "filterToStatus": "New notification status, e.g. read.",
        "filterLastReadAt": "Leave newer notifications unchanged. Use a timestamp such as 2026-01-15T12:00:00Z.",
        "filterPriorityRepoId": "Numeric ID of the repository to prioritize in search results.",
        "pathQuotagroup": "Quota group name, e.g. builders.",
        "pathQuotarule": "Quota rule name, e.g. budget.",
        "bodyProtectedFilePatterns": "Semicolon-separated globs, e.g. docs/**;*.lock. Changes to matching files block merging.",
        "bodyUnprotectedFilePatterns": "Semicolon-separated exceptions, e.g. docs/**;README.md. Check the branch's push rules first.",
        "bodyMirrorInterval": "Pull mirror sync duration, e.g. 8h or 90m. Respect the instance minimum.",
        "bodyContentRequired": "For Apply diff patch, paste a unified diff as plain text with a final newline. For file writes, use Base64 without a data URL prefix.",
        "bodyContentBase64": "Base64-encoded wiki source, e.g. SGVsbG8K for Hello and a newline.",
        "bodyShaRequired": "For Apply diff patch, use the branch tip commit SHA. For file changes, use the current blob SHA from Get contents.",
        "bodyImage": "Base64-encoded avatar image without a data URL prefix.",
        "bodyTarget": "Full actor URL on a trusted instance, e.g. https://git.example.org/api/v1/activitypub/user-id/1."
        if group == "profile"
        else "Branch or commit SHA to tag.",
        "bodyHead": "Source branch, e.g. feature/a or owner:feature/a for a fork.",
        "bodyBase": "Target branch name, e.g. main.",
        "bodyMilestone": "Numeric milestone ID from this repository.",
        "bodyLabels": "JSON array of label IDs from this repository, e.g. [4,7].",
        "bodyStatusCheckContexts": 'JSON array of required commit status names, e.g. ["ci/test"].',
        "bodyTeamIds": "JSON array of numeric team IDs, e.g. [4,7].",
        "bodyInputs": 'Workflow inputs as a JSON object, e.g. {"environment":"test"}.',
        "bodyRefRequired": "Branch or tag containing the workflow, e.g. main.",
        "bodyFilesRequired": "JSON array of file changes. Each entry needs an operation and path; encode content as Base64.",
        "bodyColorRequired": "Six hexadecimal digits, e.g. 009966.",
        "bodyPermission": "Access level, e.g. read, write or admin. Grant only the access needed.",
        "bodyCommitId": "Full commit SHA, e.g. the pull request head SHA.",
        "bodyHeadCommitId": "Expected head SHA. Refresh the pull request before merging.",
        "bodyMergeCommitID": "Commit SHA for a manual merge.",
        "pathJobId": "Use the job ID from List run jobs, distinct from the run ID.",
        "pathRunId": "Workflow run ID from List workflow runs, e.g. 27.",
        "pathArtifactId": "Artifact ID from this repository, distinct from the workflow run ID.",
        "pathAttachmentId": "Attachment ID from the selected parent's asset list.",
        "pathWorkflowfilename": "Workflow filename including extension, e.g. ci.yml.",
        "pathPageName": "Page slug from the wiki list, e.g. Home.",
        "pathDiffType": "Use diff or patch without a leading dot.",
        "pathSha": "Full Git object SHA from the corresponding commit, tree or blob.",
        "pathIndex": "Repository number, e.g. 42 for #42. Map {{ $json.number }}, not the database ID.",
        "pathComment": "Choose a file path and comment ID within the selected review, or map {{ $json.id }} from List pull review comments.",
        "pathIdentifier": "Label ID or name on this issue.",
        "pathRunnerId": "Use the runner ID from the same registration scope as this action.",
        "pathPosition": "Position of the issue in the pinned list.",
        "pathTask": "Use the task name from the instance cron list.",
        "pathSecretname": "Name only. Never enter the secret value.",
        "pathVariablename": "Actions variable name, e.g. BUILD_TARGET.",
        "pathOrg": "Organization login, e.g. team.",
        "pathUsername": "Account login, e.g. ada.",
        "filterQ": "Search text sent to Forgejo.",
        "filterUid": "Numeric account ID. Select a login or map {{ $json.id }}.",
        "filterSourceId": "Numeric authentication source ID from Forgejo's site administration.",
        "filterKeyId": "Public key ID (key_id), distinct from the repository deploy key ID.",
        "filterRef": "Branch, tag or commit SHA. Leave empty for the default branch.",
        "filterMilestones": "Comma-separated milestone names.",
        "filterLabels": "Comma-separated label names.",
        "filterShas": "Comma-separated Git blob SHAs.",
        "filterState": "Filter by state, e.g. open, closed or all.",
        "filterSince": "Start timestamp, e.g. 2026-01-15T12:00:00Z.",
        "filterBefore": "End timestamp, e.g. 2026-01-16T12:00:00Z.",
        "filterDate": "Calendar date in YYYY-MM-DD format.",
        "payloadMode": "Use fields for individual values or JSON for nested objects and explicit clears.",
        "page": "First page to request, starting at 1.",
        "limit": "Rows per page, e.g. 25. Forgejo may cap the page size.",
        "per_page": "Tree entries per page, e.g. 25.",
    }
    ids = {
        "access": "Deploy key or webhook ID, according to the selected action.",
        "accounts": "SSH key ID belonging to the selected user.",
        "admin": "Instance webhook ID.",
        "commits": "Git hook name, e.g. pre-receive.",
        "discussion": "Comment ID from this repository, distinct from the issue number.",
        "identity": "SSH key, GPG key or OAuth application ID for the selected action.",
        "members": "Organization label ID.",
        "notifications": "Notification thread ID.",
        "organizations": "Organization webhook ID.",
        "planning": "Use the label ID for labels or milestone ID for milestones.",
        "profile": "Account webhook ID.",
        "projects": "Numeric repository ID.",
        "protection": "Tag protection rule ID.",
        "releases": "Release ID, distinct from its tag or attachment ID.",
        "reviews": "Review ID for the chosen pull request.",
        "teams": "Numeric organization team ID.",
        "time": "Time entry ID on the selected issue.",
        "uploads": "Release ID for release assets or comment ID for comment assets.",
    }
    for field in schema["fields"]:
        key = field["name"]
        if key == "filterUid":
            field["label"] = "User ID"
        if key == "pathId":
            field["description"] = ids[group]
        elif key == "bodyLabels" and group == "projects":
            field["description"] = (
                "Copy the template repository's labels into the new repository."
            )
        elif key in hints and (
            not field.get("description")
            or key == "pathIndex"
            or field["description"] == "Use decimal digits. Map large IDs as strings."
        ):
            field["description"] = hints[key]
        elif field.get("placeholder") == "[]":
            field.setdefault("description", "Enter a JSON array, one entry per value.")
        elif field.get("placeholder") in ("2026-01-15", "2026-01-15T12:00:00Z"):
            field.setdefault(
                "description", "Use an ISO 8601 date or timestamp in the format shown."
            )


def route(spec, row):
    r = {
        key: row[key]
        for key in ["id", "kind", "resource", "method", "path", "collection", "codec"]
    }
    r["status"] = [int(s) for s in row["success"]]
    r["responses"] = {s: reply["type"] for s, reply in row["success"].items()}
    # Additional success receipts observed on 17.0.4. Keep accepting the
    # documented responses, without broadening any other route.
    actual = {
        "adminRemoveRuleFromQuotaGroup": (204, "unspecified"),
        "unlinkPackage": (204, "unspecified"),
        "issueRemoveIssueBlocking": (201, "object"),
        "issueRemoveIssueDependencies": (201, "object"),
        "repoApplyDiffPatch": (201, "object"),
        "repoTransfer": (201, "object"),
    }
    if row["id"] in actual:
        code, shape = actual[row["id"]]
        r["status"].append(code)
        r["responses"][str(code)] = shape
    r["query"] = {}
    r["pathArgs"] = {}
    r["pathFields"] = {}
    r["media"] = row["produces"]
    # Forgejo 15 and 17 serve the actor as JSON-LD despite Swagger's default.
    if row["id"] == "activitypubInstanceActor":
        r["media"] = ["application/json", "application/ld+json"]
    for p in row["parameters"]:
        if p["in"] == "query":
            r["query"][p["name"]] = {
                k: v for k, v in p.items() if k not in ("in", "description", "name")
            }
        elif p["in"] == "path":
            r["pathArgs"][p["name"]] = contract(spec, p)
        elif p["in"] == "body":
            r["body"] = contract(spec, p["schema"])
            r["bodyRequired"] = p.get("required", False)
    if "group" in row:
        r["confirm"] = row["confirm"]
        r["group"] = True
    return r


def form(actions, routes):
    first = actions[0]
    ids = [a["choice"] for a in actions]
    resources = {a["resource"]: a["resourceLabel"] for a in actions}
    fields = []
    if len(resources) > 1:
        fields.append(
            {
                "name": "resource",
                "label": "Resource",
                "type": "select",
                "searchable": True,
                "runtimeExpression": False,
                "required": True,
                "options": [{"value": v, "label": l} for v, l in resources.items()],
            }
        )
    selector = {
        "name": "operation",
        "label": "Operation",
        "required": True,
        "type": "select",
        "runtimeExpression": False,
        "searchable": True,
        "options": [],
    }
    if fields:
        selector["dependsOn"] = "resource"
    for a in actions:
        option = {"value": a["choice"], "label": a["label"]}
        if "dependsOn" in selector:
            option["parents"] = [a["resource"]]
        if "/pulls" in a["path"]:
            option["aliases"] = ["PR"]
        selector["options"].append(option)
    fields.append(selector)
    repos = [a["choice"] for a in actions if "{repo}" in a["path"]]
    if repos:
        fields.append(
            {
                "name": "address",
                "type": "select",
                "label": "Repository input",
                "runtimeExpression": False,
                "default": "separate",
                "options": [
                    {"value": "separate", "label": "Owner and repository"},
                    {"value": "combined", "label": "Owner/Repository"},
                ],
                "showIf": {"operation": repos},
            }
        )
        for key, label, mode, hint in [
            ("repo", "Owner/Repository", "combined", "Example: team/tools."),
            ("owner", "Owner", "separate", "User or organization, for example team."),
            (
                "repository",
                "Repository",
                "separate",
                "Project name only, for example tools.",
            ),
        ]:
            entry = control(
                key, label, {"type": "string"}, required=True, description=hint
            )
            entry["showIf"] = {"operation": repos, "address": [mode]}
            fields.append(entry)

    pending = defaultdict(list)

    def add(entry, op, mode=None):
        condition = entry.setdefault("showIf", {"operation": []})
        if mode:
            condition["payloadMode"] = [mode]
        pending[json.dumps(entry)].append(op)

    def flush():
        names = set()
        for data, ops in pending.items():
            item = json.loads(data)
            if item["name"] in names:
                raise ValueError(
                    f"Conflicting controls: {first['kind']} {item['name']} {ops}"
                )
            names.add(item["name"])
            item["showIf"]["operation"] = ops
            fields.append(item)
        pending.clear()

    for op in ids:
        r = routes[op]
        for key, shape in r["pathArgs"].items():
            if op in repos and key in ("owner", "repo", "org"):
                continue
            name = field("path", key)
            r["pathFields"][key] = name
            hint = {
                "index": "Use the issue or pull request number, e.g. 42 from #42.",
                "id": "Use the numeric record ID from the previous result.",
                "archive": "Include the archive suffix, for example main.zip.",
                "basehead": "Use a comparison such as main...feature/a.",
                "filepath": "Relative path such as src/guide.md.",
                "ref": "Branch, tag or commit, for example feature/a.",
                "token": "Numeric access token ID only. Never enter a credential.",
                "branch": "Branch name such as feature/a.",
            }.get(key, "")
            label = {
                "index": "Issue or pull request number",
                "filepath": "File path",
                "basehead": "Base and head",
                "id": "Record ID",
                "token": "Access token ID",
                "secretname": "Secret name",
                "variablename": "Variable name",
                "workflowfilename": "Workflow file name",
            }.get(key, words(key))
            entry = control(name, label, shape, required=True, description=hint)
            add(entry, op)
    flush()
    if first["id"] in UPLOADS:
        fields.extend(
            [
                {
                    "name": "uploadMode",
                    "label": "Attachment source",
                    "type": "select",
                    "runtimeExpression": False,
                    "default": "form",
                    "showIf": {"operation": ["repoCreateReleaseAttachment"]},
                    "options": [
                        {"value": "form", "label": "File from input"},
                        {"value": "raw", "label": "Raw file bytes"},
                        {"value": "url", "label": "External link"},
                    ],
                },
                {
                    "name": "externalUrl",
                    "label": "Public HTTPS download link",
                    "type": "string",
                    "required": True,
                    "expression": True,
                    "showIf": {
                        "operation": ["repoCreateReleaseAttachment"],
                        "uploadMode": ["url"],
                    },
                },
                {
                    "name": "mediaType",
                    "label": "File media type",
                    "type": "string",
                    "expression": True,
                    "placeholder": "text/plain",
                    "description": "For form uploads. Defaults to application/octet-stream.",
                },
                {
                    "name": "filename",
                    "label": "Attachment name",
                    "type": "string",
                    "expression": True,
                    "required": True,
                    "description": "File modes read binary.id from this input. File limit: 5,000,000 bytes. Reply limit: 64 KiB.",
                },
            ]
        )
    bodies = [op for op in ids if routes[op].get("body", {}).get("type") == "object"]
    if bodies:
        fields.append(
            {
                "name": "payloadMode",
                "label": "Request input",
                "type": "select",
                "runtimeExpression": False,
                "options": [
                    {"value": "fields", "label": "Fields"},
                    {"value": "json", "label": "JSON"},
                ],
                "default": "fields",
                "showIf": {"operation": bodies},
            }
        )
    for op in ids:
        r = routes[op]
        if "body" not in r:
            continue
        if op == "renderMarkdownRaw":
            add(control("markdown", "Text", {"type": "string"}, required=True), op)
            continue
        shape = r["body"]
        required = shape.get("required", [])
        props = shape["properties"]
        r["bodyFields"] = {}
        for key, part in sorted(props.items(), key=lambda x: x[0] not in required):
            name = field("body", key) + ("Required" if key in required else "")
            entry = control(name, words(key), part, required=key in required)
            if any(
                json.loads(data)["name"] == name
                and json.loads(data).get("options") != entry.get("options")
                for data in pending
            ):
                name += op
                entry["name"] = name
            r["bodyFields"][key] = name
            add(entry, op, "fields")
        sample = {k: example(props[k]) for k in required or list(props)[:1]}
        r["jsonField"] = "payload_" + op
        add(
            {
                "name": r["jsonField"],
                "label": "JSON for "
                + next(a["label"] for a in actions if a["choice"] == op),
                "type": "code",
                "jsonTemplate": True,
                "expression": True,
                "required": True,
                "description": "Allowed keys: " + ", ".join(props) + ".",
                "placeholder": json.dumps(sample),
            },
            op,
            "json",
        )
    flush()
    for op in ids:
        r = routes[op]
        r["queryFields"] = {}
        for key, shape in r["query"].items():
            if key in ("page", "limit", "per_page") or (
                key == "name" and op in UPLOADS
            ):
                continue
            name = field("filter", key)
            hint = ""
            if shape["type"] == "array":
                hint = "Separate values with commas. Use Additional options for repeated keys."
                shape = {"type": "string"}
            entry = control(
                name,
                words(key),
                shape,
                required=shape.get("required", False),
                description=hint,
            )
            if any(
                json.loads(data)["name"] == name
                and json.loads(data) != {**entry, "showIf": {"operation": []}}
                for data in pending
            ):
                name += op
                entry["name"] = name
            r["queryFields"][key] = name
            add(entry, op)
    flush()
    queries = [op for op in ids if routes[op]["query"] and op not in UPLOADS]
    if queries:
        fields.append(
            {
                "name": "query",
                "label": "Additional options",
                "type": "keyValue",
                "templateKeyValues": True,
                "expression": True,
                "description": "Use a filter name from the operation index. Keep repeated values in order.",
                "showIf": {"operation": queries},
            }
        )
    for key, label in (
        ("page", "Page"),
        ("limit", "Page size"),
        ("per_page", "Entries per page"),
    ):
        ops = [op for op in ids if key in routes[op]["query"]]
        if ops:
            fields.append(
                {
                    "name": key,
                    "type": "string",
                    "label": label,
                    "expression": True,
                    "showIf": {"operation": ops},
                }
            )
    paged = [
        op
        for op in ids
        if "page" in routes[op]["query"]
        and routes[op]["collection"]
        and routes[op]["method"] == "GET"
    ]
    if paged:
        fields.append(
            {
                "name": "allPages",
                "type": "boolean",
                "widget": "checkbox",
                "label": "Return all pages",
                "runtimeExpression": False,
                "default": False,
                "showIf": {"operation": paged},
                "description": "Direct results only. Up to 16 calls across all inputs. Use a Loop for larger lists.",
            }
        )
    for a in actions:
        if a["confirm"]:
            op = a["choice"]
            fields.append(
                {
                    "name": "confirm_" + op,
                    "type": "select",
                    "label": "Confirm action",
                    "confirmationFor": "operation",
                    "runtimeExpression": False,
                    "required": True,
                    "options": [{"value": op, "label": a["label"]}],
                    "showIf": {"operation": [op]},
                    "description": a["permission"].rstrip(".")
                    + ". Verify the account and target before running."
                    + (" Also requires write:admin." if "/flags" in a["path"] else "")
                    + (" Prefer " + a["replacement"] + "." if a["deprecated"] else ""),
                }
            )
    schema = {"fields": fields}
    if first["id"] in DOWNLOADS:
        schema["downloadEnvelope"] = True
    else:
        fields.append(
            {
                "name": "useRawData",
                "label": "Raw data (full response)",
                "type": "boolean",
                "widget": "checkbox",
                "default": False,
                "runtimeExpression": False,
                "description": "One page with status, headers and body. Lists otherwise return one item per entry and no items when empty.",
            }
        )
    if first["id"] in UPLOADS:
        schema["uploadFormats"] = ["form-data", "raw"]
    return schema
