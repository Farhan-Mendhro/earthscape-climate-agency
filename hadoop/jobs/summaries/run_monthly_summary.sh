#!/usr/bin/env bash
set -euo pipefail

# NOTE: Run this job against the NORMALIZED input (e.g. normalized_climate.csv),
# NOT the cleaned output, so missing-record counts are retained.

if [ "$#" -ne 2 ]; then
    echo "Usage: $0 <hdfs_normalized_input_path> <hdfs_output_path>" >&2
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

# Partition, sort, and group using the first 6 tab-separated key fields:
# source, location, year, month, variable, unit
hadoop jar "$STREAMING_JAR" \
    -D stream.map.output.field.separator=$'\t' \
    -D stream.num.map.output.key.fields=6 \
    -D mapreduce.partition.keypartitioner.options=-k1,6 \
    -D mapreduce.partition.keycomparator.options="-k1,6" \
    -partitioner org.apache.hadoop.mapred.lib.KeyFieldBasedPartitioner \
    -files "$MAPPER_FILE,$REDUCER_FILE" \
    -input "$INPUT_PATH" \
    -output "$OUTPUT_PATH" \
    -mapper "python3 monthly_climate_mapper.py" \
    -reducer "python3 monthly_climate_reducer.py"
