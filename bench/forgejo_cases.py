"""Fixture lifecycles for the disposable Forgejo catalog check."""

import base64
import hashlib
import json
import secrets
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

from forgejo import API, PROJECT, api, request, require, safe_error

import bench


def quotas(s):
    rule = "/admin/quota/rules/budget"
    group = "/admin/quota/groups/builders"
    r = {"pathQuotarule": "budget"}
    g = {"pathQuotagroup": "builders"}
    s.write(
        "adminCreateQuotaRule",
        rule,
        lambda x: x["limit"] == 5000000,
        "rule limit",
        key="manage",
        payload={"name": "budget", "limit": 5000000, "subjects": ["size:repos:all"]},
    )
    s.write(
        "adminEditQuotaRule",
        rule,
        lambda x: x["limit"] == 6000000,
        "updated limit",
        key="manage",
        payload={"limit": 6000000, "subjects": ["size:repos:all"]},
        **r,
    )
    s.write(
        "adminCreateQuotaGroup",
        group,
        lambda x: x["name"] == "builders",
        "group",
        key="manage",
        payload={"name": "builders"},
    )
    s.write(
        "adminAddRuleToQuotaGroup",
        group,
        lambda x: x["rules"][0]["name"] == "budget",
        "assigned rule",
        key="manage",
        **g,
        **r,
    )
    s.write(
        "adminAddUserToQuotaGroup",
        group + "/users",
        lambda x: x[0]["login"] == "bea",
        "user assigned",
        key="manage",
        pathUsername="bea",
        **g,
    )
    s.read("adminGetQuotaRule", rule, "manage", **r)
    s.read("adminGetQuotaGroup", group, "manage", **g)
    s.read("adminListQuotaRules", "/admin/quota/rules", "manage")
    s.read("adminListQuotaGroups", "/admin/quota/groups", "manage")
    s.read("adminListUsersInQuotaGroup", group + "/users", "manage", **g)
    s.write(
        "adminRemoveUserFromQuotaGroup",
        group + "/users",
        lambda x: not x,
        "user removed",
        key="manage",
        pathUsername="bea",
        **g,
    )
    s.write(
        "adminSetUserQuotaGroups",
        group + "/users",
        lambda x: x[0]["login"] == "carol",
        "assigned groups",
        key="manage",
        pathUsername="carol",
        payload={"groups": ["builders"]},
    )
    s.write(
        "adminRemoveRuleFromQuotaGroup",
        group,
        lambda x: not x["rules"],
        "rule removed",
        key="manage",
        **g,
        **r,
    )
    s.write("adminDeleteQuotaRule", rule, None, "rule removed", key="manage", **r)
    s.write("adminDeleteQuotaGroup", group, None, "group removed", key="manage", **g)

    def count(rows):
        return next(x["exec_times"] for x in rows if x["name"] == "repo_health_check")

    before = count(api("/admin/cron", "manage"))
    s.write(
        "adminCronRun",
        "/admin/cron",
        lambda x: count(x) > before,
        "health check started",
        key="manage",
        pathTask="repo_health_check",
        wait=8,
    )
    issued = api(
        "/admin/users/carol/tokens",
        "manage",
        "POST",
        {"name": "discard", "scopes": ["read:user"]},
    )
    (bench.STATE / "fj-discard").write_text(issued["sha1"])
    s.write(
        "adminDeleteUserAccessToken",
        "/admin/users/carol/tokens",
        lambda x: all(t["id"] != issued["id"] for t in x),
        "token revoked",
        key="manage",
        pathUsername="carol",
        pathToken=str(issued["id"]),
    )


