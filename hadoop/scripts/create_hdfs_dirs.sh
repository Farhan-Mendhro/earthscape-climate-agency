#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -gt 1 ]; then
    echo "Usage: $0 [hdfs_root_dir]" >&2
    exit 1
fi

HDFS_ROOT="${1:-/user/earthscape}"
HDFS_ROOT="${HDFS_ROOT%/}"

if [ -z "$HDFS_ROOT" ] || [[ "$HDFS_ROOT" != /* ]]; then
    echo "Error: HDFS root path must be an absolute path starting with '/': $HDFS_ROOT" >&2
    exit 1
fi

hdfs dfs -mkdir -p \
    "$HDFS_ROOT/raw" \
    "$HDFS_ROOT/normalized" \
    "$HDFS_ROOT/clean" \
    "$HDFS_ROOT/summaries" \
    "$HDFS_ROOT/anomalies" \
    "$HDFS_ROOT/correlations"

echo "Created HDFS directories under $HDFS_ROOT"
