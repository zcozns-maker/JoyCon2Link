#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
export QT_SCALE_FACTOR="${QT_SCALE_FACTOR:-0.85}"
exec ./UCL "$@"
