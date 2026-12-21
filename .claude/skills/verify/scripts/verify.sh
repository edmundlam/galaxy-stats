#!/usr/bin/env bash
# Verification helper for galaxy-stats. Run from anywhere inside the repo.
#   verify.sh serve                 start a local static server for docs/ (PORT, default 8765)
#   verify.sh doctor local|live     read-only health check of the instance about to be checked
#   verify.sh check local|live [URL_PATH...]
#                                   fetch pages, save them as evidence, compare each byte-for-byte
#                                   with its source (local: working tree, live: origin/staging)
#   verify.sh stop                  stop the server this script started on PORT
# Evidence: $REPO/context/verify/<run-id>/ (git-ignored; never removed by stop).
set -euo pipefail

REPO=$(git rev-parse --show-toplevel)
PORT=${PORT:-8765}
LIVE=https://www.galaxy-stats.com
STATE_DIR=${TMPDIR:-/tmp}/galaxy-stats-verify
PIDFILE=$STATE_DIR/$PORT.pid
RUN_ID=${RUN_ID:-$(date +%Y%m%d-%H%M%S)}
EVIDENCE=$REPO/context/verify/$RUN_ID

latest_event() { ls "$REPO/docs/reports" | sort | tail -1; }

default_paths() {
  local eid; eid=$(latest_event)
  echo "/ /about.html /reports/$eid/ /captains/ /leaderboard/ /sitemap.xml /robots.txt"
}

base_url() { [[ $1 == live ]] && echo "$LIVE" || echo "http://127.0.0.1:$PORT"; }

# URL path -> file path under docs/
doc_path() { local p=${1#/}; [[ -z $p || $p == */ ]] && p="${p}index.html"; echo "docs/$p"; }

fail() { echo "✗ $*" >&2; exit 1; }

cmd_serve() {
  mkdir -p "$STATE_DIR"
  if [[ -f $PIDFILE ]] && kill -0 "$(cat "$PIDFILE")" 2>/dev/null; then
    fail "server already running on $PORT (pid $(cat "$PIDFILE")); run stop first or pick another PORT"
  fi
  if lsof -nP -iTCP:"$PORT" -sTCP:LISTEN >/dev/null 2>&1; then
    fail "port $PORT is owned by another process; pick another PORT"
  fi
  python3 -m http.server "$PORT" --bind 127.0.0.1 -d "$REPO/docs" >"$STATE_DIR/$PORT.log" 2>&1 &
  echo $! >"$PIDFILE"
  for _ in $(seq 1 50); do
    [[ $(curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:$PORT/index.html") == 200 ]] && {
      echo "✓ serving $REPO/docs at http://127.0.0.1:$PORT (pid $(cat "$PIDFILE"))"; return; }
    sleep 0.1
  done
  fail "server did not answer; see $STATE_DIR/$PORT.log"
}

cmd_stop() {
  [[ -f $PIDFILE ]] || { echo "nothing to stop on $PORT"; return; }
  kill "$(cat "$PIDFILE")" 2>/dev/null || true
  rm -f "$PIDFILE"
  echo "✓ stopped server on $PORT (evidence kept under $REPO/context/verify/)"
}

cmd_doctor() {
  case ${1:-} in
    local)
      [[ -f $PIDFILE ]] && kill -0 "$(cat "$PIDFILE")" 2>/dev/null || fail "no server started by this script on $PORT; run serve"
      local owner; owner=$(lsof -nP -t -iTCP:"$PORT" -sTCP:LISTEN | head -1)
      [[ $owner == "$(cat "$PIDFILE")" ]] || fail "port $PORT is owned by pid $owner, not our pid $(cat "$PIDFILE")"
      cmp -s <(curl -s "http://127.0.0.1:$PORT/index.html") "$REPO/docs/index.html" \
        || fail "served index.html differs from this checkout's docs/index.html"
      echo "✓ local: pid $owner serves this checkout's docs/ on $PORT"
      ;;
    live)
      git -C "$REPO" fetch -q origin staging
      local sha run; sha=$(git -C "$REPO" rev-parse origin/staging)
      run=$(gh run list --workflow pages-build-deployment --branch staging --limit 1 \
        --json headSha,status,conclusion,createdAt,databaseId \
        -q '.[0] | "\(.headSha) \(.status) \(.conclusion) \(.createdAt) \(.databaseId)"')
      read -r run_sha status conclusion created id <<<"$run"
      echo "  origin/staging: $sha"
      echo "  latest pages run $id: $run_sha $status/$conclusion at $created"
      [[ $run_sha == "$sha" ]] || fail "latest Pages run is not for origin/staging HEAD (push staging, or wait for the run to appear)"
      [[ $status == completed ]] || fail "Pages run $id is still $status; wait: gh run watch $id"
      [[ $conclusion == success ]] || fail "Pages run $id concluded $conclusion; see: gh run view $id --log-failed"
      echo "✓ live: origin/staging HEAD is deployed by Pages run $id"
      ;;
    *) fail "usage: doctor local|live" ;;
  esac
}

cmd_check() {
  local target=${1:-}; shift || true
  [[ $target == local || $target == live ]] || fail "usage: check local|live [URL_PATH...]"
  local base; base=$(base_url "$target")
  local paths=("$@"); [[ ${#paths[@]} -gt 0 ]] || read -ra paths <<<"$(default_paths)"
  mkdir -p "$EVIDENCE/$target"
  local summary=$EVIDENCE/$target/summary.txt failures=0
  echo "target=$target base=$base run=$RUN_ID paths=${paths[*]}" >>"$summary"
  [[ $target == live ]] && echo "origin/staging=$(git -C "$REPO" rev-parse origin/staging)" >>"$summary"
  for path in "${paths[@]}"; do
    local file out code expected verdict
    file=$(doc_path "$path")
    out=$EVIDENCE/$target/$(echo "${file#docs/}" | tr / _)
    code=$(curl -s -o "$out" -w '%{http_code}' "$base$path")
    if [[ $target == live ]]; then
      expected=$(git -C "$REPO" show "origin/staging:$file" 2>/dev/null | shasum | cut -d' ' -f1)
    else
      expected=$(shasum <"$REPO/$file" 2>/dev/null | cut -d' ' -f1)
    fi
    if [[ $code != 200 ]]; then verdict="FAIL http $code"
    elif [[ $(shasum <"$out" | cut -d' ' -f1) != "$expected" ]]; then verdict="FAIL content differs from $file"
    else verdict=ok; fi
    [[ $verdict == ok ]] || failures=$((failures + 1))
    printf '%-28s %s\n' "$path" "$verdict" | tee -a "$summary"
  done
  echo "evidence: $EVIDENCE/$target"
  [[ $failures == 0 ]] || fail "$failures page(s) failed"
  echo "✓ all ${#paths[@]} pages match"
}

case ${1:-} in
  serve) cmd_serve ;;
  stop) cmd_stop ;;
  doctor) shift; cmd_doctor "$@" ;;
  check) shift; cmd_check "$@" ;;
  *) sed -n '2,10p' "$0"; exit 2 ;;
esac
