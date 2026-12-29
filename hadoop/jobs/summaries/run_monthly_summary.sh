#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -ne 2 ]; then
    echo "Usage: $0 <hdfs_input_path> <hdfs_output_path>" >&2
    exit 1
fi

INPUT_PATH="$1"
OUTPUT_PATH="$2"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MAPPER_FILE="$SCRIPT_DIR/monthly_climate_mapper.py"
REDUCER_FILE="$SCRIPT_DIR/monthly_climate_reducer.py"

STREAMING_JAR="${HADOOP_STREAMING_JAR:-}"
if [ -z "$STREAMING_JAR" ]; then
    STREAMING_JAR="$(find "${HADOOP_HOME:-/usr/lib/hadoop}" -name 'hadoop-streaming*.jar' 2>/dev/null | head -n 1 || true)"
fi

if [ -z "$STREAMING_JAR" ] || [ ! -f "$STREAMING_JAR" ]; then
    echo "Error: Could not find hadoop-streaming JAR. Set HADOOP_STREAMING_JAR." >&2
    exit 1
fi

if hdfs dfs -test -e "$OUTPUT_PATH" 2>/dev/null; then
    echo "Error: Output path already exists: $OUTPUT_PATH" >&2
    exit 1
fi

hadoop jar "$STREAMING_JAR" \
    -files "$MAPPER_FILE,$REDUCER_FILE" \
    -input "$INPUT_PATH" \
    -output "$OUTPUT_PATH" \
    -mapper "python3 monthly_climate_mapper.py" \
    -reducer "python3 monthly_climate_reducer.py"
