#!/usr/bin/env bash
set -euo pipefail

OVERWRITE=0
ARGS=()
for arg in "$@"; do
    if [ "$arg" = "--overwrite" ]; then
        OVERWRITE=1
    else
        ARGS+=("$arg")
    fi
done

if [ "${#ARGS[@]}" -ne 2 ]; then
    echo "Usage: $0 <hdfs_output_path> <local_dest_path> [--overwrite]" >&2
    exit 1
fi

HDFS_PATH="${ARGS[0]%/}"
LOCAL_DEST="${ARGS[1]}"

if [ -z "$HDFS_PATH" ] || [[ "$HDFS_PATH" != /* ]]; then
    echo "Error: HDFS output path must start with '/': $HDFS_PATH" >&2
    exit 1
fi

if ! hdfs dfs -test -e "$HDFS_PATH" 2>/dev/null; then
    echo "Error: HDFS path does not exist: $HDFS_PATH" >&2
    exit 1
fi

if [ -e "$LOCAL_DEST" ] && [ "$OVERWRITE" -ne 1 ]; then
    echo "Error: Local destination already exists (use --overwrite): $LOCAL_DEST" >&2
    exit 1
fi

mkdir -p "$(dirname "$LOCAL_DEST")"
TMP_DEST="${LOCAL_DEST}.tmp.$$"
trap 'rm -rf "$TMP_DEST"' EXIT

# Merge Hadoop part-* files when downloading to a single output file (.csv/.tsv/.txt)
case "$LOCAL_DEST" in
    *.csv|*.tsv|*.txt)
        hdfs dfs -getmerge "$HDFS_PATH" "$TMP_DEST"
        ;;
    *)
        hdfs dfs -get "$HDFS_PATH" "$TMP_DEST"
        ;;
esac

if [ -e "$LOCAL_DEST" ]; then
    rm -rf "$LOCAL_DEST"
fi

mv "$TMP_DEST" "$LOCAL_DEST"
trap - EXIT
echo "Retrieved $HDFS_PATH to $LOCAL_DEST"
