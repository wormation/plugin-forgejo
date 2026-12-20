"""Reviewed exceptions to the pinned contract. Unresolved actions have no HTTP fallback."""

import re

PROTECTED = {
    "updateRepoSecret": ("secret", "Set repository secret", "protected-input"),
    "userCreateToken": ("token", "Create access token", "protected-capture"),
    "registerRepoRunner": ("runner", "Register repository runner", "protected-capture"),
}
UPLOADS = {
    "issueCreateIssueAttachment",
    "issueCreateIssueCommentAttachment",
    "repoCreateReleaseAttachment",
}
DOWNLOADS = {
    "repoGetRawFile",
    "repoGetRawFileOrLFS",
    "repoGetArchive",
    "DownloadActionArtifact",
    "repoGetActionRunLogs",
}
PREDICATES = {
    "orgIsMember",
    "orgIsPublicMember",
    "repoCheckCollaborator",
    "repoCheckFlag",
    "repoPullRequestIsMerged",
    "userCurrentCheckFollowing",
    "userCurrentCheckStarring",
    "userCheckFollowing",
}
LABELS = {
    "userDeleteAccessToken": "Revoke access token by ID",
    "repoGetBranch": "Get branch and effective protection",
    "issueEditIssue": "Edit issue",
    "getAdminRunners": "List all runners",
    "getAdminRunner": "Get runner",
    "deleteAdminRunner": "Delete runner",
    "repoListAllGitRefs": "List all Git refs",
    "repoListGitRefs": "Find Git refs",
    "repoGetPullReview": "Get pull request review",
    "repoGetPullReviewComment": "Get review comment",
    "issueEditIssueDeadline": "Set or clear issue deadline",
    "repoEditPullRequest": "Update pull request",
    "ListActionTasks": "List workflow tasks",
    "ActionRun": "Get workflow run",
    "GetTree": "List tree entries",
    "GetBlobs": "Get blobs",
    "GetBlob": "Get blob",
    "repoGetContents": "Get file or directory",
    "repoGetContentsList": "List root directory",
    "repoCreateReleaseAttachment": "Upload release attachment",
    "issueCreateIssueAttachment": "Upload issue attachment",
    "issueCreateIssueCommentAttachment": "Upload comment attachment",
    "issueGetComments": "List issue comments",
    "issueGetRepoComments": "List repository comments",
    "issueGetIssue": "Get issue",
    "repoCreatePullRequest": "Create pull request",
    "repoMergePullRequest": "Merge pull request",
    "repoCreateRelease": "Create release",
    "repoGetActionJobLogs": "Read job logs",
    "repoGetActionRunLogs": "Download workflow logs",
    "getVersion": "Get instance version",
    "userSearch": "Search users",
    "teamSearch": "Search teams",
    "topicSearch": "Search topics",
    "repoListTopics": "List topics",
    "repoListBranches": "List branches",
    "issueSearchIssues": "Search issues",
    "renderMarkdownRaw": "Render plain Markdown",
    "repoGetRawFileOrLFS": "Download file including LFS",
}
SCOPED = {
    "getVerificationToken": ("challenge", "Capture GPG challenge", "protected-capture"),
    "userVerifyGPGKey": ("proof", "Verify external GPG proof", "protected-input"),
    "getActionsRun": ("job", "Read current Actions run ID", "protected-read"),
    "userCreateOAuth2Application": (
        "oauthclient",
        "Configure confidential OAuth client",
        "protected-capture",
    ),
    "userUpdateOAuth2Application": (
        "oauthclient",
        "Configure confidential OAuth client",
        "protected-capture",
    ),
    "updateUserSecret": (
        "scopedsecrets",
        "Set user or organization secret",
        "protected-input",
    ),
    "updateOrgSecret": (
        "scopedsecrets",
        "Set user or organization secret",
        "protected-input",
    ),
    "adminCreateUserAccessToken": (
        "issuance",
        "Issue account token as administrator",
        "protected-capture",
    ),
    "adminListUserAccessTokens": (
        "admintokens",
        "List token IDs as administrator",
        "protected-read",
    ),
    "userGetTokens": ("tokens", "List account token IDs", "protected-read"),
    "repoMigrate": ("migration", "Import a private repository", "protected-input"),
    "repoAddPushMirror": ("pushmirror", "Add a push mirror", "protected-input"),
    "repoGetPushMirrorByRemoteName": (
        "mirrorinfo",
        "Inspect push mirrors",
        "protected-read",
    ),
    "repoListPushMirrors": ("mirrorinfo", "Inspect push mirrors", "protected-read"),
    "adminCreateUser": (
        "passwords",
        "Create account or reset password",
        "protected-input",
    ),
    "adminEditUser": (
        "passwords",
        "Create account or reset password",
        "protected-input",
    ),
    "repoEditGitHook": ("script", "Replace Git hook script", "protected-input"),
    "repoGetGitHook": ("gitinfo", "Inspect Git hooks", "protected-read"),
    "repoListGitHooks": ("gitinfo", "Inspect Git hooks", "protected-read"),
    "adminGetRegistrationToken": (
        "registration",
        "Capture runner registration token",
        "protected-capture",
    ),
}
for scope in ("admin", "user", "org", "repo"):
    for action in ("CreateHook", "EditHook"):
        SCOPED[scope + action] = (
            "webhooks",
            "Configure disabled webhook",
            "protected-input",
        )
    for action in ("ListHooks", "GetHook"):
        SCOPED[scope + action] = ("hookinfo", "Inspect webhooks", "protected-read")
    SCOPED[scope + "GetRunnerRegistrationToken"] = SCOPED["adminGetRegistrationToken"]
    if scope != "repo":
        SCOPED["register" + scope.capitalize() + "Runner"] = (
            "registrationdirect",
            "Register scoped runner",
            "protected-capture",
        )
