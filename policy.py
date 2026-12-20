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
BLOCKED = {
    "repoMigrate": "Migration credentials and source URL require a protected input profile.",
    "repoAddPushMirror": "Mirror credentials require a protected input profile.",
    "repoGetPushMirrorByRemoteName": "Review possible credentials in remote addresses and errors.",
    "repoListPushMirrors": "Review possible credentials in remote addresses and errors.",
    "adminCreateUser": "Account passwords require a protected input profile.",
    "adminEditUser": "Account passwords require a protected input profile.",
    "userCreateOAuth2Application": "OAuth client secret requires a sealed destination and consumer.",
    "userUpdateOAuth2Application": "The update returns a client secret and requires protected capture.",
    "adminCreateUserAccessToken": "Administrator issuance needs an approved target and capture profile.",
    "getVerificationToken": "Verification challenge needs an approved consumer.",
    "updateOrgSecret": "Organization secret needs a scoped input binding.",
    "updateUserSecret": "User secret needs a scoped input binding.",
    "repoEditGitHook": "Hook scripts can contain credentials.",
    "repoGetGitHook": "Hook scripts can contain credentials.",
    "repoListGitHooks": "Hook scripts can contain credentials.",
    "getActionsRun": "Requires a job token scoped to a workflow run.",
    "userGetTokens": "The account list returns partial tokens; require a worker projection.",
    "adminListUserAccessTokens": "The administrator list returns partial tokens; require a worker projection.",
}
for scope in ("admin", "org", "repo", "user"):
    for action in ("CreateHook", "EditHook", "GetHook", "ListHooks"):
        BLOCKED[scope + action] = (
            "Webhook configuration and authorization require protected handling."
        )
    BLOCKED[scope + "GetRunnerRegistrationToken"] = (
        "Registration token needs a sealed destination and consumer."
    )
    if scope != "repo":
        BLOCKED["register" + scope.capitalize() + "Runner"] = (
            "Runner credentials need a matching scoped destination."
        )
BLOCKED["adminGetRegistrationToken"] = (
    "Legacy registration token needs protected capture."
)
for subject in (
    "InstanceActorInbox",
    "InstanceActorOutbox",
    "RepositoryInbox",
    "RepositoryOutbox",
    "PersonActivityNote",
    "PersonActivity",
    "PersonInbox",
    "PersonFeed",
):
    BLOCKED["activitypub" + subject] = (
        "Verify federation signing, payload and response with a second instance."
    )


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
    if op in BLOCKED:
        row["blocked"] = BLOCKED[op]
        return
    if "kind" not in row:
        key, title = group(row)
        name = resource(row)
        label = LABELS.get(op, row["summary"].strip().rstrip("."))
        if op in PROTECTED:
            label = title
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