def discussions(s):
    issue = PROJECT + "/issues/1"
    params = {"pathIndex": "1"}
    for action in ("Delete", "Add"):
        s.write(
            "issue" + action + "Subscription",
            issue + "/subscriptions/check",
            lambda x, adding=action == "Add": x["subscribed"] == adding,
            action + " issue subscription",
            pathUser="ada",
            **params,
        )
    for action in ("Delete", "Put"):
        s.write(
            "userCurrent" + action + "Subscription",
            "/user/subscriptions",
            lambda x, adding=action == "Put": (
                any(i["full_name"] == "team/tools" for i in x) == adding
            ),
            action + " repository subscription",
        )
    for suffix, route, listing in (
        ("Blocking", "blocks", "issueListBlocks"),
        ("Dependencies", "dependencies", "issueListIssueDependencies"),
    ):
        for action in ("Create", "Remove"):
            s.write(
                "issue" + action + "Issue" + suffix,
                issue + "/" + route,
                lambda x, adding=action == "Create": (
                    any(i["number"] == 2 for i in x) == adding
                ),
                action + " " + suffix,
                payload={"owner": "team", "repo": "tools", "index": 2},
                **params,
            )
            if action == "Create":
                s.read(listing, issue + "/" + route, **params)
    if s.write(
        "issueAddTime",
        issue + "/times",
        lambda x: x[-1]["time"] == 75,
        "75 seconds",
        payload={"time": 75},
        **params,
    ):
        entry = str(api(issue + "/times")[-1]["id"])
        s.pick("time", "pathId", entry, pathIndex="1")
        s.read("issueTrackedTimes", issue + "/times", **params)
        s.read("repoTrackedTimes", PROJECT + "/times")
        s.read("userCurrentTrackedTimes", "/user/times")
        s.read("userTrackedTimes", PROJECT + "/times/ada", pathUser="ada")
        s.write(
            "issueDeleteTime",
            issue + "/times",
            lambda x: not any(str(i["id"]) == entry for i in x),
            "time entry deleted",
            pathId=entry,
            **params,
        )
    watches = "/user/stopwatches"
    s.write(
        "issueStartStopWatch",
        watches,
        lambda x: x[0]["issue_index"] == 1,
        "running stopwatch",
        **params,
    )
    s.read("userGetStopWatches", watches)
    s.write(
        "issueStopStopWatch", watches, lambda x: not x, "stopped stopwatch", **params
    )
    api(issue + "/stopwatch/start", "account", "POST")
    s.write(
        "issueDeleteStopWatch",
        watches,
        lambda x: not x,
        "discarded stopwatch",
        **params,
    )
    api(issue + "/times", "account", "POST", {"time": 120})
    s.write(
        "issueResetTime",
        issue + "/times",
        lambda x: not x,
        "no remaining entries",
        **params,
    )
    s.write("pinIssue", issue, lambda x: x["pin_order"] == 1, "pinned first", **params)
    api(PROJECT + "/issues/2/pin", "account", "POST")
    s.write(
        "moveIssuePin",
        issue,
        lambda x: x["pin_order"] == 2,
        "pinned second",
        pathPosition="2",
        **params,
    )
    s.write("unpinIssue", issue, lambda x: x["pin_order"] == 0, "unpinned", **params)
    wiki = PROJECT + "/wiki/page/Test"
    for action, text in (("Create", "First"), ("Edit", "Second")):
        content = base64.b64encode(text.encode()).decode()
        args = {"pathPageName": "Test"} if action == "Edit" else {}
        s.write(
            "repo" + action + "WikiPage",
            wiki,
            lambda x, c=content: x["content_base64"].strip() == c,
            action + " wiki content",
            payload={"title": "Test", "content_base64": content, "message": action},
            **args,
        )
    s.write("repoDeleteWikiPage", wiki, None, "page deleted", pathPageName="Test")
    for op in ("renderMarkdown", "renderMarkdownRaw", "renderMarkup"):

        def render(selector=op):
            options = (
                {"markdown": "# Bench"}
                if selector.endswith("Raw")
                else {"payload": {"Mode": "markdown", "Text": "# Bench"}}
            )
            (row,) = s.run(selector, **options)
            require("<h1" in row["value"] and "Bench" in row["value"], "heading absent")
            return "HTML heading returned"

        s.case(op, "# Bench", "HTML heading", render)


def organizations(s):
    s.write(
        "orgCreate",
        "/orgs/created",
        lambda x: x["username"] == "created",
        "new organization",
        payload={"username": "created"},
    )
    s.write(
        "orgEdit",
        "/orgs/created",
        lambda x: x["description"] == "test",
        "description",
        pathOrg="created",
        payload={"description": "test"},
    )
    s.write(
        "renameOrg",
        "/orgs/revised",
        lambda x: x["username"] == "revised",
        "new name",
        pathOrg="created",
        payload={"new_name": "revised"},
    )
    s.write(
        "orgDelete", "/orgs/revised", None, "organization deleted", pathOrg="revised"
    )
    member = "/orgs/team/public_members/ada"
    s.write(
        "orgPublicizeMember",
        member,
        lambda _: True,
        "public member",
        pathOrg="team",
        pathUsername="ada",
    )
    s.write(
        "orgConcealMember",
        member,
        None,
        "private member",
        pathOrg="team",
        pathUsername="ada",
    )
    root = "/orgs/team/teams"
    if not s.write(
        "orgCreateTeam",
        root,
        lambda x: any(t["name"] == "Editors" for t in x),
        "new team",
        pathOrg="team",
        payload={
            "name": "Editors",
            "permission": "write",
            "units": ["repo.code", "repo.issues"],
        },
    ):
        return
    tid = str(next(t["id"] for t in api(root) if t["name"] == "Editors"))
    team = "/teams/" + tid
    s.write(
        "orgEditTeam",
        team,
        lambda x: x["description"] == "test",
        "team description",
        pathId=tid,
        payload={
            "name": "Editors",
            "description": "test",
            "permission": "write",
            "units": ["repo.code", "repo.issues"],
        },
    )
    member = team + "/members/carol"
    s.write(
        "orgAddTeamMember",
        member,
        lambda x: x["login"] == "carol",
        "team member",
        pathId=tid,
        pathUsername="carol",
    )
    s.write(
        "orgRemoveTeamMember",
        member,
        None,
        "member removed",
        pathId=tid,
        pathUsername="carol",
    )
    api(member, "account", "PUT")
    s.write(
        "orgDeleteMember",
        "/orgs/team/members/carol",
        None,
        "organization member removed",
        pathOrg="team",
        pathUsername="carol",
    )
    repo = team + "/repos/team/tools"
    s.write(
        "orgAddTeamRepository",
        repo,
        lambda x: x["full_name"] == "team/tools",
        "repository assigned",
        pathId=tid,
    )
    s.write("orgRemoveTeamRepository", repo, None, "repository unassigned", pathId=tid)
    path = PROJECT + "/teams/Editors"
    s.write(
        "repoAddTeam",
        path,
        lambda x: x["name"] == "Editors",
        "assigned team",
        pathTeam="Editors",
    )
    s.read("repoCheckTeam", path, pathTeam="Editors")
    s.write("repoDeleteTeam", path, None, "team unassigned", pathTeam="Editors")
    s.write("orgDeleteTeam", team, None, "team deleted", pathId=tid)


