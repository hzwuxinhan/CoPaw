#!/usr/bin/env bash
# Build the Arena AI Client Mac desktop app (.dmg / .zip).
# Prepares the bundled Python runtime, then packages via Electron Forge.
# Run from repo root: bash scripts/desktop_build.sh
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

DESKTOP_DIR="$REPO_ROOT/desktop"
RUNTIME_DIR="$DESKTOP_DIR/runtime"
PYTHON_HOME="$RUNTIME_DIR/python"
CONSOLE_DIR="$REPO_ROOT/console"
CONSOLE_DEST="$REPO_ROOT/src/copaw/console"
PYTHON_VERSION="3.12"

BOLD="\033[1m" GREEN="\033[0;32m" YELLOW="\033[0;33m" RED="\033[0;31m" RESET="\033[0m"
info()  { printf "${GREEN}[desktop_build]${RESET} %s\n" "$*"; }
warn()  { printf "${YELLOW}[desktop_build]${RESET} %s\n" "$*"; }
die()   { printf "${RED}[desktop_build]${RESET} %s\n" "$*" >&2; exit 1; }

# ── Step 1: Check tools ──────────────────────────────────────────────────────
command -v uv  &>/dev/null || die "uv is required. Install: curl -LsSf https://astral.sh/uv/install.sh | sh"
command -v npm &>/dev/null || die "npm is required. Install Node.js from https://nodejs.org/"
info "uv: $(uv --version), npm: $(npm --version)"

# ── Step 2: Build console frontend ───────────────────────────────────────────

info "Building console frontend..."
(cd "$CONSOLE_DIR" && npm ci && npm run build)
mkdir -p "$CONSOLE_DEST"
cp -R "$CONSOLE_DIR/dist/"* "$CONSOLE_DEST/"
info "Console build complete."

# ── Step 3: Prepare self-contained Python runtime ────────────────────────────
# We bundle a full standalone Python (not a venv) so the app works on any Mac
# without requiring the user to have Python installed.
# A venv's pyvenv.cfg contains absolute paths to the base interpreter which
# break when the app is moved to another machine.  A standalone python-build-
# standalone distribution is fully relocatable.

if [ -d "$RUNTIME_DIR" ]; then
  warn "Existing runtime found, recreating..."
  rm -rf "$RUNTIME_DIR"
fi
mkdir -p "$RUNTIME_DIR"

info "Installing standalone Python $PYTHON_VERSION..."
UV_PYTHON_INSTALL_DIR="$RUNTIME_DIR/_dl" uv python install "$PYTHON_VERSION"

# uv creates  _dl/cpython-3.12.x-<platform>/  — move to a stable name
CPYTHON_DIR=$(find "$RUNTIME_DIR/_dl" -maxdepth 1 -type d -name "cpython-*" | head -1)
[ -d "$CPYTHON_DIR" ] || die "Failed to download standalone Python"
mv "$CPYTHON_DIR" "$PYTHON_HOME"
rm -rf "$RUNTIME_DIR/_dl"

PYTHON_BIN="$PYTHON_HOME/bin/python3"
[ -x "$PYTHON_BIN" ] || die "Python binary not found at $PYTHON_BIN"
info "Standalone Python ready ($("$PYTHON_BIN" --version))"

# Remove the PEP 668 EXTERNALLY-MANAGED marker so we can install packages
# directly into the standalone interpreter (this IS our app-bundled runtime).
find "$PYTHON_HOME" -name "EXTERNALLY-MANAGED" -delete

info "Installing copaw into standalone Python..."
uv pip install "$REPO_ROOT" --python "$PYTHON_BIN" --reinstall-package copaw --prerelease=allow --quiet

COPAW_BIN="$PYTHON_HOME/bin/copaw"
[ -x "$COPAW_BIN" ] || die "copaw CLI not found after install"
info "copaw installed."

SKIP_PLAYWRIGHT="${SKIP_PLAYWRIGHT:-}"
if [ -z "$SKIP_PLAYWRIGHT" ]; then
  info "Installing Playwright Chromium..."
  "$PYTHON_BIN" -m playwright install chromium 2>/dev/null || {
    warn "Playwright install failed (non-fatal). Browser skills may not work."
  }
else
  info "Skipping Playwright (SKIP_PLAYWRIGHT is set)."