OUTBOX_GET = {"activitypubInstanceActorOutbox", "activitypubRepositoryOutbox"}
for subject in (
    "InstanceActorOutbox",
    "Repository",
    "RepositoryOutbox",
    "Person",
    "PersonActivityNote",
    "PersonActivity",
    "PersonFeed",
):
    SCOPED["activitypub" + subject] = (
        "actorreads",
        "Read signed federation metadata",
        "protected-read",
    )
for subject in ("InstanceActorInbox", "RepositoryInbox", "PersonInbox"):
    SCOPED["activitypub" + subject] = (
        "inbox",
        "Send a signed federation activity",
        "protected-forgejo-sign",
    )
PROTECTED.update(SCOPED)

# Consumers are worker operations, separate from the Swagger inventory.
CONSUMERS = {
    "clientcheck": ("Verify an issued OAuth client", ["verifyOAuthClient"]),
    "verify": ("Verify an issued token", "verifyToken"),
    "declare": ("Declare repository runner", "declareRepoRunner"),
    "declarations": (
        "Declare scoped runner",
        ["declareAdminRunner", "declareOrgRunner", "declareUserRunner"],
    ),
    "enroll": (
        "Enroll with a registration token",
        ["enroll" + s + "Runner" for s in ("Admin", "Org", "User", "Repo")],
    ),
}


def group(row):
    op, path, tag = row["id"], row["path"], row["tag"]
    if op == "userDeleteAccessToken":
        return "revocation", "Revoke account token"
    if op in PROTECTED:
        return PROTECTED[op][:2]
    if op in UPLOADS:
        return "uploads", "Attachment uploads"
    if op in DOWNLOADS:
        return "downloads", "Downloads"
    if tag == "activitypub":
        return "federation", "Federation"
    if tag in ("settings", "miscellaneous"):
        return "instance", "Instance"
    if tag == "admin":
        if "/quota" in path:
            return "quotas", "Administration · Quotas"
        if "/users" in path:
            return "accounts", "Administration · Accounts"
        return "admin", "Administration"
    if tag == "notification":
        return "notifications", "Notifications"
    if tag == "package":
        return "packages", "Packages"
    if tag == "issue":
        if "comments" in path or "reactions" in path:
            return "discussion", "Comments and reactions"
        if "labels" in path or "milestones" in path:
            return "planning", "Labels and milestones"
        if "times" in path or "stopwatch" in path:
            return "time", "Time tracking"
        return "issues", "Issues"
    if "/actions/" in path:
        if "variables" in path or "secrets" in path:
            return "variables", "Actions · Variables and secrets"
        if "runners" in path:
            return "runners", "Actions · Runners"
        return "actions", "Actions · Jobs and runs"
    if tag == "organization":
        if "teams" in path:
            return "teams", "Teams"
        if (
            "/labels" in path
            or "/quota" in path
            or "/members" in path
            or "/public_members" in path
        ):
            return "members", "Organization members and settings"
        return "organizations", "Organizations"
    if tag == "user":
        if path.startswith("/users") or path == "/user/teams":
            return "people", "People"
        if any(part in path for part in ("/keys", "gpg", "/applications", "/emails")):
            return "identity", "Account keys and email"
        return "profile", "My account"
    if "/pulls" in path:
        if "review" in path:
            return "reviews", "Pull request reviews"
        return "pulls", "Pull requests"
    if "/releases" in path:
        return "releases", "Releases"
    if "/wiki" in path:
        return "wiki", "Wiki"
    if "branch_protections" in path or "tag_protections" in path:
        return "protection", "Branch and tag protection"
    if any(part in path for part in ("/branches", "/tags", "/sync_fork", "/forks")):
        return "branches", "Branches, tags and forks"
    if any(part in path for part in ("/contents", "/editorconfig", "/diffpatch")):
        return "files", "Files"
    if any(part in path for part in ("/git/", "/commits", "/compare", "/statuses")):
        return "commits", "Commits and Git objects"
    if any(
        part in path
        for part in (
            "/collaborators",
            "/teams",
            "/keys",
            "/transfer",
            "/hooks",
            "/mirrors",
        )
    ):
        return "access", "Repository access"
    if any(
        part in path
        for part in (
            "/topics",
            "/flags",
            "/issues",
            "/times",
            "/subscriptions",
            "/subscribers",
            "/stargazers",
            "/assignees",
            "/reviewers",
        )
    ):
        return "activity", "Repository activity"
    return "projects", "Repository management"


