# -*- coding: utf-8 -*-
"""On-demand installer for optional skill dependencies.

Downloads pre-built binaries into {COPAW_RUNTIME_DIR}/tools/ so they are
available to the shell tool without requiring the user to install Homebrew
or any package manager.
"""

import asyncio
import json
import logging
import os
import platform
import shutil
import subprocess
import tarfile
import tempfile
import zipfile
from pathlib import Path
from typing import Any

import httpx

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------


def _runtime_dir() -> Path:
    """Return the runtime directory (set by the Electron main process)."""
    rd = os.environ.get("COPAW_RUNTIME_DIR", "")
    if rd:
        return Path(rd)
    from ..constant import WORKING_DIR

    return WORKING_DIR / "runtime"


def _tools_dir() -> Path:
    return _runtime_dir() / "tools"


def _tools_bin() -> Path:
    d = _tools_dir() / "bin"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _tools_lib() -> Path:
    d = _tools_dir() / "lib"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _tools_share() -> Path:
    d = _tools_dir() / "share"
    d.mkdir(parents=True, exist_ok=True)
    return d


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_ARCH = platform.machine()  # arm64 | x86_64


def _is_bin_available(name: str) -> bool:
    """Check if a binary is available in the tools dir or system PATH."""
    tools_bin = _tools_dir() / "bin" / name
    if tools_bin.is_file() and os.access(tools_bin, os.X_OK):
        return True
    return shutil.which(name) is not None


async def _download(url: str, dest: Path, *, follow_redirects: bool = True) -> None:
    """Download a URL to a local file."""
    logger.info("Downloading %s -> %s", url, dest)
    async with httpx.AsyncClient(
        follow_redirects=follow_redirects, timeout=300.0
    ) as client:
        async with client.stream("GET", url) as resp:
            resp.raise_for_status()
            with open(dest, "wb") as f:
                async for chunk in resp.aiter_bytes(chunk_size=65536):
                    f.write(chunk)


def _extract_tar(archive: Path, dest: Path) -> None:
    with tarfile.open(archive) as tf:
        tf.extractall(dest)


def _extract_zip(archive: Path, dest: Path) -> None:
    with zipfile.ZipFile(archive) as zf:
        zf.extractall(dest)


def _make_executable(path: Path) -> None:
    path.chmod(path.stat().st_mode | 0o755)


def _clear_quarantine(path: Path) -> None:
    """Remove macOS quarantine xattr so downloaded binaries can run."""
    try:
        subprocess.run(
            ["xattr", "-cr", str(path)],
            capture_output=True,
            timeout=10,
        )
    except Exception:
        pass


def _fix_dylib_rpath(binary: Path, lib_dir: Path) -> None:
    """Add @executable_path/../lib as rpath so dylibs are found."""
    try:
        subprocess.run(
            [
                "install_name_tool",
                "-add_rpath",
                str(lib_dir),
                str(binary),
            ],
            capture_output=True,
            timeout=10,
        )
    except Exception:
        pass


async def _get_json(url: str) -> Any:
    async with httpx.AsyncClient(
        follow_redirects=True, timeout=30.0
    ) as client:
        resp = await client.get(url)
        resp.raise_for_status()
        return resp.json()


# ---------------------------------------------------------------------------
# Homebrew bottle helpers
# ---------------------------------------------------------------------------