def accounts(s):
    s.write(
        "updateUserSettings",
        "/user/settings",
        lambda x: x["location"] == "Bench",
        "location",
        payload={"location": "Bench"},
    )
    carol = api("/users/carol")["id"]
    for prefix, path, options in (
        ("user", "/user", {}),
        ("org", "/orgs/team", {"pathOrg": "team"}),
    ):
        for action in ("Block", "Unblock"):
            s.write(
                prefix + action + "User",
                path + "/list_blocked",
                lambda x, blocked=action == "Block": (
                    any(i["block_id"] == carol for i in x) == blocked
                ),
                action + " carol",
                pathUsername="carol",
                **options,
            )
            if action == "Block":
                s.read(prefix + "ListBlockedUsers", path + "/list_blocked", **options)

    def present(rows):
        return any(x["email"] == "second@example.org" for x in rows)

    body = {"emails": ["second@example.org"]}
    s.write("userAddEmail", "/user/emails", present, "secondary address", payload=body)
    s.write(
        "userDeleteEmail",
        "/user/emails",
        lambda x: not present(x),
        "secondary address removed",
        payload=body,
    )
    api("/user/emails", "account", "POST", body)
    s.write(
        "adminDeleteUserEmails",
        "/user/emails",
        lambda x: not present(x),
        "secondary address removed",
        key="manage",
        pathUsername="ada",
        payload=body,
    )
    for prefix, path, params in (
        ("user", "/user", {}),
        ("org", "/orgs/team", {"pathOrg": "team"}),
        ("repo", PROJECT, {}),
    ):
        original = api(path)["avatar_url"]
        image = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
        if s.write(
            prefix + "UpdateAvatar",
            path,
            lambda x, old=original: x["avatar_url"] != old,
            "custom avatar",
            payload={"image": image},
            **params,
        ):
            s.write(
                prefix + "DeleteAvatar",
                path,
                lambda x, old=original: x["avatar_url"] == old,
                "default avatar",
                **params,
            )


def packages(s):
    base = "/packages/ada/generic/manual/1.0.0"
    args = {"pathOwner": "ada", "pathType": "generic", "pathName": "manual"}
    s.write(
        "linkPackage",
        base,
        lambda x: x["repository"]["name"] == "sample",
        "linked package",
        pathRepoName="sample",
        **args,
    )
    s.write(
        "unlinkPackage",
        base,
        lambda x: not x.get("repository"),
        "unlinked package",
        **args,
    )
    s.write("deletePackage", base, None, "package removed", pathVersion="1.0.0", **args)


