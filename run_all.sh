#!/usr/bin/env bash
# ./run_all.sh [--limit N] [--models cheap strong]  (resumable; caches in results/)
set -euo pipefail; cd "$(dirname "$0")"
LABEL=full; ARGS=()
while (($#)); do case "$1" in --limit) ARGS+=(--limit "$2"); LABEL=smoke; shift 2;; --models) shift; M=(); while (($#)) && [[ $1 != --* ]]; do M+=("$1"); shift; done; ARGS+=(--models "${M[@]}");; *) echo "bad arg $1"; exit 2;; esac; done
python3 run.py --label "$LABEL" "${ARGS[@]}"
python3 analyze.py --label "$LABEL"
