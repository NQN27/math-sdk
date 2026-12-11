#!/bin/bash
# nat_grid.sh MODE REEL N "tag:json-spec" ... : one nat_fit run per candidate reel spec (option A tuning, 2026-12-10)
mode=$1 reel=$2 n=$3; shift 3
export PYTHONIOENCODING=utf-8 TUNE_PROCS=${TUNE_PROCS:-4}
for c in "$@"; do
  tag=${c%%:*}; spec=${c#*:}
  echo "{\"_reel_specs\": {\"$reel\": $spec}}" > tuning/overrides/natA/$tag.json
  python tuning/nat_fit.py $mode $n tuning/overrides/natA/$tag.json $tag | sed -n '1,5p'
done