def repositories(s):
    sample = "/repos/ada/sample"
    s.write(
        "createCurrentUserRepo",
        sample,
        lambda x: x["full_name"] == "ada/sample",
        "user repository",
        payload={"name": "sample", "auto_init": True},
    )
    s.write(
        "repoEdit",
        sample,
        lambda x: x["template"],
        "template enabled",
        owner="ada",
        repository="sample",
        payload={"template": True},
    )
    s.write(
        "generateRepo",
        "/repos/ada/generated",
        lambda x: x["full_name"] == "ada/generated",
        "generated repository",
        pathTemplateOwner="ada",
        pathTemplateRepo="sample",
        payload={"owner": "ada", "name": "generated", "git_content": True},
    )
    s.write(
        "repoDelete",
        "/repos/ada/generated",
        None,
        "deleted repository",
        owner="ada",
        repository="generated",
    )
    for suffix, name in (("", "newrepo"), ("Deprecated", "oldrepo")):
        s.write(
            "createOrgRepo" + suffix,
            "/repos/team/" + name,
            lambda x, n=name: x["name"] == n,
            "organization repository",
            pathOrg="team",
            payload={"name": name, "auto_init": True},
        )
    flags = PROJECT + "/flags"
    s.write(
        "repoAddFlag",
        flags,
        lambda x: "checked" in x,
        "checked flag",
        pathFlag="checked",
    )
    s.read("repoCheckFlag", flags + "/checked", "flags", pathFlag="checked")
    s.read("repoListFlags", flags, "flags")
    s.write(
        "repoDeleteFlag",
        flags,
        lambda x: "checked" not in x,
        "flag removed",
        pathFlag="checked",
    )
    s.write(
        "repoReplaceAllFlags",
        flags,
        lambda x: x == ["review"],
        "review flag",
        payload={"flags": ["review"]},
    )
    s.write("repoDeleteAllFlags", flags, lambda x: not x, "no flags")
    file = PROJECT + "/contents/batch.txt"
    if s.write(
        "repoChangeFiles",
        file,
        lambda x: x["content"].strip() == "b25lCg==",
        "batch content",
        payload={
            "files": [
                {"operation": "create", "path": "batch.txt", "content": "b25lCg=="}
            ],
            "message": "batch",
        },
    ):
        patch = b"diff --git a/batch.txt b/batch.txt\n--- a/batch.txt\n+++ b/batch.txt\n@@ -1 +1 @@\n-one\n+two\n"
        s.write(
            "repoApplyDiffPatch",
            file,
            lambda x: x["content"].strip() == "dHdvCg==",
            "patched content",
            payload={
                "sha": api(PROJECT + "/branches/main")["commit"]["id"],
                "content": patch.decode(),
                "message": "patch",
            },
        )
    api(
        PROJECT + "/releases",
        "account",
        "POST",
        {"tag_name": "discard", "target_commitish": "main", "name": "Discard"},
    )
    s.write(
        "repoDeleteReleaseByTag",
        PROJECT + "/releases/tags/discard",
        None,
        "release removed",
        pathTag="discard",
    )
    tag = api(
        PROJECT + "/tags",
        "account",
        "POST",
        {"tag_name": "annotated", "message": "Annotated", "target": "main"},
    )
    sha = tag["id"]
    s.read("GetAnnotatedTag", PROJECT + "/git/tags/" + sha, pathSha=sha)


def identities(s):
    with tempfile.TemporaryDirectory() as home:
        for prefix, root, key, params in (
            ("userCurrent", "/user/keys", "account", {}),
            ("repo", PROJECT + "/keys", "account", {}),
            ("admin", "/users/carol/keys", "manage", {"pathUsername": "carol"}),
        ):
            target = Path(home) / prefix
            subprocess.run(
                [
                    "ssh-keygen",
                    "-q",
                    "-t",
                    "ed25519",
                    "-N",
                    "",
                    "-C",
                    "fixture",
                    "-f",
                    target,
                ],
                check=True,
            )
            public = target.with_suffix(".pub").read_text().strip()
            if prefix == "userCurrent":
                # Seed the user's public key outside the plugin. Only the
                # independent GET and DELETE below contribute coverage here.
                api(
                    "/admin/users/ada/keys",
                    "manage",
                    "POST",
                    {"title": "fixture", "key": public},
                )
            elif not s.write(
                "repoCreateKey" if prefix == "repo" else "adminCreatePublicKey",
                root,
                lambda x, k=public: any(i["key"].split()[1] == k.split()[1] for i in x),
                "public key",
                key=key,
                payload={"title": prefix, "key": public},
                **params,
            ):
                continue
            (created,) = [
                i for i in api(root) if i["key"].split()[1] == public.split()[1]
            ]
            ident = str(created["id"])
            if prefix == "userCurrent":
                s.read("userCurrentListKeys", root)
                s.pick("identity", "sshKey", ident)
            if prefix == "admin":
                s.pick("accounts", "pathId", ident, pathUsername="carol")
                s.read("userListKeys", "/users/carol/keys", pathUsername="carol")
            elif prefix == "repo":
                s.pick("access", "filterKeyId", created["key_id"])
                s.pick("access", "deployKey", ident)
                s.read("repoListKeys", root)
            if prefix != "admin":
                s.read(prefix + "GetKey", root + "/" + ident, pathId=ident)
            op = (
                "adminDeleteUserPublicKey"
                if prefix == "admin"
                else prefix + "DeleteKey"
            )
            s.write(
                op,
                root,
                lambda x, i=ident: all(str(k["id"]) != i for k in x),
                "key revoked",
                key=key,
                pathId=ident,
                **params,
            )
        cmd = [
            "gpg",
            "--homedir",
            home,
            "--batch",
            "--quiet",
            "--pinentry-mode",
            "loopback",
            "--passphrase",
            "",
        ]
        subprocess.run(
            [
                *cmd,
                "--quick-generate-key",
                "Ada <ada@example.org>",
                "rsa2048",
                "sign",
                "1d",
            ],
            check=True,
        )
        public = subprocess.check_output(
            [*cmd, "--armor", "--export", "ada@example.org"], text=True
        )
        root = "/user/gpg_keys"
        if s.write(
            "userCurrentPostGPGKey",
            root,
            lambda x: len(x) == 1,
            "one GPG key",
            payload={"armored_public_key": public},
        ):
            ident = str(api(root)[0]["id"])
            s.pick("identity", "gpgKey", ident)
            s.read("userCurrentListGPGKeys", root)
            s.read("userListGPGKeys", "/users/ada/gpg_keys", pathUsername="ada")
            s.read("userCurrentGetGPGKey", root + "/" + ident, pathId=ident)
            s.write(
                "userCurrentDeleteGPGKey",
                root,
                lambda x: not x,
                "GPG key removed",
                pathId=ident,
            )


