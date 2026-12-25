#!/bin/sh
# Bootstrap OUTPOST on a machine that may not already have Python on PATH.
# This script never formats drives and never creates missing /Volumes mounts.

set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
ROOT=$(CDPATH= cd -- "$SCRIPT_DIR/.." && pwd)

os=$(uname -s)
arch=$(uname -m)

case "$os" in
  Darwin) os_id=macos ;;
  Linux) os_id=linux ;;
  *)
    echo "Unsupported OS: $os" >&2
    exit 1
    ;;
esac

case "$arch" in
  arm64|aarch64) arch_id=arm64 ;;
  x86_64|amd64) arch_id=x64 ;;
  *)
    echo "Unsupported architecture: $arch" >&2
    exit 1
    ;;
esac

platform="${os_id}-${arch_id}"
echo "OUTPOST bootstrap on $platform"

find_drive() {
  if [ -n "${OUTPOST_ROOT:-}" ] && [ -d "$OUTPOST_ROOT" ]; then
    echo "$OUTPOST_ROOT"
    return
  fi
  for name in OUTPOST_A OUTPOST1 OUTPOST_B OUTPOST2; do
    if [ -d "/Volumes/$name/OUTPOST" ]; then
      echo "/Volumes/$name/OUTPOST"
      return
    fi
    if [ -d "/media/$name/OUTPOST" ]; then
      echo "/media/$name/OUTPOST"
      return
    fi
  done
  if [ -d "$ROOT/manifests" ] && [ -f "$ROOT/outpost.py" ]; then
    echo "$ROOT"
    return
  fi
  echo "No OUTPOST drive or project root found." >&2
  exit 1
}

OUTPOST_HOME=$(find_drive)
echo "Using $OUTPOST_HOME"

WORKDIR=${OUTPOST_WORKDIR:-"$HOME/.outpost/work"}
mkdir -p "$WORKDIR"

if command -v python3 >/dev/null 2>&1; then
  PYTHON=python3
elif [ -x "$WORKDIR/python/bin/python3" ]; then
  PYTHON="$WORKDIR/python/bin/python3"
else
  archive=""
  for candidate in "$OUTPOST_HOME/runtimes/python/"cpython-*-"${platform}".tar.gz \
                   "$OUTPOST_HOME/runtimes/python/"*.tar.gz; do
    if [ -f "$candidate" ]; then
      case "$candidate" in
        *aarch64-apple-darwin*) [ "$platform" = "macos-arm64" ] && archive=$candidate ;;
        *x86_64-apple-darwin*) [ "$platform" = "macos-x64" ] && archive=$candidate ;;
        *x86_64-unknown-linux-gnu*) [ "$platform" = "linux-x64" ] && archive=$candidate ;;
      esac
    fi
    [ -n "$archive" ] && break
  done
  if [ -z "$archive" ]; then
    echo "Python 3 is not installed and no matching portable archive was found." >&2
    echo "On a clean Mac, install Python or provision the drive first." >&2
    exit 1
  fi
  echo "Extracting portable Python from $archive"
  mkdir -p "$WORKDIR/python-extract"
  tar -xzf "$archive" -C "$WORKDIR/python-extract"
  PYTHON=$(find "$WORKDIR/python-extract" -type f -name python3 | head -n 1)
  if [ -z "$PYTHON" ]; then
    echo "Extracted archive did not contain python3" >&2
    exit 1
  fi
fi

if [ -f "$OUTPOST_HOME/project/outpost.py" ]; then
  CLI="$OUTPOST_HOME/project/outpost.py"
elif [ -f "$ROOT/outpost.py" ]; then
  CLI="$ROOT/outpost.py"
else
  echo "outpost.py not found" >&2
  exit 1
fi

exec "$PYTHON" "$CLI" "${@:-doctor}"
