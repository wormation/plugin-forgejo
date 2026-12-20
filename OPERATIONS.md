# Forgejo operation index

512 of 512 operations have request mappings. See PROVENANCE.md for verification limits.

Lists emit one item per entry. Check the count before connecting writes. Use `{{ $json.id }}` for an ID, `{{ $json.number }}` for an issue number, and `{{ $json.binary.id }}` for a download. Raw mode returns one page.

Choose a saved connection with the listed permissions. Instance and repository policies can require additional permissions. Each protected action requires its own approved binding.

## ActionRun

`GET /repos/{owner}/{repo}/actions/runs/{run_id}` · Read access to repository

`forgejo.actions` → Get workflow run. Output: one result.

## CancelActionRun

`POST /repos/{owner}/{repo}/actions/runs/{run_id}/cancel` · Write access to repository

`forgejo.actions` → Cancel a pending or running workflow run. Output: one result.

## DeleteActionArtifact

`DELETE /repos/{owner}/{repo}/actions/artifacts/{artifact_id}` · Write access to repository

`forgejo.actions` → Mark an artifact for deletion. Output: one result.

## DeleteActionRun

`DELETE /repos/{owner}/{repo}/actions/runs/{run_id}` · Write access to repository

`forgejo.actions` → Delete a completed workflow run. Output: one result.

## DispatchWorkflow

`POST /repos/{owner}/{repo}/actions/workflows/{workflowfilename}/dispatches` · Write access to repository

`forgejo.actions` → Dispatches a workflow. Output: one result.

## DownloadActionArtifact

`GET /repos/{owner}/{repo}/actions/artifacts/{artifact_id}/zip` · Read access to repository

`forgejo.downloads` → Download an artifact. Output: one binary reference.

## GetActionArtifact

`GET /repos/{owner}/{repo}/actions/artifacts/{artifact_id}` · Read access to repository

`forgejo.actions` → Get an artifact by ID. Output: one result.

## GetAnnotatedTag

`GET /repos/{owner}/{repo}/git/tags/{sha}` · Read access to repository

`forgejo.branches` → Tags → Gets the tag object of an annotated tag (not lightweight tags). Output: one result.

## GetBlob

`GET /repos/{owner}/{repo}/git/blobs/{sha}` · Read access to repository

`forgejo.commits` → Get blob. Output: one result.

## GetBlobs

`GET /repos/{owner}/{repo}/git/blobs` · Read access to repository

`forgejo.commits` → Get blobs. Output: one item per entry.

Filters: `shas` (string).

## GetTree

`GET /repos/{owner}/{repo}/git/trees/{sha}` · Read access to repository

`forgejo.commits` → List tree entries. Output: one item per entry.

Filters: `recursive` (boolean), `page` (integer), `per_page` (integer).

## ListActionArtifacts

`GET /repos/{owner}/{repo}/actions/artifacts` · Read access to repository

`forgejo.actions` → List a repository's artifacts. Output: one item per entry.

Filters: `name` (string), `page` (integer), `limit` (integer).

## ListActionRunArtifacts

`GET /repos/{owner}/{repo}/actions/runs/{run_id}/artifacts` · Read access to repository

`forgejo.actions` → List artifacts of a workflow run. Output: one item per entry.

Filters: `name` (string), `page` (integer), `limit` (integer).

## ListActionRunJobs

`GET /repos/{owner}/{repo}/actions/runs/{run_id}/jobs` · Read access to repository

`forgejo.actions` → List jobs of a workflow run. Output: one item per entry.

## ListActionRuns

`GET /repos/{owner}/{repo}/actions/runs` · Read access to repository

`forgejo.repository` → Actions → List workflow runs. Output: one item per entry.

Filters: `page` (integer), `limit` (integer), `event` (array), `status` (array), `run_number` (integer), `head_sha` (string), `ref` (string), `workflow_id` (string).

## ListActionTasks

`GET /repos/{owner}/{repo}/actions/tasks` · Read access to repository

`forgejo.actions` → List workflow tasks. Output: one item per entry.

Filters: `page` (integer), `limit` (integer), `status` (array).

## RerunActionRun

`POST /repos/{owner}/{repo}/actions/runs/{run_id}/rerun` · Write access to repository

`forgejo.actions` → Rerun a finished (succeeded, failed, cancelled or skipped) workflow run. Output: one result.

## acceptRepoTransfer

`POST /repos/{owner}/{repo}/transfer/accept` · Write access to repository

`forgejo.access` → Repository → Accept a repo transfer. Output: one result.

## activitypubInstanceActor

`GET /activitypub/actor` · Read access to activitypub

`forgejo.federation` → Returns the instance's Actor. Output: one result.

## activitypubInstanceActorInbox

`POST /activitypub/actor/inbox` · Dedicated Forgejo actor · protected-forgejo-v2 + protected-forgejo-sign

`forgejo.inbox` → activitypubInstanceActorInbox. Output: one public receipt.

## activitypubInstanceActorOutbox

`POST /activitypub/actor/outbox` · Dedicated Forgejo actor · protected-forgejo-v2 + protected-forgejo-sign + protected-read

Forgejo 17.0.4 returns 405 for the documented POST. This action uses signed GET.

`forgejo.actorreads` → activitypubInstanceActorOutbox. Output: approved metadata only, one item per record.

## activitypubPerson

`GET /activitypub/user-id/{user-id}` · Dedicated Forgejo actor · protected-forgejo-v2 + protected-forgejo-sign + protected-read

`forgejo.actorreads` → activitypubPerson. Output: approved metadata only, one item per record.

## activitypubPersonActivity

`GET /activitypub/user-id/{user-id}/activities/{activity-id}/activity` · Dedicated Forgejo actor · protected-forgejo-v2 + protected-forgejo-sign + protected-read

`forgejo.actorreads` → activitypubPersonActivity. Output: approved metadata only, one item per record.

## activitypubPersonActivityNote

`GET /activitypub/user-id/{user-id}/activities/{activity-id}` · Dedicated Forgejo actor · protected-forgejo-v2 + protected-forgejo-sign + protected-read

`forgejo.actorreads` → activitypubPersonActivityNote. Output: approved metadata only, one item per record.

## activitypubPersonFeed

`GET /activitypub/user-id/{user-id}/outbox` · Dedicated Forgejo actor · protected-forgejo-v2 + protected-forgejo-sign + protected-read

`forgejo.actorreads` → activitypubPersonFeed. Output: approved metadata only, one item per record.

## activitypubPersonInbox

`POST /activitypub/user-id/{user-id}/inbox` · Dedicated Forgejo actor · protected-forgejo-v2 + protected-forgejo-sign

`forgejo.inbox` → activitypubPersonInbox. Output: one public receipt.

## activitypubRepository

`GET /activitypub/repository-id/{repository-id}` · Dedicated Forgejo actor · protected-forgejo-v2 + protected-forgejo-sign + protected-read

`forgejo.actorreads` → activitypubRepository. Output: approved metadata only, one item per record.

## activitypubRepositoryInbox

`POST /activitypub/repository-id/{repository-id}/inbox` · Dedicated Forgejo actor · protected-forgejo-v2 + protected-forgejo-sign

`forgejo.inbox` → activitypubRepositoryInbox. Output: one public receipt.

## activitypubRepositoryOutbox

`POST /activitypub/repository-id/{repository-id}/outbox` · Dedicated Forgejo actor · protected-forgejo-v2 + protected-forgejo-sign + protected-read

Forgejo 17.0.4 returns 405 for the documented POST. This action uses signed GET.

`forgejo.actorreads` → activitypubRepositoryOutbox. Output: approved metadata only, one item per record.

## adminAddRuleToQuotaGroup

`PUT /admin/quota/groups/{quotagroup}/rules/{quotarule}` · Instance administrator

`forgejo.quotas` → Adds a rule to a quota group. Output: one result.

## adminAddUserToQuotaGroup

`PUT /admin/quota/groups/{quotagroup}/users/{username}` · Instance administrator

`forgejo.quotas` → Add a user to a quota group. Output: one result.

## adminAdoptRepository

`POST /admin/unadopted/{owner}/{repo}` · Instance administrator

`forgejo.admin` → Adopt unadopted files as a repository. Output: one result.

## adminCreateHook

`POST /admin/hooks` · Instance administrator · dedicated Forgejo API connection · protected-forgejo-v2 + protected-input

`forgejo.webhooks` → adminCreateHook. Output: one public receipt.

## adminCreateOrg

`POST /admin/users/{username}/orgs` · Instance administrator

`forgejo.accounts` → Create an organization. Output: one result.

## adminCreatePublicKey

`POST /admin/users/{username}/keys` · Instance administrator

`forgejo.accounts` → Add an SSH public key to user's account. Output: one result.

## adminCreateQuotaGroup

`POST /admin/quota/groups` · Instance administrator

`forgejo.quotas` → Create a new quota group. Output: one result.

## adminCreateQuotaRule

`POST /admin/quota/rules` · Instance administrator

`forgejo.quotas` → Create a new quota rule. Output: one result.

## adminCreateRepo

`POST /admin/users/{username}/repos` · Instance administrator

`forgejo.accounts` → Create a repository on behalf of a user. Output: one result.

## adminCreateUser

`POST /admin/users` · Instance administrator · dedicated Forgejo API connection · protected-forgejo-v2 + protected-input

`forgejo.passwords` → adminCreateUser. Output: one public receipt.

## adminCreateUserAccessToken

`POST /admin/users/{username}/tokens` · Instance administrator · dedicated Forgejo API connection · protected-forgejo-v2 + protected-capture

`forgejo.issuance` → adminCreateUserAccessToken. Output: one public receipt.

## adminCronList

`GET /admin/cron` · Instance administrator

`forgejo.admin` → List cron tasks. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## adminCronRun

`POST /admin/cron/{task}` · Instance administrator

`forgejo.admin` → Run cron task. Output: one result.

## adminDeleteHook

`DELETE /admin/hooks/{id}` · Instance administrator

`forgejo.admin` → Delete a hook. Output: one result.

## adminDeleteQuotaGroup

`DELETE /admin/quota/groups/{quotagroup}` · Instance administrator

`forgejo.quotas` → Delete a quota group. Output: one result.

## adminDeleteQuotaRule

`DELETE /admin/quota/rules/{quotarule}` · Instance administrator

`forgejo.quotas` → Deletes a quota rule. Output: one result.

## adminDeleteUnadoptedRepository

`DELETE /admin/unadopted/{owner}/{repo}` · Instance administrator

`forgejo.admin` → Delete unadopted files. Output: one result.

## adminDeleteUser

`DELETE /admin/users/{username}` · Instance administrator

`forgejo.accounts` → Delete user account. Output: one result.

Filters: `purge` (boolean).

## adminDeleteUserAccessToken

`DELETE /admin/users/{username}/tokens/{token}` · Instance administrator

`forgejo.accounts` → Delete an access token for the specified user. Output: one result.

## adminDeleteUserEmails

`DELETE /admin/users/{username}/emails` · Instance administrator

`forgejo.accounts` → Delete email addresses from a user's account. Output: one result.

## adminDeleteUserPublicKey

`DELETE /admin/users/{username}/keys/{id}` · Instance administrator

`forgejo.accounts` → Remove a public key from user's account. Output: one result.

## adminEditHook

`PATCH /admin/hooks/{id}` · Instance administrator · dedicated Forgejo API connection · protected-forgejo-v2 + protected-input

`forgejo.webhooks` → adminEditHook. Output: one public receipt.

## adminEditQuotaRule

`PATCH /admin/quota/rules/{quotarule}` · Instance administrator

`forgejo.quotas` → Change an existing quota rule. Output: one result.

## adminEditUser

`PATCH /admin/users/{username}` · Instance administrator · dedicated Forgejo API connection · protected-forgejo-v2 + protected-input

`forgejo.passwords` → adminEditUser. Output: one public receipt.

## adminGetActionRunJobs

`GET /admin/actions/runners/jobs` · Instance administrator

`forgejo.admin` → Get action run jobs. Output: one item per entry.

Filters: `labels` (string).

## adminGetAllEmails

`GET /admin/emails` · Instance administrator

`forgejo.admin` → List all users' email addresses. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## adminGetAllOrgs

`GET /admin/orgs` · Instance administrator

`forgejo.admin` → List all organizations. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## adminGetHook

`GET /admin/hooks/{id}` · Instance administrator · dedicated Forgejo API connection · protected-forgejo-v2 + protected-read

`forgejo.hookinfo` → adminGetHook. Output: approved metadata only, one item per record.

## adminGetQuotaGroup

`GET /admin/quota/groups/{quotagroup}` · Instance administrator

`forgejo.quotas` → Get information about the quota group. Output: one result.