def cleanup_cases(s):
    for scope, root, params in (
        ("User", "/user", {}),
        ("Repo", PROJECT, {}),
        ("Org", "/orgs/team", {"pathOrg": "team"}),
    ):
        path = root + "/actions/secrets"
        secret = secrets.token_urlsafe(24)
        (bench.STATE / ("fj-secret-" + scope)).write_text(secret)
        api(path + "/BENCH", "account", "PUT", {"data": secret})
        metadata = api(path)
        require(any(i["name"] == "BENCH" for i in metadata), "secret not seeded")
        require(secret not in json.dumps(metadata), "secret value in list")
        s.read(scope.lower() + "ListActionsSecrets", path, **params)
        s.write(
            "delete" + scope + "Secret",
            path,
            lambda x: all(i["name"] != "BENCH" for i in x),
            "secret removed",
            pathSecretname="BENCH",
            **params,
        )
    for scope, root, params in (
        ("user", "/user", {}),
        ("repo", PROJECT, {}),
        ("org", "/orgs/team", {"pathOrg": "team"}),
        ("admin", "/admin", {}),
    ):
        key = "manage" if scope == "admin" else "account"
        path = root + "/hooks"
        hook = api(
            path,
            key,
            "POST",
            {
                "type": "forgejo",
                "config": {
                    "url": "https://peer.bench.test/fixture",
                    "content_type": "json",
                },
                "active": scope == "repo",
                "events": ["push"],
            },
        )
        ident = str(hook["id"])
        if scope == "repo":

            def delivery(hook_id=ident):
                def received():
                    return bench.compose("logs", "--no-color", "peer").count(
                        "POST /fixture "
                    )

                before = received()
                (row,) = s.run("repoTestHook", pathId=hook_id, useRawData=True)
                require(row["status"] == 204, "hook test status")
                bench.wait(lambda: received() > before, seconds=15)
                return "Peer recorded test POST"

            s.case("repoTestHook", path + "/" + ident, "peer received POST", delivery)
        s.write(
            scope + "DeleteHook",
            path + "/" + ident,
            None,
            "hook deleted",
            key=key,
            pathId=ident,
            **params,
        )
    apps = "/user/applications/oauth2"
    app = api(
        apps,
        "account",
        "POST",
        {
            "name": "Bench",
            "confidential_client": True,
            "redirect_uris": ["https://peer.bench.test/callback"],
        },
    )
    ident = str(app["id"])
    require(app.get("client_secret"), "missing OAuth fixture secret")
    (bench.STATE / "fj-oauth").write_text(app["client_secret"])
    require(
        not api(apps + "/" + ident).get("client_secret"),
        "unexpected secret in application read",
    )
    require(
        all(not entry.get("client_secret") for entry in api(apps)),
        "unexpected OAuth secret in list",
    )
    s.pick("identity", "oauthApp", ident)
    s.read("userGetOAuth2Applications", apps)
    s.read("userGetOAuth2Application", apps + "/" + ident, pathId=ident)
    s.write(
        "userDeleteOAuth2Application",
        apps + "/" + ident,
        None,
        "application removed",
        pathId=ident,
    )


def administration(s):
    for name in ("adopt", "discard"):
        bench.compose(
            "exec",
            "-T",
            "-u",
            "git",
            "forgejo",
            "git",
            "init",
            "--bare",
            "-q",
            f"/var/lib/gitea/git/repositories/ada/{name}.git",
        )
    unadopted = "/admin/unadopted"
    require(len(api(unadopted, "manage")) == 2, "repositories not found on disk")
    s.read("adminUnadoptedList", unadopted, "manage")
    s.write(
        "adminAdoptRepository",
        "/repos/ada/adopt",
        lambda x: x["full_name"] == "ada/adopt",
        "adopted repository",
        key="manage",
        owner="ada",
        repository="adopt",
    )
    s.write(
        "adminDeleteUnadoptedRepository",
        unadopted,
        lambda x: not x,
        "no remaining repositories",
        key="manage",
        owner="ada",
        repository="discard",
    )
    path = PROJECT + "/hooks/git/pre-receive"
    api(path, "account", "PATCH", {"content": "# Fixture comment only\n"})
    s.write(
        "repoDeleteGitHook",
        path,
        lambda x: not x["is_active"],
        "inactive Git hook",
        pathId="pre-receive",
    )


