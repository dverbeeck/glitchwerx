#!/usr/bin/env bash
set -euo pipefail

OUT_DIR="."
INPUT=""
INTERVAL=""

usage() {
  echo "Usage: $0 <input_video> [-o output_dir] [-i interval_seconds]"
  exit 1
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    -o)
      if [[ $# -lt 2 ]]; then
        echo "Error: -o requires a directory path."
        usage
      fi
      OUT_DIR="$2"
      shift 2
      ;;
    -o=*)
      OUT_DIR="${1#-o=}"
      shift
      ;;
    -i)
      if [[ $# -lt 2 ]]; then
        echo "Error: -i requires an interval in seconds."
        usage
      fi
      INTERVAL="$2"
      shift 2
      ;;
    -i=*)
      INTERVAL="${1#-i=}"
      shift
      ;;
    -h|--help)
      usage
      ;;
    -*)
      echo "Error: unknown option $1"
      usage
      ;;
    *)
      if [[ -n "$INPUT" ]]; then
        echo "Error: unexpected extra argument: $1"
        usage
      fi
      INPUT="$1"
      shift
      ;;
  esac
done

if [[ -z "$INPUT" ]]; then
  usage
fi
if [[ ! -f "$INPUT" ]]; then
  echo "Error: file not found: $INPUT"
  exit 1
fi

if [[ -n "$INTERVAL" ]]; then
  if ! [[ "$INTERVAL" =~ ^[0-9]+(\.[0-9]+)?$ ]] || ! awk "BEGIN { exit !($INTERVAL > 0) }"; then
    echo "Error: -i requires a positive number of seconds (got: $INTERVAL)."
    exit 1
  fi
fi

if ! command -v ffmpeg >/dev/null 2>&1; then
  echo "Error: ffmpeg not found. Install with: brew install ffmpeg"
  exit 1
fi

if command -v shasum >/dev/null 2>&1; then
  HASH="$(shasum -a 1 "$INPUT" | cut -c1-8)"
elif command -v sha1sum >/dev/null 2>&1; then
  HASH="$(sha1sum "$INPUT" | cut -c1-8)"
else
  echo "Error: neither shasum nor sha1sum found."
  exit 1
fi

mkdir -p "$OUT_DIR"

if [[ -n "$INTERVAL" ]]; then
  echo "Extracting a frame every ${INTERVAL}s from '$INPUT' (id: $HASH) to '$OUT_DIR'..."
  ffmpeg -i "$INPUT" -vf "fps=1/${INTERVAL}" "$OUT_DIR/frame_${HASH}_%06d.png"
else
  echo "Extracting all frames from '$INPUT' (id: $HASH) to '$OUT_DIR'..."
  ffmpeg -i "$INPUT" -fps_mode passthrough "$OUT_DIR/frame_${HASH}_%06d.png"
fi

echo "Done."
