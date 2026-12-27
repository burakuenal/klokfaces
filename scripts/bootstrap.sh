#!/usr/bin/env bash
# Bootstrap a zero-sudo, self-contained Python 3.12 environment inside the workspace.
# Works even on fresh macOS machines without Xcode Command Line Tools or Homebrew.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TOOLS_DIR="$ROOT_DIR/.tools"
VENV_DIR="$ROOT_DIR/.venv"

mkdir -p "$TOOLS_DIR/python" "$TOOLS_DIR/uv-cache"

# 1. Use system python3 if functional, otherwise bootstrap standalone uv + CPython 3.12
if command -v uv >/dev/null 2>&1; then
  UV_BIN="$(command -v uv)"
elif [ -x "$TOOLS_DIR/uv" ]; then
  UV_BIN="$TOOLS_DIR/uv"
else
  ARCH="$(uname -m)"
  OS="$(uname -s)"
  if [ "$OS" = "Darwin" ] && [ "$ARCH" = "arm64" ]; then
    UV_ARCHIVE="uv-aarch64-apple-darwin.tar.gz"
  elif [ "$OS" = "Darwin" ]; then
    UV_ARCHIVE="uv-x86_64-apple-darwin.tar.gz"
  elif [ "$OS" = "Linux" ] && [ "$ARCH" = "aarch64" ]; then
    UV_ARCHIVE="uv-aarch64-unknown-linux-gnu.tar.gz"
  else
    UV_ARCHIVE="uv-x86_64-unknown-linux-gnu.tar.gz"
  fi
  echo "[bootstrap] Downloading standalone uv ($UV_ARCHIVE)..."
  curl -fsSL "https://github.com/astral-sh/uv/releases/latest/download/$UV_ARCHIVE" -o "$TOOLS_DIR/uv.tar.gz"
  tar -xzf "$TOOLS_DIR/uv.tar.gz" -C "$TOOLS_DIR" --strip-components=1
  UV_BIN="$TOOLS_DIR/uv"
fi

echo "[bootstrap] Ensuring standalone Python 3.12..."
"$UV_BIN" python install 3.12 --install-dir "$TOOLS_DIR/python" --no-bin --cache-dir "$TOOLS_DIR/uv-cache"

PY_BIN="$(find "$TOOLS_DIR/python" -maxdepth 3 -name "python3.12" | head -n 1)"
"$UV_BIN" venv "$VENV_DIR" --python "$PY_BIN" --allow-existing
"$UV_BIN" pip install --python "$VENV_DIR/bin/python" --cache-dir "$TOOLS_DIR/uv-cache" -r "$ROOT_DIR/requirements.txt" qrcode

echo "[bootstrap] Ready! Run CLI commands via: $VENV_DIR/bin/python -m klokfaces --help"
