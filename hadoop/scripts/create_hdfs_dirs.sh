#!/usr/bin/env bash
set -euo pipefail

HDFS_ROOT="${1:-/user/earthscape}"

hdfs dfs -mkdir -p \
    "$HDFS_ROOT/raw" \
    "$HDFS_ROOT/clean" \
    "$HDFS_ROOT/summaries" \
    "$HDFS_ROOT/anomalies" \
    "$HDFS_ROOT/correlations"

echo "Created HDFS directories under $HDFS_ROOT"