## adminGetQuotaRule

`GET /admin/quota/rules/{quotarule}` · Instance administrator

`forgejo.quotas` → Get information about a quota rule. Output: one result.

## adminGetRegistrationToken

`GET /admin/runners/registration-token` · Instance administrator · dedicated Forgejo API connection · protected-forgejo-v2 + protected-capture

Deprecated. See [registerAdminRunner](#registeradminrunner).

`forgejo.registration` → adminGetRegistrationToken (deprecated). Output: one public receipt.

## adminGetRunnerRegistrationToken

`GET /admin/actions/runners/registration-token` · Instance administrator · dedicated Forgejo API connection · protected-forgejo-v2 + protected-capture

Deprecated. See [registerAdminRunner](#registeradminrunner).

`forgejo.registration` → adminGetRunnerRegistrationToken (deprecated). Output: one public receipt.

## adminGetUserQuota

`GET /admin/users/{username}/quota` · Instance administrator

`forgejo.quotas` → Get the user's quota info. Output: one result.

## adminListHooks

`GET /admin/hooks` · Instance administrator · dedicated Forgejo API connection · protected-forgejo-v2 + protected-read

`forgejo.hookinfo` → adminListHooks. Output: approved metadata only, one item per record.

Filters: `page` (integer), `limit` (integer).

## adminListQuotaGroups

`GET /admin/quota/groups` · Instance administrator

`forgejo.quotas` → List the available quota groups. Output: one item per entry.

## adminListQuotaRules

`GET /admin/quota/rules` · Instance administrator

`forgejo.quotas` → List the available quota rules. Output: one item per entry.

## adminListUserAccessTokens

`GET /admin/users/{username}/tokens` · Instance administrator · dedicated Forgejo API connection · protected-forgejo-v2 + protected-read

`forgejo.admintokens` → adminListUserAccessTokens. Output: approved metadata only, one item per record.

Filters: `page` (integer), `limit` (integer).

## adminListUserEmails

`GET /admin/users/{username}/emails` · Instance administrator

`forgejo.accounts` → List all email addresses for a user. Output: one item per entry.

## adminListUsersInQuotaGroup

`GET /admin/quota/groups/{quotagroup}/users` · Instance administrator

`forgejo.quotas` → List users in a quota group. Output: one item per entry.

## adminRemoveRuleFromQuotaGroup

`DELETE /admin/quota/groups/{quotagroup}/rules/{quotarule}` · Instance administrator

`forgejo.quotas` → Removes a rule from a quota group. Output: one result.

## adminRemoveUserFromQuotaGroup

`DELETE /admin/quota/groups/{quotagroup}/users/{username}` · Instance administrator

`forgejo.quotas` → Remove a user from a quota group. Output: one result.

## adminRenameUser

`POST /admin/users/{username}/rename` · Instance administrator

`forgejo.accounts` → Rename a user. Output: one result.

## adminSearchEmails

`GET /admin/emails/search` · Instance administrator

`forgejo.admin` → Search users' email addresses. Output: one item per entry.

Filters: `q` (string), `page` (integer), `limit` (integer).

## adminSearchRunJobs

`GET /admin/runners/jobs` · Instance administrator

Deprecated. See [adminGetActionRunJobs](#admingetactionrunjobs).

`forgejo.admin` → Search action jobs according to filter conditions (deprecated). Output: one item per entry.

Filters: `labels` (string).

## adminSearchUsers

`GET /admin/users` · Instance administrator

`forgejo.accounts` → Search users according filter conditions. Output: one item per entry.

Filters: `source_id` (integer), `login_name` (string), `is_2fa_enabled` (boolean), `sort` (string), `page` (integer), `limit` (integer).

## adminSetUserQuotaGroups

`POST /admin/users/{username}/quota/groups` · Instance administrator

`forgejo.quotas` → Set the user's quota groups to a given list. Output: one result.

## adminUnadoptedList

`GET /admin/unadopted` · Instance administrator

`forgejo.admin` → List unadopted repositories. Output: one item per entry.

Filters: `page` (integer), `limit` (integer), `pattern` (string).

## createCurrentUserRepo

`POST /user/repos` · Write access to repository

`forgejo.projects` → Create a repository. Output: one result.

## createFork

`POST /repos/{owner}/{repo}/forks` · Write access to repository

`forgejo.branches` → Repository → Fork a repository. Output: one result.

## createOrgRepo

`POST /orgs/{org}/repos` · Write access to organization

`forgejo.organizations` → Create a repository in an organization. Output: one result.

## createOrgRepoDeprecated

`POST /org/{org}/repos` · Write access to organization

Deprecated. See [createOrgRepo](#createorgrepo).

`forgejo.organizations` → Create a repository in an organization (deprecated). Output: one result.

## createOrgVariable

`POST /orgs/{org}/actions/variables/{variablename}` · Write access to organization

`forgejo.variables` → Organization → Create a new variable in organization. Output: one result.

## createRepoVariable

`POST /repos/{owner}/{repo}/actions/variables/{variablename}` · Write access to repository

`forgejo.variables` → Repository → Create a repo-level variable. Output: one result.

## createUserVariable

`POST /user/actions/variables/{variablename}` · Write access to user

`forgejo.variables` → Account → Create a user-level variable. Output: one result.

## deleteAdminRunner

`DELETE /admin/actions/runners/{runner_id}` · Instance administrator

`forgejo.admin` → Delete runner. Output: one result.

## deleteOrgRunner

`DELETE /orgs/{org}/actions/runners/{runner_id}` · Write access to organization

`forgejo.runners` → Organization → Delete a particular runner that belongs to the organization. Output: one result.

## deleteOrgSecret

`DELETE /orgs/{org}/actions/secrets/{secretname}` · Write access to organization

`forgejo.variables` → Organization → Delete a secret in an organization. Output: one result.

## deleteOrgVariable

`DELETE /orgs/{org}/actions/variables/{variablename}` · Write access to organization

`forgejo.variables` → Organization → Delete organization's variable by name. Output: one result.

## deletePackage

`DELETE /packages/{owner}/{type}/{name}/{version}` · Write access to package

`forgejo.packages` → Delete a package. Output: one result.

## deleteRepoRunner

`DELETE /repos/{owner}/{repo}/actions/runners/{runner_id}` · Write access to repository

`forgejo.runners` → Repository → Delete a particular runner that belongs to a repository. Output: one result.

## deleteRepoSecret

`DELETE /repos/{owner}/{repo}/actions/secrets/{secretname}` · Write access to repository

`forgejo.variables` → Repository → Delete a secret in a repository. Output: one result.

## deleteRepoVariable

`DELETE /repos/{owner}/{repo}/actions/variables/{variablename}` · Write access to repository

`forgejo.variables` → Repository → Delete a repo-level variable. Output: one result.

## deleteUserRunner

`DELETE /user/actions/runners/{runner_id}` · Write access to user

`forgejo.runners` → Account → Delete a particular user-level runner. Output: one result.

## deleteUserSecret

`DELETE /user/actions/secrets/{secretname}` · Write access to user

`forgejo.variables` → Account → Delete a secret in a user scope. Output: one result.

## deleteUserVariable

`DELETE /user/actions/variables/{variablename}` · Write access to user

`forgejo.variables` → Account → Delete a user-level variable which is created by current doer. Output: one result.

## generateRepo

`POST /repos/{template_owner}/{template_repo}/generate` · Write access to repository

`forgejo.projects` → Create a repository using a template. Output: one result.

## getActionsRun

`GET /actions/run` · Automatic Actions job token · dedicated Forgejo job connection (15 minutes) · protected-forgejo-v2 + protected-read

`forgejo.job` → getActionsRun. Output: approved metadata only, one item per record.

## getAdminRunner

`GET /admin/actions/runners/{runner_id}` · Instance administrator

`forgejo.admin` → Get runner. Output: one result.

## getAdminRunners

`GET /admin/actions/runners` · Instance administrator

`forgejo.admin` → List all runners. Output: one item per entry.

Filters: `visible` (boolean), `page` (integer), `limit` (integer).

## getGeneralAPISettings

`GET /settings/api` · Read access to settings

`forgejo.instance` → Settings → Get instance's global settings for api. Output: one result.

## getGeneralAttachmentSettings

`GET /settings/attachment` · Read access to settings

`forgejo.instance` → Settings → Get instance's global settings for Attachment. Output: one result.

## getGeneralRepositorySettings

`GET /settings/repository` · Read access to settings

`forgejo.instance` → Settings → Get instance's global settings for repositories. Output: one result.

## getGeneralUISettings

`GET /settings/ui` · Read access to settings

`forgejo.instance` → Settings → Get instance's global settings for ui. Output: one result.

## getGitignoreTemplateInfo

`GET /gitignore/templates/{name}` · Read access to miscellaneous

`forgejo.instance` → Instance → Returns information about a gitignore template. Output: one result.

## getLabelTemplateInfo

`GET /label/templates/{name}` · Read access to miscellaneous

`forgejo.instance` → Instance → Returns all labels in a template. Output: one item per entry.

## getLicenseTemplateInfo

`GET /licenses/{name}` · Read access to miscellaneous

`forgejo.instance` → Instance → Returns information about a license template. Output: one result.

## getNodeInfo

`GET /nodeinfo` · Read access to miscellaneous

`forgejo.instance` → Instance → Returns the nodeinfo of the Forgejo application. Output: one result.

## getOrgRunner

`GET /orgs/{org}/actions/runners/{runner_id}` · Read access to organization

`forgejo.runners` → Organization → Get a particular runner that belongs to the organization. Output: one result.

## getOrgRunners

`GET /orgs/{org}/actions/runners` · Read access to organization

`forgejo.runners` → Organization → Get the organization's runners. Output: one item per entry.

Filters: `visible` (boolean), `page` (integer), `limit` (integer).

## getOrgVariable

`GET /orgs/{org}/actions/variables/{variablename}` · Read access to organization

`forgejo.variables` → Organization → Get organization's variable by name. Output: one result.

## getOrgVariablesList

`GET /orgs/{org}/actions/variables` · Read access to organization

`forgejo.variables` → Organization → List variables of an organization. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## getPackage

`GET /packages/{owner}/{type}/{name}/{version}` · Read access to package

`forgejo.packages` → Gets a package. Output: one result.

## getRepoRunner

`GET /repos/{owner}/{repo}/actions/runners/{runner_id}` · Read access to repository

`forgejo.runners` → Repository → Get a particular runner that belongs to the repository. Output: one result.

## getRepoRunners

`GET /repos/{owner}/{repo}/actions/runners` · Read access to repository

`forgejo.runners` → Repository → Get runners belonging to the repository. Output: one item per entry.

Filters: `visible` (boolean), `page` (integer), `limit` (integer).

## getRepoVariable

`GET /repos/{owner}/{repo}/actions/variables/{variablename}` · Read access to repository

`forgejo.variables` → Repository → Get a repo-level variable. Output: one result.

## getRepoVariablesList

`GET /repos/{owner}/{repo}/actions/variables` · Read access to repository

`forgejo.variables` → Repository → Get repo-level variables list. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## getSSHSigningKey

`GET /signing-key.ssh` · Read access to miscellaneous

`forgejo.instance` → Instance → Get default signing-key.ssh. Output: one result.

## getSigningKey

`GET /signing-key.gpg` · Read access to miscellaneous

`forgejo.instance` → Instance → Get default signing-key.gpg. Output: one result.

## getUserRunner

`GET /user/actions/runners/{runner_id}` · Read access to user

`forgejo.runners` → Account → Get a particular runner that belongs to the user. Output: one result.

## getUserRunners

`GET /user/actions/runners` · Read access to user

`forgejo.runners` → Account → Get the user's runners. Output: one item per entry.

Filters: `visible` (boolean), `page` (integer), `limit` (integer).

## getUserSettings

`GET /user/settings` · Read access to user

`forgejo.profile` → People → Get current user's account settings. Output: one result.

## getUserVariable

`GET /user/actions/variables/{variablename}` · Read access to user

`forgejo.variables` → Account → Get a user-level variable which is created by current doer. Output: one result.

## getUserVariablesList

`GET /user/actions/variables` · Read access to user

`forgejo.variables` → Account → Get the user-level list of variables which is created by current doer. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## getVerificationToken

`GET /user/gpg_key_token` · Read access to user · dedicated Forgejo API connection · protected-forgejo-v2 + protected-capture

`forgejo.challenge` → getVerificationToken. Output: one public receipt.

## getVersion

`GET /version` · Read access to miscellaneous

`forgejo.instance` → Instance → Get instance version. Output: one result.

## issueAddLabel

`POST /repos/{owner}/{repo}/issues/{index}/labels` · Write access to issue

`forgejo.planning` → Labels → Add a label to an issue. Output: one item per entry.

## issueAddSubscription

`PUT /repos/{owner}/{repo}/issues/{index}/subscriptions/{user}` · Write access to issue

`forgejo.issues` → Issue → Subscribe user to issue. Output: one result.

## issueAddTime

`POST /repos/{owner}/{repo}/issues/{index}/times` · Write access to issue

`forgejo.time` → Add tracked time to a issue. Output: one result.

## issueCheckSubscription

`GET /repos/{owner}/{repo}/issues/{index}/subscriptions/check` · Read access to issue

`forgejo.issues` → Issue → Check if user is subscribed to an issue. Output: one result.

## issueClearLabels

`DELETE /repos/{owner}/{repo}/issues/{index}/labels` · Write access to issue

`forgejo.planning` → Labels → Remove all labels from an issue. Output: one result.

## issueCreateComment

`POST /repos/{owner}/{repo}/issues/{index}/comments` · Write access to issue

`forgejo.comments` → Add comment. Output: one result.

## issueCreateIssue

`POST /repos/{owner}/{repo}/issues` · Write access to issue

`forgejo.repository` → Issues → Create issue. Output: one result.

## issueCreateIssueAttachment

`POST /repos/{owner}/{repo}/issues/{index}/assets` · Write access to issue

`forgejo.uploads` → Attachments → Upload issue attachment. Output: one result.

Filters: `name` (string), `updated_at` (string).

## issueCreateIssueBlocking

`POST /repos/{owner}/{repo}/issues/{index}/blocks` · Write access to issue

`forgejo.issues` → Issue → Block the issue given in the body by the issue in path. Output: one result.

## issueCreateIssueCommentAttachment

`POST /repos/{owner}/{repo}/issues/comments/{id}/assets` · Write access to issue

`forgejo.uploads` → Comments → Upload comment attachment. Output: one result.

Filters: `name` (string), `updated_at` (string).

## issueCreateIssueDependencies

`POST /repos/{owner}/{repo}/issues/{index}/dependencies` · Write access to issue

`forgejo.issues` → Issue → Make the issue in the url depend on the issue in the form. Output: one result.

## issueCreateLabel

`POST /repos/{owner}/{repo}/labels` · Write access to issue

`forgejo.planning` → Labels → Create a label. Output: one result.

## issueCreateMilestone

`POST /repos/{owner}/{repo}/milestones` · Write access to issue

`forgejo.planning` → Milestones → Create a milestone. Output: one result.

## issueDelete

`DELETE /repos/{owner}/{repo}/issues/{index}` · Write access to issue

`forgejo.issues` → Issue → Delete an issue. Output: one result.

## issueDeleteComment

`DELETE /repos/{owner}/{repo}/issues/comments/{id}` · Write access to issue

`forgejo.discussion` → Comments → Delete a comment. Output: one result.

## issueDeleteCommentDeprecated

`DELETE /repos/{owner}/{repo}/issues/{index}/comments/{id}` · Write access to issue

Deprecated. See [issueDeleteComment](#issuedeletecomment).

`forgejo.discussion` → Comments → Delete a comment (deprecated). Output: one result.

## issueDeleteCommentReaction

`DELETE /repos/{owner}/{repo}/issues/comments/{id}/reactions` · Write access to issue

`forgejo.discussion` → Comments → Remove a reaction from a comment of an issue. Output: one result.

## issueDeleteIssueAttachment

`DELETE /repos/{owner}/{repo}/issues/{index}/assets/{attachment_id}` · Write access to issue

`forgejo.issues` → Attachments → Delete an issue attachment. Output: one result.

## issueDeleteIssueCommentAttachment

`DELETE /repos/{owner}/{repo}/issues/comments/{id}/assets/{attachment_id}` · Write access to issue

`forgejo.discussion` → Comments → Delete a comment attachment. Output: one result.

## issueDeleteIssueReaction

`DELETE /repos/{owner}/{repo}/issues/{index}/reactions` · Write access to issue

`forgejo.discussion` → Reactions → Remove a reaction from an issue. Output: one result.

## issueDeleteLabel

`DELETE /repos/{owner}/{repo}/labels/{id}` · Write access to issue

`forgejo.planning` → Labels → Delete a label. Output: one result.

## issueDeleteMilestone

`DELETE /repos/{owner}/{repo}/milestones/{id}` · Write access to issue

`forgejo.planning` → Milestones → Delete a milestone. Output: one result.

## issueDeleteStopWatch

`DELETE /repos/{owner}/{repo}/issues/{index}/stopwatch/delete` · Write access to issue

`forgejo.time` → Delete an issue's existing stopwatch. Output: one result.

## issueDeleteSubscription

`DELETE /repos/{owner}/{repo}/issues/{index}/subscriptions/{user}` · Write access to issue

`forgejo.issues` → Issue → Unsubscribe user from issue. Output: one result.

## issueDeleteTime

`DELETE /repos/{owner}/{repo}/issues/{index}/times/{id}` · Write access to issue

`forgejo.time` → Delete specific tracked time. Output: one result.

## issueEditComment

`PATCH /repos/{owner}/{repo}/issues/comments/{id}` · Write access to issue

`forgejo.discussion` → Comments → Edit a comment. Output: one result.

## issueEditCommentDeprecated

`PATCH /repos/{owner}/{repo}/issues/{index}/comments/{id}` · Write access to issue

Deprecated. See [issueEditComment](#issueeditcomment).

`forgejo.discussion` → Comments → Edit a comment (deprecated). Output: one result.

## issueEditIssue

`PATCH /repos/{owner}/{repo}/issues/{index}` · Write access to issue

`forgejo.issues` → Issue → Edit issue. Output: one result.

## issueEditIssueAttachment

`PATCH /repos/{owner}/{repo}/issues/{index}/assets/{attachment_id}` · Write access to issue

`forgejo.issues` → Attachments → Edit an issue attachment. Output: one result.

## issueEditIssueCommentAttachment

`PATCH /repos/{owner}/{repo}/issues/comments/{id}/assets/{attachment_id}` · Write access to issue

`forgejo.discussion` → Comments → Edit a comment attachment. Output: one result.

## issueEditIssueDeadline

`POST /repos/{owner}/{repo}/issues/{index}/deadline` · Write access to issue

`forgejo.issues` → Issue → Set or clear issue deadline. Output: one result.

## issueEditLabel

`PATCH /repos/{owner}/{repo}/labels/{id}` · Write access to issue

`forgejo.planning` → Labels → Update a label. Output: one result.

## issueEditMilestone

`PATCH /repos/{owner}/{repo}/milestones/{id}` · Write access to issue

`forgejo.planning` → Milestones → Update a milestone. Output: one result.

## issueGetComment

`GET /repos/{owner}/{repo}/issues/comments/{id}` · Read access to issue

`forgejo.discussion` → Comments → Get a comment. Output: one result.

## issueGetCommentReactions

`GET /repos/{owner}/{repo}/issues/comments/{id}/reactions` · Read access to issue

`forgejo.discussion` → Comments → Get a list of reactions from a comment of an issue. Output: one item per entry.

## issueGetComments

`GET /repos/{owner}/{repo}/issues/{index}/comments` · Read access to issue

`forgejo.discussion` → Comments → List issue comments. Output: one item per entry.

Filters: `since` (string), `before` (string).

## issueGetCommentsAndTimeline

`GET /repos/{owner}/{repo}/issues/{index}/timeline` · Read access to issue

`forgejo.issues` → Issue → List all comments and events on an issue. Output: one item per entry.

Filters: `since` (string), `page` (integer), `limit` (integer), `before` (string).

## issueGetIssue

`GET /repos/{owner}/{repo}/issues/{index}` · Read access to issue

`forgejo.issues` → Issue → Get issue. Output: one result.

## issueGetIssueAttachment

`GET /repos/{owner}/{repo}/issues/{index}/assets/{attachment_id}` · Read access to issue

`forgejo.issues` → Attachments → Get an issue attachment. Output: one result.

## issueGetIssueCommentAttachment

`GET /repos/{owner}/{repo}/issues/comments/{id}/assets/{attachment_id}` · Read access to issue

`forgejo.discussion` → Comments → Get a comment attachment. Output: one result.

## issueGetIssueReactions

`GET /repos/{owner}/{repo}/issues/{index}/reactions` · Read access to issue

`forgejo.discussion` → Reactions → Get a list reactions of an issue. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## issueGetLabel

`GET /repos/{owner}/{repo}/labels/{id}` · Read access to issue

`forgejo.planning` → Labels → Get a single label. Output: one result.

## issueGetLabels

`GET /repos/{owner}/{repo}/issues/{index}/labels` · Read access to issue

`forgejo.planning` → Labels → Get an issue's labels. Output: one item per entry.

## issueGetMilestone

`GET /repos/{owner}/{repo}/milestones/{id}` · Read access to issue

`forgejo.planning` → Milestones → Get a milestone. Output: one result.

## issueGetMilestonesList

`GET /repos/{owner}/{repo}/milestones` · Read access to issue

`forgejo.planning` → Milestones → Get all of a repository's opened milestones. Output: one item per entry.

Filters: `state` (string), `name` (string), `page` (integer), `limit` (integer).

## issueGetRepoComments

`GET /repos/{owner}/{repo}/issues/comments` · Read access to issue

`forgejo.discussion` → Comments → List repository comments. Output: one item per entry.

Filters: `since` (string), `before` (string), `page` (integer), `limit` (integer).

## issueListBlocks

`GET /repos/{owner}/{repo}/issues/{index}/blocks` · Read access to issue

`forgejo.issues` → Issue → List issues that are blocked by this issue. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## issueListIssueAttachments

`GET /repos/{owner}/{repo}/issues/{index}/assets` · Read access to issue

`forgejo.issues` → Attachments → List issue's attachments. Output: one item per entry.

## issueListIssueCommentAttachments

`GET /repos/{owner}/{repo}/issues/comments/{id}/assets` · Read access to issue

`forgejo.discussion` → Comments → List comment's attachments. Output: one item per entry.

## issueListIssueDependencies

`GET /repos/{owner}/{repo}/issues/{index}/dependencies` · Read access to issue

`forgejo.issues` → Issue → List an issue's dependencies, i.e all issues that block this issue. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## issueListIssues

`GET /repos/{owner}/{repo}/issues` · Read access to issue

`forgejo.repository` → Issues → List issues. Output: one item per entry.

Filters: `state` (string), `labels` (string), `q` (string), `type` (string), `milestones` (string), `since` (string), `before` (string), `created_by` (string), `assigned_by` (string), `mentioned_by` (string), `page` (integer), `limit` (integer), `sort` (string).

## issueListLabels

`GET /repos/{owner}/{repo}/labels` · Read access to issue

`forgejo.planning` → Labels → Get all of a repository's labels. Output: one item per entry.

Filters: `sort` (string), `page` (integer), `limit` (integer).

## issuePostCommentReaction

`POST /repos/{owner}/{repo}/issues/comments/{id}/reactions` · Write access to issue

`forgejo.discussion` → Comments → Add a reaction to a comment of an issue. Output: one result.

## issuePostIssueReaction

`POST /repos/{owner}/{repo}/issues/{index}/reactions` · Write access to issue

`forgejo.discussion` → Reactions → Add a reaction to an issue. Output: one result.

## issueRemoveIssueBlocking

`DELETE /repos/{owner}/{repo}/issues/{index}/blocks` · Write access to issue

`forgejo.issues` → Issue → Unblock the issue given in the body by the issue in path. Output: one result.

## issueRemoveIssueDependencies

`DELETE /repos/{owner}/{repo}/issues/{index}/dependencies` · Write access to issue

`forgejo.issues` → Issue → Remove an issue dependency. Output: one result.

## issueRemoveLabel

`DELETE /repos/{owner}/{repo}/issues/{index}/labels/{identifier}` · Write access to issue

`forgejo.planning` → Labels → Remove a label from an issue. Output: one result.

## issueReplaceLabels

`PUT /repos/{owner}/{repo}/issues/{index}/labels` · Write access to issue

`forgejo.planning` → Labels → Replace an issue's labels. Output: one item per entry.

## issueResetTime

`DELETE /repos/{owner}/{repo}/issues/{index}/times` · Write access to issue

`forgejo.time` → Reset a tracked time of an issue. Output: one result.

## issueSearchIssues

`GET /repos/issues/search` · Read access to issue

`forgejo.issues` → Issue → Search issues. Output: one item per entry.

Filters: `state` (string), `labels` (string), `milestones` (string), `q` (string), `priority_repo_id` (integer), `type` (string), `since` (string), `before` (string), `assigned` (boolean), `created` (boolean), `mentioned` (boolean), `review_requested` (boolean), `reviewed` (boolean), `owner` (string), `team` (string), `page` (integer), `limit` (integer), `sort` (string).

## issueStartStopWatch

`POST /repos/{owner}/{repo}/issues/{index}/stopwatch/start` · Write access to issue

`forgejo.time` → Start stopwatch on an issue. Output: one result.

## issueStopStopWatch

`POST /repos/{owner}/{repo}/issues/{index}/stopwatch/stop` · Write access to issue

`forgejo.time` → Stop an issue's existing stopwatch. Output: one result.

## issueSubscriptions

`GET /repos/{owner}/{repo}/issues/{index}/subscriptions` · Read access to issue

`forgejo.issues` → Issue → Get users who subscribed on an issue. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## issueTrackedTimes

`GET /repos/{owner}/{repo}/issues/{index}/times` · Read access to issue

`forgejo.time` → List an issue's tracked times. Output: one item per entry.

Filters: `user` (string), `since` (string), `before` (string), `page` (integer), `limit` (integer).

## linkPackage

`POST /packages/{owner}/{type}/{name}/-/link/{repo_name}` · Write access to package

`forgejo.packages` → Link a package to a repository. Output: one result.

## listForks

`GET /repos/{owner}/{repo}/forks` · Read access to repository

`forgejo.branches` → Repository → List a repository's forks. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## listGitignoresTemplates

`GET /gitignore/templates` · Read access to miscellaneous

`forgejo.instance` → Instance → Returns a list of all gitignore templates. Output: one item per entry.

## listLabelTemplates

`GET /label/templates` · Read access to miscellaneous

`forgejo.instance` → Instance → Returns a list of all label templates. Output: one item per entry.

## listLicenseTemplates

`GET /licenses` · Read access to miscellaneous

`forgejo.instance` → Instance → Returns a list of all license templates. Output: one item per entry.

## listPackageFiles

`GET /packages/{owner}/{type}/{name}/{version}/files` · Read access to package

`forgejo.packages` → Gets all files of a package. Output: one item per entry.

## listPackages

`GET /packages/{owner}` · Read access to package

`forgejo.packages` → Gets all packages of an owner. Output: one item per entry.

Filters: `page` (integer), `limit` (integer), `type` (string), `q` (string).

## lockIssue

`PUT /repos/{owner}/{repo}/issues/{index}/lock` · Write access to issue

`forgejo.issues` → Issue → Lock an issue. Output: one result.

## moveIssuePin

`PATCH /repos/{owner}/{repo}/issues/{index}/pin/{position}` · Write access to issue

`forgejo.issues` → Issue → Moves the Pin to the given Position. Output: one result.

## notifyGetList

`GET /notifications` · Read access to notification

`forgejo.notifications` → List users's notification threads. Output: one item per entry.

Filters: `all` (boolean), `status-types` (array), `subject-type` (array), `since` (string), `before` (string), `page` (integer), `limit` (integer).

## notifyGetRepoList

`GET /repos/{owner}/{repo}/notifications` · Read access to notification

`forgejo.notifications` → List users's notification threads on a specific repo. Output: one item per entry.

Filters: `all` (boolean), `status-types` (array), `subject-type` (array), `since` (string), `before` (string), `page` (integer), `limit` (integer).

## notifyGetThread

`GET /notifications/threads/{id}` · Read access to notification

`forgejo.notifications` → Get notification thread by ID. Output: one result.

## notifyNewAvailable

`GET /notifications/new` · Read access to notification

`forgejo.notifications` → Check if unread notifications exist. Output: one result.

## notifyReadList

`PUT /notifications` · Write access to notification

`forgejo.notifications` → Mark notification threads as read, pinned or unread. Output: one item per entry.

Filters: `last_read_at` (string), `all` (boolean), `status-types` (array), `to-status` (string).

## notifyReadRepoList

`PUT /repos/{owner}/{repo}/notifications` · Write access to notification

`forgejo.notifications` → Mark notification threads as read, pinned or unread on a specific repo. Output: one item per entry.

Filters: `all` (boolean), `status-types` (array), `to-status` (string), `last_read_at` (string).

## notifyReadThread

`PATCH /notifications/threads/{id}` · Write access to notification

`forgejo.notifications` → Mark notification thread as read by ID. Output: one result.

Filters: `to-status` (string).

## orgAddTeamMember

`PUT /teams/{id}/members/{username}` · Write access to organization

`forgejo.teams` → Add a team member. Output: one result.

## orgAddTeamRepository

`PUT /teams/{id}/repos/{org}/{repo}` · Write access to organization

`forgejo.teams` → Add a repository to a team. Output: one result.

## orgBlockUser

`PUT /orgs/{org}/block/{username}` · Write access to organization

`forgejo.organizations` → Blocks a user from the organization. Output: one result.

## orgCheckQuota

`GET /orgs/{org}/quota/check` · Read access to organization

`forgejo.members` → Quotas → Check if the organization is over quota for a given subject. Output: one result.

Filters: `subject` (string).

## orgConcealMember

`DELETE /orgs/{org}/public_members/{username}` · Write access to organization

`forgejo.members` → Organization → Conceal a user's membership. Output: one result.

## orgCreate

`POST /orgs` · Write access to organization

`forgejo.organizations` → Create an organization. Output: one result.

## orgCreateHook

`POST /orgs/{org}/hooks` · Write access to organization · dedicated Forgejo API connection · protected-forgejo-v2 + protected-input

`forgejo.webhooks` → orgCreateHook. Output: one public receipt.

## orgCreateLabel

`POST /orgs/{org}/labels` · Write access to organization

`forgejo.members` → Labels → Create a label for an organization. Output: one result.

## orgCreateTeam

`POST /orgs/{org}/teams` · Write access to organization

`forgejo.teams` → Create a team. Output: one result.

## orgDelete

`DELETE /orgs/{org}` · Write access to organization

`forgejo.organizations` → Delete an organization. Output: one result.

## orgDeleteAvatar

`DELETE /orgs/{org}/avatar` · Write access to organization

`forgejo.organizations` → Delete an organization's avatar. It will be replaced by a default one. Output: one result.

## orgDeleteHook

`DELETE /orgs/{org}/hooks/{id}` · Write access to organization

`forgejo.organizations` → Delete a hook. Output: one result.

## orgDeleteLabel

`DELETE /orgs/{org}/labels/{id}` · Write access to organization

`forgejo.members` → Labels → Delete a label. Output: one result.

## orgDeleteMember

`DELETE /orgs/{org}/members/{username}` · Write access to organization

`forgejo.members` → Organization → Remove a member from an organization. Output: one result.

## orgDeleteTeam

`DELETE /teams/{id}` · Write access to organization

`forgejo.teams` → Delete a team. Output: one result.

## orgEdit

`PATCH /orgs/{org}` · Write access to organization

`forgejo.organizations` → Edit an organization. Output: one result.

## orgEditHook

`PATCH /orgs/{org}/hooks/{id}` · Write access to organization · dedicated Forgejo API connection · protected-forgejo-v2 + protected-input

`forgejo.webhooks` → orgEditHook. Output: one public receipt.

## orgEditLabel

`PATCH /orgs/{org}/labels/{id}` · Write access to organization

`forgejo.members` → Labels → Update a label. Output: one result.

## orgEditTeam

`PATCH /teams/{id}` · Write access to organization

`forgejo.teams` → Edit a team. Output: one result.

## orgGet

`GET /orgs/{org}` · Read access to organization

`forgejo.organizations` → Get an organization. Output: one result.

## orgGetAll

`GET /orgs` · Read access to organization

`forgejo.organizations` → List all organizations. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## orgGetHook

`GET /orgs/{org}/hooks/{id}` · Read access to organization · dedicated Forgejo API connection · protected-forgejo-v2 + protected-read

`forgejo.hookinfo` → orgGetHook. Output: approved metadata only, one item per record.

## orgGetLabel

`GET /orgs/{org}/labels/{id}` · Read access to organization

`forgejo.members` → Labels → Get a single label. Output: one result.

## orgGetQuota

`GET /orgs/{org}/quota` · Read access to organization

`forgejo.members` → Quotas → Get quota information for an organization. Output: one result.

## orgGetRunnerRegistrationToken

`GET /orgs/{org}/actions/runners/registration-token` · Read access to organization · dedicated Forgejo API connection · protected-forgejo-v2 + protected-capture

Deprecated. See [registerOrgRunner](#registerorgrunner).

`forgejo.registration` → orgGetRunnerRegistrationToken (deprecated). Output: one public receipt.

## orgGetTeam

`GET /teams/{id}` · Read access to organization

`forgejo.teams` → Get a team. Output: one result.

## orgGetUserPermissions

`GET /users/{username}/orgs/{org}/permissions` · Read access to organization

`forgejo.organizations` → Get user permissions in organization. Output: one result.

## orgIsMember

`GET /orgs/{org}/members/{username}` · Read access to organization

`forgejo.members` → Organization → Check if a user is a member of an organization. Output: one boolean value.

## orgIsPublicMember

`GET /orgs/{org}/public_members/{username}` · Read access to organization

`forgejo.members` → Organization → Check if a user is a public member of an organization. Output: one boolean value.

## orgListActionsSecrets

`GET /orgs/{org}/actions/secrets` · Read access to organization

`forgejo.variables` → Organization → List actions secrets of an organization. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## orgListActivityFeeds

`GET /orgs/{org}/activities/feeds` · Read access to organization

`forgejo.organizations` → List an organization's activity feeds. Output: one item per entry.

Filters: `date` (string), `page` (integer), `limit` (integer).

## orgListBlockedUsers

`GET /orgs/{org}/list_blocked` · Read access to organization

`forgejo.organizations` → List the organization's blocked users. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## orgListCurrentUserOrgs

`GET /user/orgs` · Read access to organization

`forgejo.organizations` → List the current user's organizations. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## orgListHooks

`GET /orgs/{org}/hooks` · Read access to organization · dedicated Forgejo API connection · protected-forgejo-v2 + protected-read

`forgejo.hookinfo` → orgListHooks. Output: approved metadata only, one item per record.

Filters: `page` (integer), `limit` (integer).

## orgListLabels

`GET /orgs/{org}/labels` · Read access to organization

`forgejo.members` → Labels → List an organization's labels. Output: one item per entry.

Filters: `sort` (string), `page` (integer), `limit` (integer).

## orgListMembers

`GET /orgs/{org}/members` · Read access to organization

`forgejo.members` → Organization → List an organization's members. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## orgListPublicMembers

`GET /orgs/{org}/public_members` · Read access to organization

`forgejo.members` → Organization → List an organization's public members. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## orgListQuotaArtifacts

`GET /orgs/{org}/quota/artifacts` · Read access to organization

`forgejo.members` → Quotas → List the artifacts affecting the organization's quota. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## orgListQuotaAttachments

`GET /orgs/{org}/quota/attachments` · Read access to organization

`forgejo.members` → Quotas → List the attachments affecting the organization's quota. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## orgListQuotaPackages

`GET /orgs/{org}/quota/packages` · Read access to organization

`forgejo.members` → Quotas → List the packages affecting the organization's quota. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## orgListRepos

`GET /orgs/{org}/repos` · Read access to organization

`forgejo.organizations` → List an organization's repos. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## orgListTeamActivityFeeds

`GET /teams/{id}/activities/feeds` · Read access to organization

`forgejo.teams` → List a team's activity feeds. Output: one item per entry.

Filters: `date` (string), `page` (integer), `limit` (integer).

## orgListTeamMember

`GET /teams/{id}/members/{username}` · Read access to organization

`forgejo.teams` → List a particular member of team. Output: one result.

## orgListTeamMembers

`GET /teams/{id}/members` · Read access to organization

`forgejo.teams` → List a team's members. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## orgListTeamRepo

`GET /teams/{id}/repos/{org}/{repo}` · Read access to organization

`forgejo.teams` → List a particular repo of team. Output: one result.

## orgListTeamRepos

`GET /teams/{id}/repos` · Read access to organization

`forgejo.teams` → List a team's repos. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## orgListTeams

`GET /orgs/{org}/teams` · Read access to organization

`forgejo.teams` → List an organization's teams. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## orgListUserOrgs

`GET /users/{username}/orgs` · Read access to organization

`forgejo.organizations` → List a user's organizations. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## orgPublicizeMember

`PUT /orgs/{org}/public_members/{username}` · Write access to organization

`forgejo.members` → Organization → Publicize a user's membership. Output: one result.

## orgRemoveTeamMember

`DELETE /teams/{id}/members/{username}` · Write access to organization

`forgejo.teams` → Remove a team member. Output: one result.

## orgRemoveTeamRepository

`DELETE /teams/{id}/repos/{org}/{repo}` · Write access to organization

`forgejo.teams` → Remove a repository from a team. Output: one result.

## orgSearchRunJobs

`GET /orgs/{org}/actions/runners/jobs` · Read access to organization

`forgejo.runners` → Organization → Search for organization's action jobs according filter conditions. Output: one item per entry.

Filters: `labels` (string).

## orgUnblockUser

`PUT /orgs/{org}/unblock/{username}` · Write access to organization

`forgejo.organizations` → Unblock a user from the organization. Output: one result.

## orgUpdateAvatar

`POST /orgs/{org}/avatar` · Write access to organization

`forgejo.organizations` → Update an organization's avatar. Output: one result.

## pinIssue

`POST /repos/{owner}/{repo}/issues/{index}/pin` · Write access to issue

`forgejo.issues` → Issue → Pin an Issue. Output: one result.

## registerAdminRunner

`POST /admin/actions/runners` · Instance administrator · dedicated Forgejo API connection · protected-forgejo-v2 + protected-capture

`forgejo.registrationdirect` → registerAdminRunner. Output: one public receipt.

## registerOrgRunner

`POST /orgs/{org}/actions/runners` · Write access to organization · dedicated Forgejo API connection · protected-forgejo-v2 + protected-capture

`forgejo.registrationdirect` → registerOrgRunner. Output: one public receipt.

## registerRepoRunner

`POST /repos/{owner}/{repo}/actions/runners` · Write access to repository

`forgejo.runner` → Register repository runner. Output: one public receipt.

## registerUserRunner

`POST /user/actions/runners` · Write access to user · dedicated Forgejo API connection · protected-forgejo-v2 + protected-capture

`forgejo.registrationdirect` → registerUserRunner. Output: one public receipt.

## rejectRepoTransfer

`POST /repos/{owner}/{repo}/transfer/reject` · Write access to repository

`forgejo.access` → Repository → Reject a repo transfer. Output: one result.

## renameOrg

`POST /orgs/{org}/rename` · Write access to organization

`forgejo.organizations` → Rename an organization. Output: one result.

## renderMarkdown

`POST /markdown` · Write access to miscellaneous

`forgejo.instance` → Instance → Render a markdown document as HTML. Output: one result.

## renderMarkdownRaw

`POST /markdown/raw` · Write access to miscellaneous

`forgejo.instance` → Instance → Render plain Markdown. Output: one result.

## renderMarkup

`POST /markup` · Write access to miscellaneous

`forgejo.instance` → Instance → Render a markup document as HTML. Output: one result.

## repoAddCollaborator

`PUT /repos/{owner}/{repo}/collaborators/{collaborator}` · Write access to repository

`forgejo.access` → Repository → Add a collaborator to a repository. Output: one result.

## repoAddFlag

`PUT /repos/{owner}/{repo}/flags/{flag}` · Write access to repository

`forgejo.activity` → Flags → Add a flag to a repository. Output: one result.

## repoAddPushMirror

`POST /repos/{owner}/{repo}/push_mirrors` · Write access to repository · dedicated Forgejo API connection · protected-forgejo-v2 + protected-input

`forgejo.pushmirror` → repoAddPushMirror. Output: one public receipt.

## repoAddTeam

`PUT /repos/{owner}/{repo}/teams/{team}` · Write access to repository

`forgejo.access` → Teams → Add a team to a repository. Output: one result.

## repoAddTopic

`PUT /repos/{owner}/{repo}/topics/{topic}` · Write access to repository

`forgejo.activity` → Topics → Add a topic to a repository. Output: one result.

## repoApplyDiffPatch

`POST /repos/{owner}/{repo}/diffpatch` · Write access to repository

`forgejo.files` → Apply diff patch to repository. Output: one result.

## repoCancelScheduledAutoMerge

`DELETE /repos/{owner}/{repo}/pulls/{index}/merge` · Write access to repository

`forgejo.pulls` → Cancel the scheduled auto merge for the given pull request. Output: one result.

## repoChangeFiles

`POST /repos/{owner}/{repo}/contents` · Write access to repository

`forgejo.files` → Modify multiple files in a repository. Output: one result.

## repoCheckCollaborator

`GET /repos/{owner}/{repo}/collaborators/{collaborator}` · Read access to repository

`forgejo.access` → Repository → Check if a user is a collaborator of a repository. Output: one boolean value.

## repoCheckFlag

`GET /repos/{owner}/{repo}/flags/{flag}` · Read access to repository

`forgejo.activity` → Flags → Check if a repository has a given flag. Output: one boolean value.

## repoCheckTeam

`GET /repos/{owner}/{repo}/teams/{team}` · Read access to repository

`forgejo.access` → Teams → Check if a team is assigned to a repository. Output: one result.

## repoCompareDiff

`GET /repos/{owner}/{repo}/compare/{basehead}` · Read access to repository

`forgejo.commits` → Get commit comparison information. Output: one result.

Filters: `verification` (boolean), `files` (boolean).

## repoConvert

`POST /repos/{owner}/{repo}/convert` · Write access to repository

`forgejo.projects` → Convert a mirror repo to a normal repo. Output: one result.

## repoCreateBranch

`POST /repos/{owner}/{repo}/branches` · Write access to repository

`forgejo.branches` → Branches → Create a branch. Output: one result.

## repoCreateBranchProtection

`POST /repos/{owner}/{repo}/branch_protections` · Write access to repository

`forgejo.protection` → Create a branch protections for a repository. Output: one result.

## repoCreateFile

`POST /repos/{owner}/{repo}/contents/{filepath}` · Write access to repository

`forgejo.files` → Create a file in a repository. Output: one result.

## repoCreateHook

`POST /repos/{owner}/{repo}/hooks` · Write access to repository · dedicated Forgejo API connection · protected-forgejo-v2 + protected-input

`forgejo.webhooks` → repoCreateHook. Output: one public receipt.

## repoCreateKey

`POST /repos/{owner}/{repo}/keys` · Write access to repository

`forgejo.access` → Keys → Add a key to a repository. Output: one result.

## repoCreatePullRequest

`POST /repos/{owner}/{repo}/pulls` · Write access to repository

`forgejo.pulls` → Create pull request. Output: one result.

## repoCreatePullReview

`POST /repos/{owner}/{repo}/pulls/{index}/reviews` · Write access to repository

`forgejo.reviews` → Reviews → Create a review to an pull request. Output: one result.

## repoCreatePullReviewComment

`POST /repos/{owner}/{repo}/pulls/{index}/reviews/{id}/comments` · Write access to repository

`forgejo.reviews` → Reviews → Add a new comment to a pull request review. Output: one result.

## repoCreatePullReviewRequests

`POST /repos/{owner}/{repo}/pulls/{index}/requested_reviewers` · Write access to repository

`forgejo.reviews` → Repository → Create review requests for a pull request. Output: one item per entry.

## repoCreateRelease

`POST /repos/{owner}/{repo}/releases` · Write access to repository

`forgejo.releases` → Repository → Create release. Output: one result.

## repoCreateReleaseAttachment

`POST /repos/{owner}/{repo}/releases/{id}/assets` · Write access to repository

`forgejo.uploads` → Attachments → Upload release attachment. Output: one result.

Filters: `name` (string).

## repoCreateStatus

`POST /repos/{owner}/{repo}/statuses/{sha}` · Write access to repository

`forgejo.commits` → Create a commit status. Output: one result.

## repoCreateTag

`POST /repos/{owner}/{repo}/tags` · Write access to repository

`forgejo.branches` → Tags → Create a new git tag in a repository. Output: one result.

## repoCreateTagProtection

`POST /repos/{owner}/{repo}/tag_protections` · Write access to repository

`forgejo.protection` → Create a tag protections for a repository. Output: one result.

## repoCreateWikiPage

`POST /repos/{owner}/{repo}/wiki/new` · Write access to repository

`forgejo.wiki` → Create a wiki page. Output: one result.

## repoDelete

`DELETE /repos/{owner}/{repo}` · Write access to repository

`forgejo.projects` → Delete a repository. Output: one result.

## repoDeleteAllFlags

`DELETE /repos/{owner}/{repo}/flags` · Write access to repository

`forgejo.activity` → Flags → Remove all flags from a repository. Output: one result.

## repoDeleteAvatar

`DELETE /repos/{owner}/{repo}/avatar` · Write access to repository

`forgejo.projects` → Delete a repository's avatar. Output: one result.

## repoDeleteBranch

`DELETE /repos/{owner}/{repo}/branches/{branch}` · Write access to repository

`forgejo.branches` → Branches → Delete a specific branch from a repository. Output: one result.

## repoDeleteBranchProtection

`DELETE /repos/{owner}/{repo}/branch_protections/{name}` · Write access to repository

`forgejo.protection` → Delete a specific branch protection for the repository. Output: one result.

## repoDeleteCollaborator

`DELETE /repos/{owner}/{repo}/collaborators/{collaborator}` · Write access to repository

`forgejo.access` → Repository → Delete a collaborator from a repository. Output: one result.

## repoDeleteFile

`DELETE /repos/{owner}/{repo}/contents/{filepath}` · Write access to repository

`forgejo.files` → Delete a file in a repository. Output: one result.

## repoDeleteFlag

`DELETE /repos/{owner}/{repo}/flags/{flag}` · Write access to repository

`forgejo.activity` → Flags → Remove a flag from a repository. Output: one result.

## repoDeleteGitHook

`DELETE /repos/{owner}/{repo}/hooks/git/{id}` · Write access to repository

`forgejo.commits` → Delete a Git hook in a repository. Output: one result.

## repoDeleteHook

`DELETE /repos/{owner}/{repo}/hooks/{id}` · Write access to repository

`forgejo.access` → Repository → Delete a hook in a repository. Output: one result.

## repoDeleteKey

`DELETE /repos/{owner}/{repo}/keys/{id}` · Write access to repository

`forgejo.access` → Keys → Delete a key from a repository. Output: one result.

## repoDeletePullReview

`DELETE /repos/{owner}/{repo}/pulls/{index}/reviews/{id}` · Write access to repository

`forgejo.reviews` → Reviews → Delete a specific review from a pull request. Output: one result.

## repoDeletePullReviewComment

`DELETE /repos/{owner}/{repo}/pulls/{index}/reviews/{id}/comments/{comment}` · Write access to repository

`forgejo.reviews` → Reviews → Delete a pull review comment. Output: one result.

## repoDeletePullReviewRequests

`DELETE /repos/{owner}/{repo}/pulls/{index}/requested_reviewers` · Write access to repository

`forgejo.reviews` → Repository → Cancel review requests for a pull request. Output: one result.

## repoDeletePushMirror

`DELETE /repos/{owner}/{repo}/push_mirrors/{name}` · Write access to repository

`forgejo.projects` → Remove a push mirror from a repository by remoteName. Output: one result.

## repoDeleteRelease

`DELETE /repos/{owner}/{repo}/releases/{id}` · Write access to repository

`forgejo.releases` → Repository → Delete a release. Output: one result.

## repoDeleteReleaseAttachment

`DELETE /repos/{owner}/{repo}/releases/{id}/assets/{attachment_id}` · Write access to repository

`forgejo.releases` → Attachments → Delete a release attachment. Output: one result.

## repoDeleteReleaseByTag

`DELETE /repos/{owner}/{repo}/releases/tags/{tag}` · Write access to repository

`forgejo.releases` → Tags → Delete a release by tag name. Output: one result.

## repoDeleteTag

`DELETE /repos/{owner}/{repo}/tags/{tag}` · Write access to repository

`forgejo.branches` → Tags → Delete a repository's tag by name. Output: one result.

## repoDeleteTagProtection

`DELETE /repos/{owner}/{repo}/tag_protections/{id}` · Write access to repository

`forgejo.protection` → Delete a specific tag protection for the repository. Output: one result.

## repoDeleteTeam

`DELETE /repos/{owner}/{repo}/teams/{team}` · Write access to repository

`forgejo.access` → Teams → Delete a team from a repository. Output: one result.

## repoDeleteTopic

`DELETE /repos/{owner}/{repo}/topics/{topic}` · Write access to repository

`forgejo.activity` → Topics → Delete a topic from a repository. Output: one result.

## repoDeleteWikiPage

`DELETE /repos/{owner}/{repo}/wiki/page/{pageName}` · Write access to repository

`forgejo.wiki` → Delete a wiki page. Output: one result.

## repoDismissPullReview

`POST /repos/{owner}/{repo}/pulls/{index}/reviews/{id}/dismissals` · Write access to repository

`forgejo.reviews` → Reviews → Dismiss a review for a pull request. Output: one result.

## repoDownloadCommitDiffOrPatch

`GET /repos/{owner}/{repo}/git/commits/{sha}.{diffType}` · Read access to repository

`forgejo.commits` → Get a commit's diff or patch. Output: one result.

## repoDownloadPullDiffOrPatch

`GET /repos/{owner}/{repo}/pulls/{index}.{diffType}` · Read access to repository

`forgejo.pulls` → Get a pull request diff or patch. Output: one result.

Filters: `binary` (boolean).

## repoEdit

`PATCH /repos/{owner}/{repo}` · Write access to repository

`forgejo.projects` → Edit a repository's properties. Only fields that are set will be changed. Output: one result.

## repoEditBranchProtection

`PATCH /repos/{owner}/{repo}/branch_protections/{name}` · Write access to repository

`forgejo.protection` → Edit a branch protections for a repository. Only fields that are set will be changed. Output: one result.

## repoEditGitHook

`PATCH /repos/{owner}/{repo}/hooks/git/{id}` · Write access to repository · dedicated Forgejo API connection · protected-forgejo-v2 + protected-input

`forgejo.script` → repoEditGitHook. Output: one public receipt.

## repoEditHook

`PATCH /repos/{owner}/{repo}/hooks/{id}` · Write access to repository · dedicated Forgejo API connection · protected-forgejo-v2 + protected-input

`forgejo.webhooks` → repoEditHook. Output: one public receipt.

## repoEditPullRequest

`PATCH /repos/{owner}/{repo}/pulls/{index}` · Write access to repository

`forgejo.pulls` → Update pull request. Output: one result.

## repoEditRelease

`PATCH /repos/{owner}/{repo}/releases/{id}` · Write access to repository

`forgejo.releases` → Repository → Update a release. Output: one result.

## repoEditReleaseAttachment

`PATCH /repos/{owner}/{repo}/releases/{id}/assets/{attachment_id}` · Write access to repository

`forgejo.releases` → Attachments → Edit a release attachment. Output: one result.

## repoEditTagProtection

`PATCH /repos/{owner}/{repo}/tag_protections/{id}` · Write access to repository

`forgejo.protection` → Edit a tag protections for a repository. Only fields that are set will be changed. Output: one result.

## repoEditWikiPage

`PATCH /repos/{owner}/{repo}/wiki/page/{pageName}` · Write access to repository

`forgejo.wiki` → Edit a wiki page. Output: one result.

## repoGet

`GET /repos/{owner}/{repo}` · Read access to repository

`forgejo.repository` → Repositories → Get repository. Output: one result.

## repoGetActionJob

`GET /repos/{owner}/{repo}/actions/jobs/{job_id}` · Read access to repository

`forgejo.actions` → Get a single workflow run job, including its step list. Output: one result.

## repoGetActionJobLogs

`GET /repos/{owner}/{repo}/actions/jobs/{job_id}/logs` · Read access to repository

`forgejo.actions` → Read job logs. Output: text or one item per NDJSON record.

Filters: `attempt` (integer), `step` (integer), `q` (string), `qi` (boolean), `format` (string).

## repoGetActionRunLogs

`GET /repos/{owner}/{repo}/actions/runs/{run_id}/logs` · Read access to repository

`forgejo.downloads` → Download workflow logs. Output: one binary reference.

## repoGetAllCommits

`GET /repos/{owner}/{repo}/commits` · Read access to repository

`forgejo.commits` → Get a list of all commits from a repository. Output: one item per entry.

Filters: `sha` (string), `path` (string), `stat` (boolean), `verification` (boolean), `files` (boolean), `page` (integer), `limit` (integer), `not` (string).

## repoGetArchive

`GET /repos/{owner}/{repo}/archive/{archive}` · Read access to repository

`forgejo.downloads` → Get an archive of a repository. Output: one binary reference.

## repoGetAssignees

`GET /repos/{owner}/{repo}/assignees` · Read access to repository

`forgejo.activity` → Repository → Return all users that have write access and can be assigned to issues. Output: one item per entry.

## repoGetBranch

`GET /repos/{owner}/{repo}/branches/{branch}` · Read access to repository

`forgejo.branches` → Branches → Get branch and effective protection. Output: one result.

## repoGetBranchProtection

`GET /repos/{owner}/{repo}/branch_protections/{name}` · Read access to repository

`forgejo.protection` → Get a specific branch protection for the repository. Output: one result.

## repoGetByID

`GET /repositories/{id}` · Read access to repository

`forgejo.projects` → Get a repository by id. Output: one result.

## repoGetCombinedStatusByRef

`GET /repos/{owner}/{repo}/commits/{ref}/status` · Read access to repository

`forgejo.commits` → Get a commit's combined status, by branch/tag/commit reference. Output: one result.

Filters: `page` (integer), `limit` (integer).

## repoGetCommitPullRequest

`GET /repos/{owner}/{repo}/commits/{sha}/pull` · Read access to repository

`forgejo.commits` → Get the pull request of the commit. Output: one result.

## repoGetContents

`GET /repos/{owner}/{repo}/contents/{filepath}` · Read access to repository

`forgejo.files` → Get file or directory. Output: one file or one item per directory entry.

Filters: `ref` (string).

## repoGetContentsList

`GET /repos/{owner}/{repo}/contents` · Read access to repository

`forgejo.files` → List root directory. Output: one item per entry.

Filters: `ref` (string).

## repoGetEditorConfig

`GET /repos/{owner}/{repo}/editorconfig/{filepath}` · Read access to repository

`forgejo.files` → Get the EditorConfig definitions of a file in a repository. Output: one result.

Filters: `ref` (string).

## repoGetGitHook

`GET /repos/{owner}/{repo}/hooks/git/{id}` · Read access to repository · dedicated Forgejo API connection · protected-forgejo-v2 + protected-read

`forgejo.gitinfo` → repoGetGitHook. Output: approved metadata only, one item per record.

## repoGetHook

`GET /repos/{owner}/{repo}/hooks/{id}` · Read access to repository · dedicated Forgejo API connection · protected-forgejo-v2 + protected-read

`forgejo.hookinfo` → repoGetHook. Output: approved metadata only, one item per record.

## repoGetIssueConfig

`GET /repos/{owner}/{repo}/issue_config` · Read access to repository

`forgejo.projects` → Returns the issue config for a repo. Output: one result.

## repoGetIssueTemplates

`GET /repos/{owner}/{repo}/issue_templates` · Read access to repository

`forgejo.projects` → Get available issue templates for a repository. Output: one item per entry.

## repoGetKey

`GET /repos/{owner}/{repo}/keys/{id}` · Read access to repository

`forgejo.access` → Keys → Get a repository's key by id. Output: one result.

## repoGetLanguages

`GET /repos/{owner}/{repo}/languages` · Read access to repository

`forgejo.projects` → Get languages and number of bytes of code written. Output: one result.

## repoGetLatestRelease

`GET /repos/{owner}/{repo}/releases/latest` · Read access to repository

`forgejo.repository` → Releases → Get latest release. Output: one result.

## repoGetNote

`GET /repos/{owner}/{repo}/git/notes/{sha}` · Read access to repository

`forgejo.commits` → Get a note corresponding to a single commit from a repository. Output: one result.

Filters: `verification` (boolean), `files` (boolean).

## repoGetPullRequest

`GET /repos/{owner}/{repo}/pulls/{index}` · Read access to repository

`forgejo.repository` → Pulls → Get pull request. Output: one result.

## repoGetPullRequestByBaseHead

`GET /repos/{owner}/{repo}/pulls/{base}/{head}` · Read access to repository

`forgejo.pulls` → Get a pull request by base and head. Output: one result.

## repoGetPullRequestCommits

`GET /repos/{owner}/{repo}/pulls/{index}/commits` · Read access to repository

`forgejo.pulls` → Get commits for a pull request. Output: one item per entry.

Filters: `page` (integer), `limit` (integer), `verification` (boolean), `files` (boolean).

## repoGetPullRequestFiles

`GET /repos/{owner}/{repo}/pulls/{index}/files` · Read access to repository

`forgejo.pulls` → Get changed files for a pull request. Output: one item per entry.

Filters: `skip-to` (string), `whitespace` (string), `page` (integer), `limit` (integer).

## repoGetPullReview

`GET /repos/{owner}/{repo}/pulls/{index}/reviews/{id}` · Read access to repository

`forgejo.reviews` → Reviews → Get pull request review. Output: one result.

## repoGetPullReviewComment

`GET /repos/{owner}/{repo}/pulls/{index}/reviews/{id}/comments/{comment}` · Read access to repository

`forgejo.reviews` → Reviews → Get review comment. Output: one result.

## repoGetPullReviewComments

`GET /repos/{owner}/{repo}/pulls/{index}/reviews/{id}/comments` · Read access to repository

`forgejo.reviews` → Reviews → Get a specific review for a pull request. Output: one item per entry.

## repoGetPushMirrorByRemoteName

`GET /repos/{owner}/{repo}/push_mirrors/{name}` · Read access to repository · dedicated Forgejo API connection · protected-forgejo-v2 + protected-read

`forgejo.mirrorinfo` → repoGetPushMirrorByRemoteName. Output: approved metadata only, one item per record.

## repoGetRawFile

`GET /repos/{owner}/{repo}/raw/{filepath}` · Read access to repository

`forgejo.repository` → Code → Download repository file. Output: one binary reference.

Filters: `ref` (string).

## repoGetRawFileOrLFS

`GET /repos/{owner}/{repo}/media/{filepath}` · Read access to repository

`forgejo.downloads` → Download file including LFS. Output: one binary reference.

Filters: `ref` (string).

## repoGetRelease

`GET /repos/{owner}/{repo}/releases/{id}` · Read access to repository

`forgejo.releases` → Repository → Get a release. Output: one result.

## repoGetReleaseAttachment

`GET /repos/{owner}/{repo}/releases/{id}/assets/{attachment_id}` · Read access to repository

`forgejo.releases` → Attachments → Get a release attachment. Output: one result.

## repoGetReleaseByTag

`GET /repos/{owner}/{repo}/releases/tags/{tag}` · Read access to repository

`forgejo.releases` → Tags → Get a release by tag name. Output: one result.

## repoGetRepoPermissions

`GET /repos/{owner}/{repo}/collaborators/{collaborator}/permission` · Read access to repository

`forgejo.access` → Repository → Get repository permissions for a user. Output: one result.

## repoGetReviewers

`GET /repos/{owner}/{repo}/reviewers` · Read access to repository

`forgejo.activity` → Repository → Return all users that can be requested to review in this repo. Output: one item per entry.

## repoGetRunnerRegistrationToken

`GET /repos/{owner}/{repo}/actions/runners/registration-token` · Read access to repository · dedicated Forgejo API connection · protected-forgejo-v2 + protected-capture

Deprecated. See [registerRepoRunner](#registerreporunner).

`forgejo.registration` → repoGetRunnerRegistrationToken (deprecated). Output: one public receipt.

## repoGetSingleCommit

`GET /repos/{owner}/{repo}/git/commits/{sha}` · Read access to repository

`forgejo.commits` → Get a single commit from a repository. Output: one result.

Filters: `stat` (boolean), `verification` (boolean), `files` (boolean).

## repoGetTag

`GET /repos/{owner}/{repo}/tags/{tag}` · Read access to repository

`forgejo.branches` → Tags → Get the tag of a repository by tag name. Output: one result.

## repoGetTagProtection

`GET /repos/{owner}/{repo}/tag_protections/{id}` · Read access to repository

`forgejo.protection` → Get a specific tag protection for the repository. Output: one result.

## repoGetWikiPage

`GET /repos/{owner}/{repo}/wiki/page/{pageName}` · Read access to repository

`forgejo.wiki` → Get a wiki page. Output: one result.

## repoGetWikiPageRevisions

`GET /repos/{owner}/{repo}/wiki/revisions/{pageName}` · Read access to repository

`forgejo.wiki` → Get revisions of a wiki page. Output: one item per entry.

Filters: `page` (integer).

## repoGetWikiPages

`GET /repos/{owner}/{repo}/wiki/pages` · Read access to repository

`forgejo.wiki` → Get all wiki pages. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## repoListActionsSecrets

`GET /repos/{owner}/{repo}/actions/secrets` · Read access to repository

`forgejo.variables` → Repository → List an repo's actions secrets. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## repoListActivityFeeds

`GET /repos/{owner}/{repo}/activities/feeds` · Read access to repository

`forgejo.projects` → List a repository's activity feeds. Output: one item per entry.

Filters: `date` (string), `page` (integer), `limit` (integer).

## repoListAllGitRefs

`GET /repos/{owner}/{repo}/git/refs` · Read access to repository

`forgejo.commits` → List all Git refs. Output: one item per entry.

## repoListBranchProtection

`GET /repos/{owner}/{repo}/branch_protections` · Read access to repository

`forgejo.protection` → List branch protections for a repository. Output: one item per entry.

## repoListBranches

`GET /repos/{owner}/{repo}/branches` · Read access to repository

`forgejo.branches` → Branches → List branches. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## repoListCollaborators

`GET /repos/{owner}/{repo}/collaborators` · Read access to repository

`forgejo.access` → Repository → List a repository's collaborators. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## repoListFlags

`GET /repos/{owner}/{repo}/flags` · Read access to repository

`forgejo.activity` → Flags → List a repository's flags. Output: one item per entry.

## repoListGitHooks

`GET /repos/{owner}/{repo}/hooks/git` · Read access to repository · dedicated Forgejo API connection · protected-forgejo-v2 + protected-read

`forgejo.gitinfo` → repoListGitHooks. Output: approved metadata only, one item per record.

## repoListGitRefs

`GET /repos/{owner}/{repo}/git/refs/{ref}` · Read access to repository

`forgejo.commits` → Find Git refs. Output: one item per entry.

## repoListHooks

`GET /repos/{owner}/{repo}/hooks` · Read access to repository · dedicated Forgejo API connection · protected-forgejo-v2 + protected-read

`forgejo.hookinfo` → repoListHooks. Output: approved metadata only, one item per record.

Filters: `page` (integer), `limit` (integer).

## repoListKeys

`GET /repos/{owner}/{repo}/keys` · Read access to repository

`forgejo.access` → Keys → List a repository's keys. Output: one item per entry.

Filters: `key_id` (integer), `fingerprint` (string), `page` (integer), `limit` (integer).

## repoListPinnedIssues

`GET /repos/{owner}/{repo}/issues/pinned` · Read access to repository

`forgejo.activity` → Repository → List a repo's pinned issues. Output: one item per entry.

## repoListPinnedPullRequests

`GET /repos/{owner}/{repo}/pulls/pinned` · Read access to repository

`forgejo.pulls` → List a repo's pinned pull requests. Output: one item per entry.

## repoListPullRequests

`GET /repos/{owner}/{repo}/pulls` · Read access to repository

`forgejo.repository` → Pulls → List pull requests. Output: one item per entry.

Filters: `state` (string), `sort` (string), `milestone` (integer), `labels` (array), `poster` (string), `base` (string), `head` (string), `page` (integer), `limit` (integer).

## repoListPullReviews

`GET /repos/{owner}/{repo}/pulls/{index}/reviews` · Read access to repository

`forgejo.reviews` → Reviews → List all reviews for a pull request. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## repoListPushMirrors

`GET /repos/{owner}/{repo}/push_mirrors` · Read access to repository · dedicated Forgejo API connection · protected-forgejo-v2 + protected-read

`forgejo.mirrorinfo` → repoListPushMirrors. Output: approved metadata only, one item per record.

Filters: `page` (integer), `limit` (integer).

## repoListReleaseAttachments

`GET /repos/{owner}/{repo}/releases/{id}/assets` · Read access to repository

`forgejo.repository` → Releases → List release attachments. Output: one item per entry.

## repoListReleases

`GET /repos/{owner}/{repo}/releases` · Read access to repository

`forgejo.releases` → Repository → List a repo's releases. Output: one item per entry.

Filters: `draft` (boolean), `pre-release` (boolean), `q` (string), `page` (integer), `limit` (integer).

## repoListStargazers

`GET /repos/{owner}/{repo}/stargazers` · Read access to repository

`forgejo.activity` → Repository → List a repo's stargazers. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## repoListStatuses

`GET /repos/{owner}/{repo}/statuses/{sha}` · Read access to repository

`forgejo.commits` → Get a commit's statuses. Output: one item per entry.

Filters: `sort` (string), `state` (string), `page` (integer), `limit` (integer).

## repoListStatusesByRef

`GET /repos/{owner}/{repo}/commits/{ref}/statuses` · Read access to repository

`forgejo.commits` → Get a commit's statuses, by branch/tag/commit reference. Output: one item per entry.

Filters: `sort` (string), `state` (string), `page` (integer), `limit` (integer).

## repoListSubscribers

`GET /repos/{owner}/{repo}/subscribers` · Read access to repository

`forgejo.activity` → Repository → List a repo's watchers. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## repoListTagProtection

`GET /repos/{owner}/{repo}/tag_protections` · Read access to repository

`forgejo.protection` → List tag protections for a repository. Output: one item per entry.

## repoListTags

`GET /repos/{owner}/{repo}/tags` · Read access to repository

`forgejo.branches` → Tags → List a repository's tags. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## repoListTeams

`GET /repos/{owner}/{repo}/teams` · Read access to repository

`forgejo.access` → Teams → List a repository's teams. Output: one item per entry.

## repoListTopics

`GET /repos/{owner}/{repo}/topics` · Read access to repository

`forgejo.activity` → Topics → List topics. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## repoMergePullRequest

`POST /repos/{owner}/{repo}/pulls/{index}/merge` · Write access to repository

`forgejo.pulls` → Merge pull request. Output: one result.

## repoMigrate

`POST /repos/migrate` · Write access to repository · dedicated Forgejo API connection · protected-forgejo-v2 + protected-input

`forgejo.migration` → repoMigrate. Output: one public receipt.

## repoMirrorSync

`POST /repos/{owner}/{repo}/mirror-sync` · Write access to repository

`forgejo.projects` → Sync a mirrored repository. Output: one result.

## repoNewPinAllowed

`GET /repos/{owner}/{repo}/new_pin_allowed` · Read access to repository

`forgejo.projects` → Returns if new Issue Pins are allowed. Output: one result.

## repoPullRequestIsMerged

`GET /repos/{owner}/{repo}/pulls/{index}/merge` · Read access to repository

`forgejo.pulls` → Check if a pull request has been merged. Output: one boolean value.

## repoPushMirrorSync

`POST /repos/{owner}/{repo}/push_mirrors-sync` · Write access to repository

`forgejo.projects` → Sync all push mirrored repository. Output: one result.

## repoRemoveNote

`DELETE /repos/{owner}/{repo}/git/notes/{sha}` · Write access to repository

`forgejo.commits` → Removes a note corresponding to a single commit from a repository. Output: one result.

## repoReplaceAllFlags

`PUT /repos/{owner}/{repo}/flags` · Write access to repository

`forgejo.activity` → Flags → Replace all flags of a repository. Output: one result.

## repoRerunActionJob

`POST /repos/{owner}/{repo}/actions/jobs/{job_id}/rerun` · Write access to repository

`forgejo.actions` → Rerun a completed workflow job and its dependent jobs. Output: one result.

## repoSearch

`GET /repos/search` · Read access to repository

`forgejo.repository` → Repositories → Search repositories. Output: one item per entry.

Filters: `q` (string), `topic` (boolean), `includeDesc` (boolean), `uid` (integer), `priority_owner_id` (integer), `team_id` (integer), `starredBy` (integer), `private` (boolean), `is_private` (boolean), `template` (boolean), `archived` (boolean), `mode` (string), `exclusive` (boolean), `sort` (string), `order` (string), `page` (integer), `limit` (integer).

## repoSearchRunJobs

`GET /repos/{owner}/{repo}/actions/runners/jobs` · Read access to repository

`forgejo.runners` → Repository → Search for repository's action jobs according filter conditions. Output: one item per entry.

Filters: `labels` (string).

## repoSetNote

`POST /repos/{owner}/{repo}/git/notes/{sha}` · Write access to repository

`forgejo.commits` → Set a note corresponding to a single commit from a repository. Output: one result.

## repoSigningKey

`GET /repos/{owner}/{repo}/signing-key.gpg` · Read access to repository

`forgejo.projects` → Get signing-key.gpg for given repository. Output: one result.

## repoSubmitPullReview

`POST /repos/{owner}/{repo}/pulls/{index}/reviews/{id}` · Write access to repository

`forgejo.reviews` → Reviews → Submit a pending review to an pull request. Output: one result.

## repoSyncForkBranch

`POST /repos/{owner}/{repo}/sync_fork/{branch}` · Write access to repository

`forgejo.branches` → Repository → Syncs a fork branch with the base branch. Output: one result.

## repoSyncForkBranchInfo

`GET /repos/{owner}/{repo}/sync_fork/{branch}` · Read access to repository

`forgejo.branches` → Repository → Gets information about syncing a fork branch with the base branch. Output: one result.

## repoSyncForkDefault

`POST /repos/{owner}/{repo}/sync_fork` · Write access to repository

`forgejo.branches` → Repository → Syncs the default branch of a fork with the base branch. Output: one result.

## repoSyncForkDefaultInfo

`GET /repos/{owner}/{repo}/sync_fork` · Read access to repository

`forgejo.branches` → Repository → Gets information about syncing the fork default branch with the base branch. Output: one result.

## repoTestHook

`POST /repos/{owner}/{repo}/hooks/{id}/tests` · Write access to repository

`forgejo.access` → Repository → Test a push webhook. Output: one result.

Filters: `ref` (string).

## repoTrackedTimes

`GET /repos/{owner}/{repo}/times` · Read access to repository

`forgejo.activity` → Repository → List a repo's tracked times. Output: one item per entry.

Filters: `user` (string), `since` (string), `before` (string), `page` (integer), `limit` (integer).

## repoTransfer

`POST /repos/{owner}/{repo}/transfer` · Write access to repository

`forgejo.access` → Repository → Transfer a repo ownership. Output: one result.

## repoUnDismissPullReview

`POST /repos/{owner}/{repo}/pulls/{index}/reviews/{id}/undismissals` · Write access to repository

`forgejo.reviews` → Reviews → Cancel to dismiss a review for a pull request. Output: one result.

## repoUpdateAvatar

`POST /repos/{owner}/{repo}/avatar` · Write access to repository

`forgejo.projects` → Update a repository's avatar. Output: one result.

## repoUpdateBranch

`PATCH /repos/{owner}/{repo}/branches/{branch}` · Write access to repository

`forgejo.branches` → Branches → Update a branch. Output: one result.

## repoUpdateFile

`PUT /repos/{owner}/{repo}/contents/{filepath}` · Write access to repository

`forgejo.files` → Update a file in a repository. Output: one result.

## repoUpdatePullRequest

`POST /repos/{owner}/{repo}/pulls/{index}/update` · Write access to repository

`forgejo.pulls` → Merge PR's baseBranch into headBranch. Output: one result.

Filters: `style` (string).

## repoUpdateTopics

`PUT /repos/{owner}/{repo}/topics` · Write access to repository

`forgejo.activity` → Topics → Replace list of topics for a repository. Output: one result.

## repoValidateIssueConfig

`GET /repos/{owner}/{repo}/issue_config/validate` · Read access to repository

`forgejo.projects` → Returns the validation information for a issue config. Output: one result.

## teamSearch

`GET /orgs/{org}/teams/search` · Read access to organization

`forgejo.teams` → Search teams. Output: one item per entry.

Filters: `q` (string), `include_desc` (boolean), `page` (integer), `limit` (integer).

## topicSearch

`GET /topics/search` · Read access to repository

`forgejo.activity` → Topics → Search topics. Output: one item per entry.

Filters: `q` (string), `page` (integer), `limit` (integer).

## unlinkPackage

`POST /packages/{owner}/{type}/{name}/-/unlink` · Write access to package

`forgejo.packages` → Unlink a package from a repository. Output: one result.

## unlockIssue

`DELETE /repos/{owner}/{repo}/issues/{index}/lock` · Write access to issue

`forgejo.issues` → Issue → Unlock an issue. Output: one result.

## unpinIssue

`DELETE /repos/{owner}/{repo}/issues/{index}/pin` · Write access to issue

`forgejo.issues` → Issue → Unpin an Issue. Output: one result.

## updateOrgSecret

`PUT /orgs/{org}/actions/secrets/{secretname}` · Write access to organization · dedicated Forgejo API connection · protected-forgejo-v2 + protected-input

`forgejo.scopedsecrets` → updateOrgSecret. Output: one public receipt.

## updateOrgVariable

`PUT /orgs/{org}/actions/variables/{variablename}` · Write access to organization

`forgejo.variables` → Organization → Update variable in organization. Output: one result.

## updateRepoSecret

`PUT /repos/{owner}/{repo}/actions/secrets/{secretname}` · Write access to repository

`forgejo.secret` → Set repository secret. Output: one public receipt.

## updateRepoVariable

`PUT /repos/{owner}/{repo}/actions/variables/{variablename}` · Write access to repository

`forgejo.variables` → Repository → Update a repo-level variable. Output: one result.

## updateUserSecret

`PUT /user/actions/secrets/{secretname}` · Write access to user · dedicated Forgejo API connection · protected-forgejo-v2 + protected-input

`forgejo.scopedsecrets` → updateUserSecret. Output: one public receipt.

## updateUserSettings

`PATCH /user/settings` · Write access to user

`forgejo.profile` → People → Update settings in current user's account. Output: one result.

## updateUserVariable

`PUT /user/actions/variables/{variablename}` · Write access to user

`forgejo.variables` → Account → Update a user-level variable which is created by current doer. Output: one result.

## userAddEmail

`POST /user/emails` · Write access to user

`forgejo.identity` → People → Add an email addresses to the current user's account. Output: one item per entry.

## userBlockUser

`PUT /user/block/{username}` · Write access to user

`forgejo.profile` → People → Blocks a user from the doer. Output: one result.

## userCheckFollowing

`GET /users/{username}/following/{target}` · Read access to user

`forgejo.people` → People → Check if one user is following another user. Output: one boolean value.

## userCheckQuota

`GET /user/quota/check` · Read access to user

`forgejo.profile` → Quotas → Check if the authenticated user is over quota for a given subject. Output: one result.

Filters: `subject` (string).

## userCreateHook

`POST /user/hooks` · Write access to user · dedicated Forgejo API connection · protected-forgejo-v2 + protected-input

`forgejo.webhooks` → userCreateHook. Output: one public receipt.

## userCreateOAuth2Application

`POST /user/applications/oauth2` · Write access to user · dedicated Forgejo API connection · protected-forgejo-v2 + protected-capture

`forgejo.oauthclient` → userCreateOAuth2Application. Output: one public receipt.

## userCreateToken

`POST /users/{username}/tokens` · Write access to user

`forgejo.token` → Create access token. Output: one public receipt.

## userCurrentActivityPubFollow

`POST /user/activitypub/follow` · Write access to user

`forgejo.profile` → People → Follow a remote activitypub account. Output: one result.

## userCurrentCheckFollowing

`GET /user/following/{username}` · Read access to user

`forgejo.profile` → People → Check whether a user is followed by the authenticated user. Output: one boolean value.

## userCurrentCheckStarring

`GET /user/starred/{owner}/{repo}` · Read access to user

`forgejo.profile` → People → Whether the authenticated is starring the repo. Output: one boolean value.

## userCurrentCheckSubscription

`GET /repos/{owner}/{repo}/subscription` · Read access to repository

`forgejo.projects` → Check if the current user is watching a repo. Output: one result.

## userCurrentDeleteFollow

`DELETE /user/following/{username}` · Write access to user

`forgejo.profile` → People → Unfollow a user. Output: one result.

## userCurrentDeleteGPGKey

`DELETE /user/gpg_keys/{id}` · Write access to user

`forgejo.identity` → People → Remove a GPG public key from current user's account. Output: one result.

## userCurrentDeleteKey

`DELETE /user/keys/{id}` · Write access to user

`forgejo.identity` → Keys → Delete a public key. Output: one result.

## userCurrentDeleteStar

`DELETE /user/starred/{owner}/{repo}` · Write access to user

`forgejo.profile` → People → Unstar the given repo. Output: one result.

## userCurrentDeleteSubscription

`DELETE /repos/{owner}/{repo}/subscription` · Write access to repository

`forgejo.projects` → Unwatch a repo. Output: one result.

## userCurrentGetGPGKey

`GET /user/gpg_keys/{id}` · Read access to user

`forgejo.identity` → People → Get a GPG key. Output: one result.

## userCurrentGetKey

`GET /user/keys/{id}` · Read access to user

`forgejo.identity` → Keys → Get a public key. Output: one result.

## userCurrentListFollowers

`GET /user/followers` · Read access to user

`forgejo.profile` → People → List the authenticated user's followers. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## userCurrentListFollowing

`GET /user/following` · Read access to user

`forgejo.profile` → People → List the users that the authenticated user is following. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## userCurrentListGPGKeys

`GET /user/gpg_keys` · Read access to user

`forgejo.identity` → People → List the authenticated user's GPG keys. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## userCurrentListKeys

`GET /user/keys` · Read access to user

`forgejo.identity` → Keys → List the authenticated user's public keys. Output: one item per entry.

Filters: `fingerprint` (string), `page` (integer), `limit` (integer).

## userCurrentListRepos

`GET /user/repos` · Read access to user

`forgejo.repository` → Repositories → List my repositories. Output: one item per entry.

Filters: `page` (integer), `limit` (integer), `order_by` (string).

## userCurrentListStarred

`GET /user/starred` · Read access to user

`forgejo.profile` → People → The repos that the authenticated user has starred. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## userCurrentListSubscriptions

`GET /user/subscriptions` · Read access to user

`forgejo.profile` → People → List repositories watched by the authenticated user. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## userCurrentPostGPGKey

`POST /user/gpg_keys` · Write access to user

`forgejo.identity` → People → Add a GPG public key to current user's account. Output: one result.

## userCurrentPostKey

`POST /user/keys` · Write access to user

`forgejo.identity` → Keys → Create a public key. Output: one result.

## userCurrentPutFollow

`PUT /user/following/{username}` · Write access to user

`forgejo.profile` → People → Follow a user. Output: one result.

## userCurrentPutStar

`PUT /user/starred/{owner}/{repo}` · Write access to user

`forgejo.profile` → People → Star the given repo. Output: one result.

## userCurrentPutSubscription

`PUT /repos/{owner}/{repo}/subscription` · Write access to repository

`forgejo.projects` → Watch a repo. Output: one result.

## userCurrentTrackedTimes

`GET /user/times` · Read access to user

`forgejo.profile` → People → List the current user's tracked times. Output: one item per entry.

Filters: `page` (integer), `limit` (integer), `since` (string), `before` (string).

## userDeleteAccessToken

`DELETE /users/{username}/tokens/{token}` · Use an origin-bound HTTP Basic account for the named user. Enter the numeric token ID only. Verify instance two-factor requirements before revoking.

`forgejo.revocation` → Revoke access token by ID. Output: one result.

## userDeleteAvatar

`DELETE /user/avatar` · Write access to user

`forgejo.profile` → People → Delete avatar of the current user. It will be replaced by a default one. Output: one result.

## userDeleteEmail

`DELETE /user/emails` · Write access to user

`forgejo.identity` → People → Delete email addresses from the current user's account. Output: one result.

## userDeleteHook

`DELETE /user/hooks/{id}` · Write access to user

`forgejo.profile` → People → Delete a hook. Output: one result.

## userDeleteOAuth2Application

`DELETE /user/applications/oauth2/{id}` · Write access to user

`forgejo.identity` → People → Delete an OAuth2 application. Output: one result.

## userEditHook

`PATCH /user/hooks/{id}` · Write access to user · dedicated Forgejo API connection · protected-forgejo-v2 + protected-input

`forgejo.webhooks` → userEditHook. Output: one public receipt.

## userGet

`GET /users/{username}` · Read access to user

`forgejo.people` → People → Get a user. Output: one result.

## userGetCurrent

`GET /user` · Read access to user

`forgejo.repository` → Account → Get current user. Output: one result.

## userGetHeatmapData

`GET /users/{username}/heatmap` · Read access to user

`forgejo.people` → People → Get a user's heatmap. Output: one item per entry.

## userGetHook

`GET /user/hooks/{id}` · Read access to user · dedicated Forgejo API connection · protected-forgejo-v2 + protected-read

`forgejo.hookinfo` → userGetHook. Output: approved metadata only, one item per record.

## userGetOAuth2Application

`GET /user/applications/oauth2/{id}` · Read access to user

`forgejo.identity` → People → Get an OAuth2 application. Output: one result.

## userGetOAuth2Applications

`GET /user/applications/oauth2` · Read access to user

`forgejo.identity` → People → List the authenticated user's oauth2 applications. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## userGetQuota

`GET /user/quota` · Read access to user

`forgejo.profile` → Quotas → Get quota information for the authenticated user. Output: one result.

## userGetRunnerRegistrationToken

`GET /user/actions/runners/registration-token` · Read access to user · dedicated Forgejo API connection · protected-forgejo-v2 + protected-capture

Deprecated. See [registerUserRunner](#registeruserrunner).

`forgejo.registration` → userGetRunnerRegistrationToken (deprecated). Output: one public receipt.

## userGetStopWatches

`GET /user/stopwatches` · Read access to user

`forgejo.profile` → People → Get list of all existing stopwatches. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## userGetTokens

`GET /users/{username}/tokens` · Read access to user · dedicated HTTP Basic connection · protected-forgejo-v2 + protected-read

`forgejo.tokens` → userGetTokens. Output: approved metadata only, one item per record.

Filters: `page` (integer), `limit` (integer).

## userListActionsSecrets

`GET /user/actions/secrets` · Read access to user

`forgejo.variables` → Account → List actions secrets of the current user. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## userListActivityFeeds

`GET /users/{username}/activities/feeds` · Read access to user

`forgejo.people` → People → List a user's activity feeds. Output: one item per entry.

Filters: `only-performed-by` (boolean), `date` (string), `page` (integer), `limit` (integer).

## userListBlockedUsers

`GET /user/list_blocked` · Read access to user

`forgejo.profile` → People → List the authenticated user's blocked users. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## userListEmails

`GET /user/emails` · Read access to user

`forgejo.identity` → People → List all email addresses of the current user. Output: one item per entry.

## userListFollowers

`GET /users/{username}/followers` · Read access to user

`forgejo.people` → People → List the given user's followers. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## userListFollowing

`GET /users/{username}/following` · Read access to user

`forgejo.people` → People → List the users that the given user is following. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## userListGPGKeys

`GET /users/{username}/gpg_keys` · Read access to user

`forgejo.people` → People → List the given user's GPG keys. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## userListHooks

`GET /user/hooks` · Read access to user · dedicated Forgejo API connection · protected-forgejo-v2 + protected-read

`forgejo.hookinfo` → userListHooks. Output: approved metadata only, one item per record.

Filters: `page` (integer), `limit` (integer).

## userListKeys

`GET /users/{username}/keys` · Read access to user

`forgejo.people` → Keys → List the given user's public keys. Output: one item per entry.

Filters: `fingerprint` (string), `page` (integer), `limit` (integer).

## userListQuotaArtifacts

`GET /user/quota/artifacts` · Read access to user

`forgejo.profile` → Quotas → List the artifacts affecting the authenticated user's quota. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## userListQuotaAttachments

`GET /user/quota/attachments` · Read access to user

`forgejo.profile` → Quotas → List the attachments affecting the authenticated user's quota. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## userListQuotaPackages

`GET /user/quota/packages` · Read access to user

`forgejo.profile` → Quotas → List the packages affecting the authenticated user's quota. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## userListRepos

`GET /users/{username}/repos` · Read access to user

`forgejo.people` → People → List the repos owned by the given user. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## userListStarred

`GET /users/{username}/starred` · Read access to user

`forgejo.people` → People → The repos that the given user has starred. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## userListSubscriptions

`GET /users/{username}/subscriptions` · Read access to user

`forgejo.people` → People → List the repositories watched by a user. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## userListTeams

`GET /user/teams` · Read access to user

`forgejo.people` → Teams → List all the teams a user belongs to. Output: one item per entry.

Filters: `page` (integer), `limit` (integer).

## userSearch

`GET /users/search` · Read access to user

`forgejo.people` → People → Search users. Output: one item per entry.

Filters: `q` (string), `uid` (integer), `sort` (string), `page` (integer), `limit` (integer).

## userSearchRunJobs

`GET /user/actions/runners/jobs` · Read access to user

`forgejo.runners` → Account → Search for user's action jobs according filter conditions. Output: one item per entry.

Filters: `labels` (string).

## userTrackedTimes

`GET /repos/{owner}/{repo}/times/{user}` · Read access to repository

Deprecated. See [repoTrackedTimes](#repotrackedtimes).

`forgejo.activity` → Repository → List a user's tracked times in a repo (deprecated). Output: one item per entry.

## userUnblockUser

`PUT /user/unblock/{username}` · Write access to user

`forgejo.profile` → People → Unblocks a user from the doer. Output: one result.

## userUpdateAvatar

`POST /user/avatar` · Write access to user

`forgejo.profile` → People → Update avatar of the current user. Output: one result.

## userUpdateOAuth2Application

`PATCH /user/applications/oauth2/{id}` · Write access to user · dedicated Forgejo API connection · protected-forgejo-v2 + protected-capture

`forgejo.oauthclient` → userUpdateOAuth2Application. Output: one public receipt.

## userVerifyGPGKey

`POST /user/gpg_key_verify` · Write access to user · dedicated Forgejo API connection · protected-forgejo-v2 + protected-input + protected-consume · matching sealed challenge

`forgejo.proof` → userVerifyGPGKey. Output: one public receipt.
