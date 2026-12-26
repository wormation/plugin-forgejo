#!/usr/bin/env bash
# Prepare the test services: accounts, tokens and sample data.
# Tokens are written to bench/.state. Run it once after "bench.py up".
set -euo pipefail
cd "$(dirname "$0")"
umask 077

request() { # service, path, curl arguments
  local host=$1.bench.test path=$2; shift 2
  local port=${BENCH_TLS_PORT:-18443}
  curl -s --cacert .state/tls/ca.crt --resolve "$host:$port:127.0.0.1" "$@" "https://$host:$port$path"
}
until_ok() { # seconds, command
  local end=$((SECONDS + $1)); shift
  until "$@" >/dev/null 2>&1; do ((SECONDS < end)) || { echo "Not ready: $*" >&2; return 1; }; sleep 2; done
}

forgejo() {
  local service
  for service in peer legacy; do
    until_ok 120 request "$service" /api/v1/version -f
    docker exec -u git "forgejo-plugin-bench-$service-1" forgejo admin user create --username bea \
      --email bea@example.org --admin --random-password --must-change-password=false >/dev/null
    local scopes=read:user,read:activitypub
    if [[ $service == peer ]]; then scopes=write:user,write:repository; fi
    docker exec -u git "forgejo-plugin-bench-$service-1" forgejo admin user generate-access-token \
      --username bea --raw --token-name bench --scopes "$scopes" > ".state/fj-$service"
  done
  until_ok 120 request forgejo /api/v1/version -f
  admin() { docker exec -u git forgejo-plugin-bench-forgejo-1 forgejo admin user "$@"; }
  admin create --username ada --email ada@example.org --admin --random-password --must-change-password=false >/dev/null
  for member in bea carol temporary; do
    admin create --username "$member" --email "$member@example.org" --random-password --must-change-password=false >/dev/null
  done
  token() { admin generate-access-token --username ada --raw --token-name "$1" --scopes "$2" > ".state/fj-$1"; }
  token seed write:organization,write:repository,write:issue,read:user,write:package
  token work read:organization,write:repository,write:issue,read:user,read:package
  token read read:user
  token admin read:admin,read:user
  token extra read:activitypub,read:notification,read:user
  token manage write:admin,read:user
  token flags write:admin,write:repository,read:user
  admin generate-access-token --username bea --raw --token-name reviewer --scopes write:user,write:repository,write:issue > .state/fj-reviewer
  token account write:user,write:organization,write:activitypub,write:notification,write:package,write:repository,write:issue
  post() {
    request forgejo "/api/v1/$1" -fS -H @- -H 'Content-Type: application/json' --data "$2" \
      <<< "Authorization: token $(cat .state/fj-seed)" >/dev/null
  }
  post orgs '{"username":"team"}'
  for repo in tools site; do
    post orgs/team/repos "{\"name\":\"$repo\",\"auto_init\":true,\"default_branch\":\"main\"}"
  done
  post repos/team/tools/labels '{"name":"design","color":"#009966"}'
  # Offset database IDs from repository-local issue numbers.
  post repos/team/site/issues '{"title":"Separate project"}'
  post repos/team/tools/issues '{"title":"Update the installation guide"}'
  post repos/team/tools/issues '{"title":"Add a dark theme"}'
  post repos/team/tools/releases '{"tag_name":"v1.0","name":"First release","target_commitish":"main"}'
  post repos/team/tools/contents/src/guide.md '{"content":"IyBHZXR0aW5nIHN0YXJ0ZWQK","message":"Add guide","branch":"main","new_branch":"feature/a"}'
  post repos/team/tools/pulls '{"base":"main","head":"feature/a","title":"Add guide"}'
  post repos/team/tools/wiki/new '{"title":"Home","content_base64":"SGVsbG8K","message":"Start wiki"}'
  post repos/team/tools/contents/.editorconfig '{"content":"cm9vdCA9IHRydWUKClsqXQppbmRlbnRfc3R5bGUgPSBzcGFjZQo=","message":"Editor defaults"}'
  post repos/team/tools/issues/1/comments '{"body":"First comment"}'
  post repos/team/tools/milestones '{"title":"Launch"}'
  post orgs/team/labels '{"name":"shared","color":"#007799"}'
  request forgejo /api/packages/ada/generic/manual/1.0.0/readme.txt -fS -X PUT -H @- -H 'Content-Type: application/octet-stream' --data-binary 'Guide' \
    <<< "Authorization: token $(cat .state/fj-seed)" >/dev/null || return 1
  request peer /api/v1/user/repos -fS -H @- -H 'Content-Type: application/json' \
    --data '{"name":"upstream","auto_init":true,"default_branch":"main"}' \
    <<< "Authorization: token $(cat .state/fj-peer)" >/dev/null
}

forgejo
