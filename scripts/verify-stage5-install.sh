#!/usr/bin/env bash
# Build and verify the candidate using only a disposable project and database.
set -euo pipefail
umask 077
root=$(git rev-parse --show-toplevel)
artifacts=$(realpath -m "${1:?Pass a directory for the acceptance artifacts}")
mkdir -p "$artifacts"
scratch=$(mktemp -d)
suffix=$(python3 -c 'from uuid import uuid4; print(uuid4().hex[:12])')
project="thinkfirst-s5-$suffix"
archive=ThinkFirst_Lab_Stage5_Candidate.zip
bundle=ThinkFirst_Lab_Stage5_History.bundle
source="$scratch/thinkfirst-lab"
compose_started=
compose=(docker compose --project-name "$project" --project-directory "$source" --file "$source/docker-compose.yml" --env-file "$scratch/test.env")

cleanup() {
    if [[ -n "$compose_started" ]]; then
        "${compose[@]}" down --volumes --remove-orphans || true
    fi
    rm -rf -- "$scratch"
}
trap cleanup EXIT

revision=$(git rev-parse HEAD)
git archive --prefix=thinkfirst-lab/ --format=zip --output="$artifacts/$archive" "$revision"
git bundle create "$artifacts/$bundle" HEAD
git bundle verify "$artifacts/$bundle"
git init --quiet "$scratch/restored"
git -C "$scratch/restored" fetch --quiet "$artifacts/$bundle" HEAD
test "$(git -C "$scratch/restored" rev-parse FETCH_HEAD)" = "$revision"
git -C "$scratch/restored" archive --prefix=thinkfirst-lab/ --format=zip --output="$scratch/restored.zip" FETCH_HEAD
cmp "$scratch/restored.zip" "$artifacts/$archive"
(
    cd "$artifacts"
    sha256sum "$archive" "$bundle" > SHA256SUMS
    sha256sum --check SHA256SUMS
)
unzip -q "$artifacts/$archive" -d "$scratch"
test ! -e "$source/.env"
test ! -e "$source/.data"
printf '%s\n' "$revision" > "$artifacts/revision.txt"

export THINKFIRST_WEB_PORT=0 THINKFIRST_BIND_ADDRESS=127.0.0.1
export THINKFIRST_CLASS_ID=local THINKFIRST_TUTOR_AI_ENABLED=0 THINKFIRST_TUTOR_AI_KEY=
export THINKFIRST_RUNNER_PROFILE=cgroup THINKFIRST_SANDBOX_IMAGE="thinkfirst-sandbox:stage5-$suffix"
export THINKFIRST_RUNNER_TOKEN="$(openssl rand -hex 32)"
export THINKFIRST_TEACHER_KEY="$(openssl rand -hex 32)"
cat > "$scratch/test.env" <<EOF
THINKFIRST_RUNNER_TOKEN=$THINKFIRST_RUNNER_TOKEN
THINKFIRST_TEACHER_KEY=$THINKFIRST_TEACHER_KEY
THINKFIRST_TUTOR_AI_ENABLED=0
THINKFIRST_WEB_PORT=0
EOF
env_checksum=$(sha256sum "$scratch/test.env")

docker compose version
"${compose[@]}" build sandbox
compose_started=yes
"${compose[@]}" up -d --build --wait --wait-timeout 180
"${compose[@]}" ps
volume="$project"_learning
volume_id=$(docker volume inspect --format '{{.Name}}|{{.CreatedAt}}' "$volume")
address=$("${compose[@]}" port web 8080)
[[ "$address" =~ ^127\.0\.0\.1:[0-9]+$ && ! "$address" =~ :300[034]$ ]]
python3 "$root/scripts/stage5-smoke.py" "http://$address" "$source" "$scratch/learners.json" "$artifacts/install-report.json"
"${compose[@]}" stop
"${compose[@]}" up -d --wait --wait-timeout 120
test "$env_checksum" = "$(sha256sum "$scratch/test.env")"
test "$volume_id" = "$(docker volume inspect --format '{{.Name}}|{{.CreatedAt}}' "$volume")"
address=$("${compose[@]}" port web 8080)
[[ "$address" =~ ^127\.0\.0\.1:[0-9]+$ && ! "$address" =~ :300[034]$ ]]
python3 "$root/scripts/stage5-smoke.py" "http://$address" "$source" "$scratch/learners.json" "$artifacts/install-report.json" --after-restart
"${compose[@]}" exec -T api .venv/bin/python -c 'import os, sqlite3; db = sqlite3.connect("file:" + os.environ["THINKFIRST_DATABASE"] + "?mode=ro", uri=True); assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]; assert not db.execute("PRAGMA foreign_key_check").fetchall(); print("Compose SQLite integrity and foreign keys verified")'
