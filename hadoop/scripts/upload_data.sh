#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -ne 2 ]; then
    echo "Usage: $0 <local_file_or_dir> <hdfs_dest_dir>" >&2
    exit 1
fi

LOCAL_PATH="$1"
HDFS_DEST="${2%/}"

if [ ! -e "$LOCAL_PATH" ]; then
    echo "Error: Local path does not exist: $LOCAL_PATH" >&2
    exit 1
fi

if [ -z "$HDFS_DEST" ] || [[ "$HDFS_DEST" != /* ]]; then
    echo "Error: HDFS destination directory must start with '/': $HDFS_DEST" >&2
    exit 1
fi

TARGET_NAME="$(basename "$LOCAL_PATH")"
HDFS_TARGET="$HDFS_DEST/$TARGET_NAME"

# Prevent accidental overwriting of existing data on HDFS
if hdfs dfs -test -e "$HDFS_TARGET" 2>/dev/null; then
    echo "Error: Target already exists on HDFS (refusing to overwrite): $HDFS_TARGET" >&2
    exit 1
fi

hdfs dfs -mkdir -p "$HDFS_DEST"
hdfs dfs -put "$LOCAL_PATH" "$HDFS_DEST/"
echo "Uploaded $LOCAL_PATH to $HDFS_TARGET"