def transfers(s):
    for action in ("accept", "reject"):
        name = "transfer-" + action
        path = "/repos/bea/" + name
        api("/user/repos", "reviewer", "POST", {"name": name, "auto_init": True})
        if action == "accept":
            s.write(
                "repoTransfer",
                path,
                lambda x: x["repo_transfer"]["recipient"]["login"] == "ada",
                "pending transfer",
                key="reviewer",
                verify_key="reviewer",
                owner="bea",
                repository=name,
                payload={"new_owner": "ada"},
            )
            s.write(
                "acceptRepoTransfer",
                "/repos/ada/" + name,
                lambda x: x["owner"]["login"] == "ada",
                "new owner",
                owner="bea",
                repository=name,
            )
        else:
            api(path + "/transfer", "reviewer", "POST", {"new_owner": "ada"})
            s.write(
                "rejectRepoTransfer",
                path,
                lambda x: not x.get("repo_transfer") and x["owner"]["login"] == "bea",
                "transfer withdrawn",
                owner="bea",
                repository=name,
            )


def forks(s):
    path = "/repos/ada/fork"
    if not s.write(
        "createFork",
        path,
        lambda x: x["parent"]["full_name"] == "team/site",
        "fork of team/site",
        repository="site",
        payload={"name": "fork"},
        wait=10,
    ):
        return
    fork = {"owner": "ada", "repository": "fork"}
    s.read("listForks", "/repos/team/site/forks", repository="site")
    for action in ("Default", "Branch"):
        api(
            "/repos/team/site/contents/" + action + ".txt",
            "account",
            "POST",
            {"content": "dHdv", "message": action},
        )
        suffix = "/sync_fork"
        args = fork.copy()
        if action == "Branch":
            args["pathBranch"] = "main"
            suffix += "/main"
        s.read("repoSyncFork" + action + "Info", path + suffix, **args)
        sha = api("/repos/team/site/branches/main")["commit"]["id"]
        s.write(
            "repoSyncFork" + action,
            path + "/branches/main",
            lambda x, target=sha: x["commit"]["id"] == target,
            "synced commit",
            wait=8,
            **args,
        )


def remotes(s):
    mirror = api(
        "/repos/migrate",
        "account",
        "POST",
        {
            "service": "git",
            "clone_addr": "https://peer.bench.test/bea/upstream.git",
            "repo_owner": "ada",
            "repo_name": "mirror",
            "mirror": True,
        },
    )
    require(mirror["mirror"], "mirror not seeded")
    commit = api(
        "/repos/bea/upstream/contents/pull.txt",
        "peer",
        "POST",
        {"message": "Pull", "content": "b25l"},
    )["commit"]["sha"]
    s.write(
        "repoMirrorSync",
        "/repos/ada/mirror/branches/main",
        lambda x: x["commit"]["id"] == commit,
        "peer commit pulled",
        owner="ada",
        repository="mirror",
        wait=35,
    )
    s.write(
        "repoConvert",
        "/repos/ada/mirror",
        lambda x: not x["mirror"],
        "converted repository",
        owner="ada",
        repository="mirror",
    )
    api("/user/repos", "peer", "POST", {"name": "dest"})
    path = PROJECT + "/push_mirrors"
    mirror = api(
        path,
        "account",
        "POST",
        {
            "remote_address": "https://peer.bench.test/bea/dest.git",
            "remote_username": "bea",
            "remote_password": (bench.STATE / "fj-peer").read_text().strip(),
            "interval": "8h0m0s",
            "sync_on_commit": False,
        },
    )
    sha = api(PROJECT + "/branches/main")["commit"]["id"]
    s.write(
        "repoPushMirrorSync",
        "/repos/bea/dest/branches/main",
        lambda x: x["commit"]["id"] == sha,
        "commit pushed to peer",
        verify_key="peer",
        wait=35,
    )
    s.write(
        "repoDeletePushMirror",
        path,
        lambda x: not x,
        "push mirror deleted",
        pathName=mirror["remote_name"],
    )

    def follow():
        inbox = "POST /api/v1/activitypub/user-id/1/inbox "

        def accepted(service, code):
            return sum(
                inbox in line and code in line
                for line in bench.compose("logs", "--no-color", service).splitlines()
            )

        before = accepted("peer", "202 Accepted"), accepted("forgejo", "204 No Content")
        (row,) = s.run(
            "userCurrentActivityPubFollow",
            useRawData=True,
            payload={"target": "https://peer.bench.test/api/v1/activitypub/user-id/1"},
        )
        require(row["status"] == 204, "follow response")
        bench.wait(
            lambda: (
                accepted("peer", "202 Accepted") > before[0]
                and accepted("forgejo", "204 No Content") > before[1]
            ),
            seconds=15,
        )
        return "HTTP 204, peer inbox 202 and callback 204"

    s.case(
        "userCurrentActivityPubFollow",
        "peer user 1",
        "inbox delivery and callback",
        follow,
    )