def _brew_platform_tag() -> str:
    """Return the Homebrew bottle platform tag for the current system.

    Homebrew uses tags like 'arm64_sequoia', 'arm64_sonoma', 'sequoia',
    'sonoma', etc.  We try sw_vers to get the macOS codename.
    """
    codename_map = {
        "15": "sequoia",
        "14": "sonoma",
        "13": "ventura",
        "12": "monterey",
    }
    try:
        result = subprocess.run(
            ["sw_vers", "-productVersion"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        major = result.stdout.strip().split(".")[0]
    except Exception:
        major = "15"

    codename = codename_map.get(major, "sonoma")
    if _ARCH == "arm64":
        return f"arm64_{codename}"
    return codename


async def _install_brew_bottle(
    formula: str,
    bins: list[str],
    libs_glob: list[str] | None = None,
    share_dirs: list[str] | None = None,
) -> None:
    """Download a Homebrew bottle and extract selected files to tools/."""
    api_url = f"https://formulae.brew.sh/api/formula/{formula}.json"
    info = await _get_json(api_url)

    bottle = info.get("bottle", {}).get("stable", {})
    files = bottle.get("files", {})
    tag = _brew_platform_tag()

    # Try exact tag, then fall back to 'all' or first available
    bottle_info = files.get(tag) or files.get("all")
    if not bottle_info:
        available = list(files.keys())
        for key in available:
            if _ARCH in key or _ARCH == "x86_64":
                bottle_info = files[key]
                break
        if not bottle_info and available:
            bottle_info = files[available[0]]

    if not bottle_info:
        raise RuntimeError(
            f"No Homebrew bottle found for {formula} on {tag}"
        )

    url = bottle_info["url"]
    sha256 = bottle_info.get("sha256", "")

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        archive = tmp / f"{formula}.tar.gz"
        await _download(url, archive)
        _extract_tar(archive, tmp / "extracted")

        # Bottles extract to: <formula>/<version>/
        extracted = tmp / "extracted"
        formula_dirs = list(extracted.rglob("bin"))
        if not formula_dirs:
            raise RuntimeError(f"No bin/ found in {formula} bottle")

        cellar_root = formula_dirs[0].parent

        # Copy binaries
        for bin_name in bins:
            src = cellar_root / "bin" / bin_name
            if src.is_file():
                dst = _tools_bin() / bin_name
                shutil.copy2(src, dst)
                _make_executable(dst)
                _clear_quarantine(dst)
                logger.info("Installed %s -> %s", bin_name, dst)

        # Copy shared libraries
        lib_src = cellar_root / "lib"
        if lib_src.is_dir() and libs_glob:
            import fnmatch

            for item in lib_src.iterdir():
                for pattern in libs_glob:
                    if fnmatch.fnmatch(item.name, pattern):
                        dst = _tools_lib() / item.name
                        if item.is_symlink():
                            link_target = os.readlink(item)
                            if dst.exists() or dst.is_symlink():
                                dst.unlink()
                            os.symlink(link_target, dst)
                        else:
                            shutil.copy2(item, dst)
                        break

        # Copy share directories (e.g. tessdata)
        if share_dirs:
            share_src = cellar_root / "share"
            if share_src.is_dir():
                for sd in share_dirs:
                    src_dir = share_src / sd
                    if src_dir.is_dir():
                        dst_dir = _tools_share() / sd
                        if dst_dir.exists():
                            shutil.rmtree(dst_dir)
                        shutil.copytree(src_dir, dst_dir)

    # Fix rpaths for binaries that link against libs in tools/lib/
    for bin_name in bins:
        bin_path = _tools_bin() / bin_name
        if bin_path.is_file():
            _fix_dylib_rpath(bin_path, _tools_lib())

    _clear_quarantine(_tools_dir())


# ---------------------------------------------------------------------------
# Individual tool installers
# ---------------------------------------------------------------------------


async def _install_pandoc() -> None:
    """Download pandoc static binary from GitHub releases."""
    api_url = "https://api.github.com/repos/jgm/pandoc/releases/latest"
    release = await _get_json(api_url)

    suffix = "arm64-macOS.zip" if _ARCH == "arm64" else "x86_64-macOS.zip"
    asset_url = None
    for asset in release.get("assets", []):
        if asset["name"].endswith(suffix):
            asset_url = asset["browser_download_url"]
            break

    if not asset_url:
        raise RuntimeError(f"No pandoc release asset found for {suffix}")

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        archive = tmp / "pandoc.zip"
        await _download(asset_url, archive)
        _extract_zip(archive, tmp / "extracted")

        pandoc_bin = None
        for p in (tmp / "extracted").rglob("pandoc"):
            if p.is_file() and "bin" in str(p):
                pandoc_bin = p
                break
        if not pandoc_bin:
            for p in (tmp / "extracted").rglob("pandoc"):
                if p.is_file():
                    pandoc_bin = p
                    break

        if not pandoc_bin:
            raise RuntimeError("pandoc binary not found in release archive")

        dst = _tools_bin() / "pandoc"
        shutil.copy2(pandoc_bin, dst)
        _make_executable(dst)
        _clear_quarantine(dst)
        logger.info("Installed pandoc -> %s", dst)


async def _install_poppler() -> None:
    """Install poppler tools via Homebrew bottle."""
    await _install_brew_bottle(
        formula="poppler",
        bins=["pdftoppm", "pdftotext", "pdfimages", "pdfinfo"],
        libs_glob=["libpoppler.*", "libpoppler-cpp.*", "libfreetype.*",
                    "libfontconfig.*", "libjpeg.*", "libpng*", "libtiff.*",
                    "libopenjp2.*", "liblcms2.*"],
    )


async def _install_qpdf() -> None:
    """Install qpdf via Homebrew bottle."""
    await _install_brew_bottle(
        formula="qpdf",
        bins=["qpdf"],
        libs_glob=["libqpdf.*"],
    )


async def _install_himalaya() -> None:
    """Download himalaya static binary from GitHub releases."""
    api_url = "https://api.github.com/repos/pimalaya/himalaya/releases/latest"
    release = await _get_json(api_url)

    if _ARCH == "arm64":
        target = "aarch64-apple-darwin"
    else:
        target = "x86_64-apple-darwin"

    asset_url = None
    for asset in release.get("assets", []):
        name = asset["name"]
        if target in name and (name.endswith(".tar.gz") or name.endswith(".tgz")):
            asset_url = asset["browser_download_url"]
            break

    if not asset_url:
        raise RuntimeError(
            f"No himalaya release asset found for {target}"
        )

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        archive = tmp / "himalaya.tar.gz"
        await _download(asset_url, archive)
        _extract_tar(archive, tmp / "extracted")

        himalaya_bin = None
        for p in (tmp / "extracted").rglob("himalaya"):
            if p.is_file() and not p.name.endswith(".md"):
                himalaya_bin = p
                break

        if not himalaya_bin:
            raise RuntimeError("himalaya binary not found in release archive")

        dst = _tools_bin() / "himalaya"
        shutil.copy2(himalaya_bin, dst)
        _make_executable(dst)
        _clear_quarantine(dst)
        logger.info("Installed himalaya -> %s", dst)


async def _install_tesseract() -> None:
    """Install tesseract + language data via Homebrew bottle."""
    await _install_brew_bottle(
        formula="tesseract",
        bins=["tesseract"],
        libs_glob=["libtesseract.*", "libleptonica.*", "liblept.*"],
        share_dirs=["tessdata"],
    )

    # Also install common language data if not already present
    tessdata_dir = _tools_share() / "tessdata"
    tessdata_dir.mkdir(parents=True, exist_ok=True)

    lang_packs = {
        "eng": "https://github.com/tesseract-ocr/tessdata_best/raw/main/eng.traineddata",
        "chi_sim": "https://github.com/tesseract-ocr/tessdata_best/raw/main/chi_sim.traineddata",
        "chi_tra": "https://github.com/tesseract-ocr/tessdata_best/raw/main/chi_tra.traineddata",
    }

    for lang, url in lang_packs.items():
        dest = tessdata_dir / f"{lang}.traineddata"
        if not dest.is_file():
            try:
                await _download(url, dest)
                logger.info("Downloaded tessdata: %s", lang)
            except Exception as e:
                logger.warning("Failed to download tessdata %s: %s", lang, e)


async def _install_tgcli() -> None:
    """Install tgcli via npm global install."""
    npm = shutil.which("npm")
    if not npm:
        raise RuntimeError(
            "npm is not installed. Please install Node.js first: "
            "https://nodejs.org/"
        )

    proc = await asyncio.create_subprocess_exec(
        npm, "install", "-g", "@kfastov/tgcli",
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate()
    if proc.returncode != 0:
        raise RuntimeError(
            f"npm install -g @kfastov/tgcli failed: {stderr.decode().strip()}"
        )
    logger.info("Installed tgcli via npm")


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------

TOOL_REGISTRY: dict[str, dict[str, Any]] = {
    "pandoc": {
        "label": "Pandoc",
        "description": "Universal document converter for text extraction",
        "check_bins": ["pandoc"],
        "skill_names": ["docx"],
        "installer": _install_pandoc,
    },
    "poppler": {
        "label": "Poppler",
        "description": "PDF tools (pdftoppm, pdftotext, pdfimages)",
        "check_bins": ["pdftoppm", "pdftotext", "pdfimages"],
        "skill_names": ["docx", "pptx", "pdf"],
        "installer": _install_poppler,
    },
    "qpdf": {
        "label": "QPDF",
        "description": "PDF transformation and inspection tool",
        "check_bins": ["qpdf"],
        "skill_names": ["pdf"],
        "installer": _install_qpdf,
    },
    "himalaya": {
        "label": "Himalaya",
        "description": "CLI email client (IMAP/SMTP)",
        "check_bins": ["himalaya"],
        "skill_names": ["himalaya"],
        "installer": _install_himalaya,
    },
    "tesseract": {
        "label": "Tesseract OCR",
        "description": "OCR engine for scanned PDF text recognition",
        "check_bins": ["tesseract"],
        "skill_names": ["pdf"],
        "installer": _install_tesseract,
    },
    "tgcli": {
        "label": "tgcli",
        "description": "Telegram CLI client powered by MTProto",
        "check_bins": ["tgcli"],
        "skill_names": ["telegram"],
        "installer": _install_tgcli,
    },
}


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def get_tool_status() -> list[dict[str, Any]]:
    """Return installation status for all registered tools."""
    results = []
    for tool_id, meta in TOOL_REGISTRY.items():
        installed = all(_is_bin_available(b) for b in meta["check_bins"])
        results.append(
            {
                "id": tool_id,
                "label": meta["label"],
                "description": meta["description"],
                "installed": installed,
                "skill_names": meta["skill_names"],
            }
        )
    return results


def get_deps_for_skill(skill_name: str) -> list[dict[str, Any]]:
    """Return dependency status for a specific skill."""
    results = []
    for tool_id, meta in TOOL_REGISTRY.items():
        if skill_name in meta["skill_names"]:
            installed = all(_is_bin_available(b) for b in meta["check_bins"])
            results.append(
                {
                    "id": tool_id,
                    "label": meta["label"],
                    "description": meta["description"],
                    "installed": installed,
                }
            )
    return results


async def install_tool(tool_id: str) -> dict[str, Any]:
    """Install a tool by its registry ID. Returns status dict."""
    if tool_id not in TOOL_REGISTRY:
        raise ValueError(f"Unknown tool: {tool_id}")

    meta = TOOL_REGISTRY[tool_id]
    installer = meta["installer"]

    try:
        await installer()
        installed = all(_is_bin_available(b) for b in meta["check_bins"])
        return {
            "id": tool_id,
            "success": True,
            "installed": installed,
        }
    except Exception as e:
        logger.exception("Failed to install %s", tool_id)
        return {
            "id": tool_id,
            "success": False,
            "installed": False,
            "error": str(e),
        }
