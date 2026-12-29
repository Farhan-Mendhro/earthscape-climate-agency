#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -ne 3 ]; then
    echo "Usage: $0 <cleaning|summaries|anomalies|correlations> <hdfs_input_path> <hdfs_output_path>" >&2
    exit 1
fi

JOB_NAME="$1"
INPUT_PATH="$2"
OUTPUT_PATH="$3"

if [ -z "$INPUT_PATH" ] || [[ "$INPUT_PATH" != /* ]]; then
    echo "Error: HDFS input path must start with '/': $INPUT_PATH" >&2
    exit 1
fi

if [ -z "$OUTPUT_PATH" ] || [[ "$OUTPUT_PATH" != /* ]]; then
    echo "Error: HDFS output path must start with '/': $OUTPUT_PATH" >&2
    exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
JOBS_ROOT="$SCRIPT_DIR/../jobs"

case "$JOB_NAME" in
    cleaning)
        JOB_SCRIPT="$JOBS_ROOT/cleaning/run_cleaning.sh"
        ;;
    summaries)
        JOB_SCRIPT="$JOBS_ROOT/summaries/run_monthly_summary.sh"
        ;;
    anomalies)
        JOB_SCRIPT="$JOBS_ROOT/anomalies/run_anomalies.sh"
        ;;
    correlations)
        JOB_SCRIPT="$JOBS_ROOT/correlations/run_correlations.sh"
        ;;
    *)
        echo "Error: Unknown job '$JOB_NAME'. Choose from: cleaning, summaries, anomalies, correlations" >&2
        exit 1
        ;;
esac

if [ ! -f "$JOB_SCRIPT" ]; then
    echo "Error: Job script not found: $JOB_SCRIPT" >&2
    exit 1
fi

if ! hdfs dfs -test -e "$INPUT_PATH" 2>/dev/null; then
    echo "Error: HDFS input path does not exist: $INPUT_PATH" >&2
    exit 1
fi

if hdfs dfs -test -e "$OUTPUT_PATH" 2>/dev/null; then
    echo "Error: HDFS output path already exists (refusing to overwrite): $OUTPUT_PATH" >&2
    exit 1
fi

exec bash "$JOB_SCRIPT" "$INPUT_PATH" "$OUTPUT_PATH"
