#!/usr/bin/env bash
# Extra pro-edit downloaders (BiBi Dec 9, same setup as Skywalker's 3 downloaders).
# The cron downloader (box/fetch_sources.sh, --start-at 0) stays the main one: queue, release cleanup, songs,
# heartbeat. This script runs downloader 1 and 2 in a loop, each with its own work dir and a different starting
# genre/candidate (--start-at N). All of them share one claim register (pipeline_lib/clip_claims.py, dir
# CLIP_SHARED_DIR) so no video or scene is ever fetched twice; the manifest upload is locked.
#   bash box/extra_fetchers.sh start | stop | status
set -u
. "$(dirname "$0")/common.sh"
N_EXTRA="${N_EXTRA:-2}"
PAUSE_S="${EXTRA_FETCH_PAUSE_S:-900}"
cmd="${1:-start}"
pidf() { echo "$RUN/extra_fetcher_$1.pid"; }
case "$cmd" in
  start)
    for n in $(seq 1 "$N_EXTRA"); do
      p="$(pidf "$n")"
      if [ -f "$p" ] && kill -0 "$(cat "$p")" 2>/dev/null; then echo "downloader $n already running"; continue; fi
      d="$RUN/extra_$n"; mkdir -p "$d"
      nohup bash -c "cd '$REPO_DIR'; while true; do
          git -c credential.helper= -c credential.helper='!gh auth git-credential' -c http.version=HTTP/1.1 pull -q --ff-only origin main >/dev/null 2>&1 || true
          timeout 170m nice -n 12 python3 box_fetch.py cycle --no-gemini --start-at $n --dir '$d' >> '$d/fetch.log' 2>&1
          sleep $PAUSE_S
        done" >/dev/null 2>&1 &
      echo $! > "$p"; echo "downloader $n started (pid $!)"
    done ;;
  stop)
    for n in $(seq 1 "$N_EXTRA"); do p="$(pidf "$n")"; [ -f "$p" ] && kill "$(cat "$p")" 2>/dev/null; rm -f "$p"; done ;;
  status)
    for n in $(seq 1 "$N_EXTRA"); do p="$(pidf "$n")"
      if [ -f "$p" ] && kill -0 "$(cat "$p")" 2>/dev/null; then echo "downloader $n: running"; else echo "downloader $n: off"; fi
    done ;;
  *) echo "usage: $0 start|stop|status"; exit 2 ;;
esac
