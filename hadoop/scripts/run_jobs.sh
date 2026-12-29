#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -ne 3 ]; then
    echo "Usage: $0 <cleaning|summaries|anomalies|correlations> <hdfs_input_path> <hdfs_output_path>" >&2
    exit 1
fi

JOB_NAME="$1"
INPUT_PATH="$2"
OUTPUT_PATH="$3"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
JOBS_ROOT="$SCRIPT_DIR/../jobs"

case "$JOB_NAME" in
    cleaning)
        exec "$JOBS_ROOT/cleaning/run_job.sh" "$INPUT_PATH" "$OUTPUT_PATH"
        ;;
    summaries)
        exec "$JOBS_ROOT/summaries/run_job.sh" "$INPUT_PATH" "$OUTPUT_PATH"
        ;;
    anomalies)
        exec "$JOBS_ROOT/anomalies/run_job.sh" "$INPUT_PATH" "$OUTPUT_PATH"
        ;;
    correlations)
        exec "$JOBS_ROOT/correlations/run_job.sh" "$INPUT_PATH" "$OUTPUT_PATH"
        ;;
    *)
        echo "Error: Unknown job '$JOB_NAME'. Choose from: cleaning, summaries, anomalies, correlations" >&2
        exit 1
        ;;
esac
