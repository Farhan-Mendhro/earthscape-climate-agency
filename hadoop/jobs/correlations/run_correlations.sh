#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -ne 2 ]; then
    echo "Usage: $0 <hdfs_input_path> <hdfs_output_path>" >&2
    exit 1
fi

INPUT_PATH="$1"
OUTPUT_PATH="$2"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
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

# Partition by source|location (field 1) and sort by (source|location, date) (fields 1-2)
# so all dates for the same source/location reach the same reducer in order.
hadoop jar "$STREAMING_JAR" \
    -D stream.map.output.field.separator=$'\t' \
    -D stream.num.map.output.key.fields=2 \
    -D mapreduce.partition.keypartitioner.options=-k1,1 \
    -D mapreduce.partition.keycomparator.options="-k1,2" \
    -partitioner org.apache.hadoop.mapred.lib.KeyFieldBasedPartitioner \
    -files "$SCRIPT_DIR/mapper.py,$SCRIPT_DIR/reducer.py" \
    -input "$INPUT_PATH" \
    -output "$OUTPUT_PATH" \
    -mapper "python3 mapper.py" \
    -reducer "python3 reducer.py"