def reviews(s):
    pr = PROJECT + "/pulls/3"
    for action in ("Create", "Delete"):
        s.write(
            "repo" + action + "PullReviewRequests",
            pr,
            lambda x, add=action == "Create": (
                any(i["login"] == "bea" for i in x["requested_reviewers"] or []) == add
            ),
            action + " reviewer request",
            pathIndex="3",
            payload={"reviewers": ["bea"]},
        )
    path = pr + "/reviews"
    if not s.write(
        "repoCreatePullReview",
        path,
        lambda x: x[-1]["state"] == "PENDING",
        "draft review",
        key="reviewer",
        verify_key="reviewer",
        pathIndex="3",
        payload={"body": "Draft", "event": "PENDING"},
    ):
        return
    ident = str(api(path, "reviewer")[-1]["id"])
    review = path + "/" + ident
    args = {"pathIndex": "3", "pathId": ident}
    author = {"key": "reviewer", "verify_key": "reviewer", **args}
    s.read("repoGetPullReview", review, "reviewer", **args)
    comments = review + "/comments"
    if s.write(
        "repoCreatePullReviewComment",
        comments,
        lambda x: x[0]["body"] == "Note",
        "review note",
        payload={"body": "Note", "path": "src/guide.md", "new_position": 1},
        **author,
    ):
        comment = str(api(comments, "reviewer")[0]["id"])
        s.pick("reviews", "pathComment", comment, **args)
        s.read("repoGetPullReviewComments", comments, "reviewer", **args)
        s.read(
            "repoGetPullReviewComment",
            comments + "/" + comment,
            "reviewer",
            pathComment=comment,
            **args,
        )
        s.write(
            "repoDeletePullReviewComment",
            comments,
            lambda x: not x,
            "deleted review note",
            pathComment=comment,
            **author,
        )
    s.write(
        "repoSubmitPullReview",
        review,
        lambda x: x["state"] == "APPROVED",
        "approved review",
        payload={"event": "APPROVED", "body": "Checked"},
        **author,
    )
    s.write(
        "repoDismissPullReview",
        review,
        lambda x: x["dismissed"],
        "dismissal",
        payload={"message": "Recheck"},
        **args,
    )
    s.write(
        "repoUnDismissPullReview",
        review,
        lambda x: not x["dismissed"],
        "dismissal reversed",
        **args,
    )
    draft = api(path, "reviewer", "POST", {"event": "PENDING", "body": "Discard"})
    s.write(
        "repoDeletePullReview",
        path,
        lambda x: all(i["id"] != draft["id"] for i in x),
        "draft deleted",
        key="reviewer",
        verify_key="reviewer",
        pathIndex="3",
        pathId=str(draft["id"]),
    )


def notifications(s):
    for selector in ("notifyReadThread", "notifyReadRepoList", "notifyReadList"):
        api(
            PROJECT + "/issues/2/comments",
            "reviewer",
            "POST",
            {"body": "@ada " + selector},
        )

        def find():
            return next(
                (
                    t
                    for t in api("/notifications")
                    if t["subject"]["title"] == "Add a dark theme" and t["unread"]
                ),
                None,
            )

        thread = bench.wait(find, seconds=15)
        ident = str(thread["id"])
        path = "/notifications/threads/" + ident
        args = {}
        if selector == "notifyReadThread":
            args["pathId"] = ident
            s.pick("notifications", "pathId", ident)
            s.read("notifyGetList", "/notifications")
            s.read("notifyGetRepoList", PROJECT + "/notifications")
            s.read("notifyGetThread", path, **args)
        s.write(
            selector,
            path,
            lambda x: not x["unread"],
            "read notification",
            wait=5,
            **args,
        )


