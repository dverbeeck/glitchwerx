#!/usr/bin/env bash
set -euo pipefail

OUT_DIR="."
INPUT=""

usage() {
  echo "Usage: $0 <input_video> [-o output_dir]"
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

if ! command -v ffmpeg >/dev/null 2>&1; then
  echo "Error: ffmpeg not found. Install with: brew install ffmpeg"
  exit 1
fi

mkdir -p "$OUT_DIR"

echo "Extracting frames from '$INPUT' to '$OUT_DIR'..."
ffmpeg -i "$INPUT" -fps_mode passthrough "$OUT_DIR/frame_%06d.png"
echo "Done."
