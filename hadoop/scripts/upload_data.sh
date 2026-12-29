#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -ne 2 ]; then
    echo "Usage: $0 <local_file_or_dir> <hdfs_dest_dir>" >&2
    exit 1
fi

LOCAL_PATH="$1"
HDFS_DEST="$2"

if [ ! -e "$LOCAL_PATH" ]; then
    echo "Error: Local path does not exist: $LOCAL_PATH" >&2
    exit 1
fi

hdfs dfs -mkdir -p "$HDFS_DEST"
hdfs dfs -put -f "$LOCAL_PATH" "$HDFS_DEST/"
echo "Uploaded $LOCAL_PATH to $HDFS_DEST"