fi

# ── Step 3b: Bundle Node.js runtime ─────────────────────────────────────────
# Skills like docx and pptx need Node.js to run JS scripts that use the
# `docx` and `pptxgenjs` npm packages.

NODE_HOME="$RUNTIME_DIR/node"
NODE_VERSION="22"

ARCH="$(uname -m)"
case "$ARCH" in
  arm64)  NODE_ARCH="arm64" ;;
  x86_64) NODE_ARCH="x64"   ;;
  *)      die "Unsupported architecture: $ARCH" ;;
esac

info "Downloading Node.js v${NODE_VERSION} (${NODE_ARCH})..."
NODE_TARBALL="node-v${NODE_VERSION}.0.0-darwin-${NODE_ARCH}.tar.gz"
NODE_URL="https://nodejs.org/dist/latest-v${NODE_VERSION}.x/node-v${NODE_VERSION}.0.0-darwin-${NODE_ARCH}.tar.gz"

mkdir -p "$RUNTIME_DIR/_node_dl"
curl -fsSL "$NODE_URL" -o "$RUNTIME_DIR/_node_dl/$NODE_TARBALL" || {
  # Exact version may differ; try to resolve from the index
  NODE_LATEST_URL="https://nodejs.org/dist/latest-v${NODE_VERSION}.x/"
  warn "Exact URL failed, trying to find latest v${NODE_VERSION}.x..."
  NODE_FILENAME=$(curl -fsSL "$NODE_LATEST_URL" | grep -oE "node-v${NODE_VERSION}\.[0-9]+\.[0-9]+-darwin-${NODE_ARCH}\.tar\.gz" | head -1)
  [ -n "$NODE_FILENAME" ] || die "Failed to find Node.js v${NODE_VERSION} download"
  curl -fsSL "${NODE_LATEST_URL}${NODE_FILENAME}" -o "$RUNTIME_DIR/_node_dl/$NODE_FILENAME"
  NODE_TARBALL="$NODE_FILENAME"
}

tar -xzf "$RUNTIME_DIR/_node_dl/$NODE_TARBALL" -C "$RUNTIME_DIR/_node_dl"
NODE_EXTRACTED=$(find "$RUNTIME_DIR/_node_dl" -maxdepth 1 -type d -name "node-v*" | head -1)
[ -d "$NODE_EXTRACTED" ] || die "Failed to extract Node.js"
mv "$NODE_EXTRACTED" "$NODE_HOME"
rm -rf "$RUNTIME_DIR/_node_dl"

NODE_BIN="$NODE_HOME/bin/node"
[ -x "$NODE_BIN" ] || die "Node binary not found at $NODE_BIN"
info "Node.js ready ($("$NODE_BIN" --version))"

info "Installing npm packages (docx, pptxgenjs) into runtime..."
"$NODE_HOME/bin/npm" install --prefix "$NODE_HOME" docx pptxgenjs --quiet 2>/dev/null
info "npm packages installed."

# ── Step 3c: Create tools directory for on-demand installs ───────────────────
# The tools/ directory is used by the skill dependency installer at runtime.
# Pre-create it so the PATH entries are valid even before any tools are installed.

mkdir -p "$RUNTIME_DIR/tools/bin" "$RUNTIME_DIR/tools/lib" "$RUNTIME_DIR/tools/share"
info "Tools directory prepared (runtime/tools/)."

# ── Step 4: Install Electron dependencies ─────────────────────────────────────
info "Installing desktop npm dependencies..."
(cd "$DESKTOP_DIR" && npm ci)

# ── Step 5: Package with Electron Forge ──────────────────────────────────────
info "Packaging Electron app..."
(cd "$DESKTOP_DIR" && npx electron-forge make)

# ── Done ──────────────────────────────────────────────────────────────────────
echo ""
printf "${GREEN}${BOLD}Desktop build complete!${RESET}\n"
RUNTIME_SIZE="$(du -sh "$RUNTIME_DIR" | cut -f1)"
printf "  Runtime size:  ${BOLD}%s${RESET}\n" "$RUNTIME_SIZE"
echo ""
info "Output: $DESKTOP_DIR/out/make/"
ls -lh "$DESKTOP_DIR/out/make/"*/* 2>/dev/null || true