def merge(s):
    project = "/repos/team/site"
    api(
        project + "/contents/change.txt",
        "account",
        "POST",
        {"branch": "main", "new_branch": "update", "message": "New", "content": "b25l"},
    )
    path = project + "/pulls/2"
    opts = {"repository": "site", "pathIndex": "2"}
    s.write(
        "repoCreatePullRequest",
        path,
        lambda x: x["head"]["ref"] == "update",
        "new pull request",
        repository="site",
        payload={"title": "New", "base": "main", "head": "update"},
        wait=5,
    )
    s.write(
        "repoEditPullRequest",
        path,
        lambda x: x["title"] == "Updated",
        "title updated",
        payload={"title": "Updated"},
        **opts,
    )
    api(
        project + "/contents/main.txt",
        "account",
        "POST",
        {"message": "Main", "content": "b25l"},
    )
    head = api(path)["head"]["sha"]
    s.write(
        "repoUpdatePullRequest",
        path,
        lambda x: x["head"]["sha"] != head,
        "branch updated",
        wait=10,
        **opts,
    )
    api(
        project + "/branch_protections",
        "account",
        "POST",
        {
            "rule_name": "main",
            "required_approvals": 1,
            "apply_to_admins": True,
            "enable_push": True,
        },
    )
    bench.wait(lambda: api(path)["mergeable"], seconds=10)
    require(
        request(
            API + path + "/merge",
            "account",
            "POST",
            {"Do": "merge", "merge_when_checks_succeed": True},
        )[0]
        == 201,
        "merge was not scheduled",
    )

    def cancel():
        (row,) = s.run("repoCancelScheduledAutoMerge", useRawData=True, **opts)
        require(row["status"] == 204 and not api(path)["merged"], "unexpected merge")
        require(
            request(API + path + "/merge", "account", "DELETE")[0] == 404,
            "schedule still present",
        )
        return "Unmerged; Forgejo returned 404 for the removed schedule"

    s.case("repoCancelScheduledAutoMerge", path, "pending merge cancelled", cancel)
    api(project + "/branch_protections/main", "account", "DELETE")
    if s.write(
        "repoMergePullRequest",
        path,
        lambda x: x["merged"],
        "merged pull request",
        payload={"Do": "merge"},
        wait=10,
        **opts,
    ):
        sha = api(path)["merge_commit_sha"]
        s.read(
            "repoGetCommitPullRequest",
            project + "/commits/" + sha + "/pull",
            repository="site",
            pathSha=sha,
        )


def attachments(s, values):
    for prefix, root, args in (
        (
            "repo",
            PROJECT + "/releases/" + str(values["releases"]["id"]),
            {"pathId": str(values["releases"]["id"])},
        ),
        ("issue", PROJECT + "/issues/1", {"pathIndex": "1"}),
        (
            "issue",
            PROJECT + "/issues/comments/" + str(values["discussion"]["id"]),
            {"pathId": str(values["discussion"]["id"])},
        ),
    ):
        suffix = (
            "ReleaseAttachment"
            if prefix == "repo"
            else "IssueCommentAttachment"
            if "comments" in root
            else "IssueAttachment"
        )
        path = root + "/assets"

        def upload(action=prefix + "Create" + suffix, options=args, assets=path):
            flow = bench.call("FlowService/CreateFlow", name="Attachment check")["flow"]
            prev = flow["nodes"][0]["id"]
            for step, (kind, config) in [
                (
                    "download",
                    s.config("file", "work", filePath="src/guide.md", ref="feature/a"),
                ),
                (
                    "upload",
                    s.config(
                        action,
                        "work",
                        uploadMode="form",
                        filename="guide.txt",
                        **options,
                    ),
                ),
            ]:
                flow["nodes"].append(
                    {"id": step, "type": kind, "configJson": json.dumps(config)}
                )
                flow.setdefault("edges", []).append({"from": prev, "to": step})
                prev = step
            status, rows, error = bench.execute(flow, step="upload")
            require(status == "succeeded", safe_error(error))
            (stored,) = [i for i in api(assets) if i["name"] == "guide.txt"]
            url = urlsplit(stored["browser_download_url"])
            code, data = request(url.path, "work")
            require(
                code == 200
                and stored["id"] == rows[0]["id"]
                and hashlib.sha256(data).digest()
                == hashlib.sha256(b"# Getting started\n").digest(),
                "attachment mismatch",
            )
            return "ID and stored bytes matched"

        if not s.case(
            prefix + "Create" + suffix, path, "guide.txt from feature/a", upload
        ):
            continue
        ident = str(next(i["id"] for i in api(path) if i["name"] == "guide.txt"))
        options = {"releaseId": args["pathId"]} if prefix == "repo" else args
        s.read(prefix + "List" + suffix + "s", path, **options)
        if prefix == "issue":
            s.pick(
                "discussion" if "comments" in root else "issues",
                "pathAttachmentId",
                ident,
                **args,
            )
        args["pathAttachmentId"] = ident
        target = path + "/" + ident
        s.read(prefix + "Get" + suffix, target, **args)
        s.write(
            prefix + "Edit" + suffix,
            target,
            lambda x: x["name"] == "updated.txt",
            "new filename",
            payload={"name": "updated.txt"},
            **args,
        )
        s.write(prefix + "Delete" + suffix, target, None, "attachment removed", **args)