def resource(row):
    path = row["path"]
    if "/actions/" in path and row["tag"] != "admin":
        return {
            "miscellaneous": "Actions",
            "repository": "Repository",
            "user": "Account",
            "organization": "Organization",
        }[row["tag"]]
    if row["tag"] == "admin":
        return "Administration"
    for word, label in (
        ("/reviews", "Reviews"),
        ("/comments", "Comments"),
        ("/reactions", "Reactions"),
        ("/milestones", "Milestones"),
        ("/labels", "Labels"),
        ("/tags", "Tags"),
        ("/branches", "Branches"),
        ("/assets", "Attachments"),
        ("/teams", "Teams"),
        ("/keys", "Keys"),
        ("/quota", "Quotas"),
        ("/topics", "Topics"),
        ("/flags", "Flags"),
    ):
        if word in path:
            return label
    return {
        "repository": "Repository",
        "organization": "Organization",
        "user": "People",
        "miscellaneous": "Instance",
        "activitypub": "Federation",
    }.get(row["tag"], row["tag"].capitalize())


def classify(row):
    op = row["id"]
    row["permission"] = (
        "Instance administrator"
        if row["tag"] == "admin"
        else ("Read" if row["method"] == "GET" else "Write")
        + " access to "
        + row["tag"]
    )
    row["documentation"] = "OPERATIONS.md#" + op.lower()
    if op in SCOPED:
        row["permission"] += (
            " · dedicated "
            + ("HTTP Basic" if op == "userGetTokens" else "Forgejo API")
            + " connection · protected-forgejo-v2 + "
            + SCOPED[op][2]
        )
        if op == "getActionsRun":
            row["permission"] = (
                "Automatic Actions job token · dedicated Forgejo job connection (15 minutes) · protected-forgejo-v2 + protected-read"
            )
        if op == "userVerifyGPGKey":
            row["permission"] += " + protected-consume · matching sealed challenge"
        if op.startswith("activitypub"):
            row["permission"] = (
                "Dedicated Forgejo actor · protected-forgejo-v2 + protected-forgejo-sign"
            )
            if not op.endswith("Inbox"):
                row["permission"] += " + protected-read"
            if op in OUTBOX_GET:
                row["methodOverride"] = "GET"
    if row["deprecated"]:
        row["replacement"] = {
            "adminSearchRunJobs": "adminGetActionRunJobs",
            "createOrgRepoDeprecated": "createOrgRepo",
            "issueDeleteCommentDeprecated": "issueDeleteComment",
            "issueEditCommentDeprecated": "issueEditComment",
            "userTrackedTimes": "repoTrackedTimes",
        }.get(op, "register" + op.split("Get")[0].capitalize() + "Runner")
    if op == "userDeleteAccessToken":
        row["permission"] = (
            "Use an origin-bound HTTP Basic account for the named user. Enter the numeric token ID only. Verify instance two-factor requirements before revoking."
        )
    if "kind" not in row:
        key, title = group(row)
        name = resource(row)
        label = LABELS.get(op, row["summary"].strip().rstrip("."))
        if op in PROTECTED:
            label = op if op in SCOPED else title
        if row["deprecated"]:
            label += " (deprecated)"
        row.update(
            kind="forgejo." + key,
            group=title,
            resource=re.sub("[^a-z]", "", name.lower()),
            resourceLabel=name,
            choice=op,
            label=label,
        )
    row["confirm"] = (
        row["tag"] == "admin" or row["deprecated"] or row["method"] != "GET"
    )
    if op in PROTECTED:
        row["codec"] = "protected"
    elif op in DOWNLOADS:
        row["codec"] = "download"
    elif op in UPLOADS:
        row["codec"] = "upload"
    elif op in PREDICATES:
        row["codec"] = "predicate"
    elif op == "repoGetActionJobLogs":
        row["codec"] = "logs"
    elif row["produces"] in (["text/plain"], ["text/html"]):
        row["codec"] = "text"
    elif row["tag"] == "activitypub":
        row["codec"] = "jsonld"
    else:
        row["codec"] = "json"
