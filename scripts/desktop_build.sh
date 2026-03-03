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
