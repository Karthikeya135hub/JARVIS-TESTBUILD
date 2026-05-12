"""
J.A.R.V.I.S. — File Operations Plugin
Gives Jarvis the ability to navigate, find, read, and manage files.

Operations:
  find_file     — search for files by name/pattern across common locations
  read_file_text — read the text content of a file (first ~2000 chars)
  list_folder   — list contents of a folder
  open_file     — open a file with its default application
  delete_file   — move file to Recycle Bin (safe delete, not permanent)
  search_content — search inside files for a keyword (grep-like)
"""

import os
from pathlib import Path
from typing import Optional

# ── Common search roots (fast, relevant) ─────────────────────────────────────

_SEARCH_ROOTS = [
    Path.home() / "Desktop",
    Path.home() / "Documents",
    Path.home() / "Downloads",
    Path.home() / "OneDrive",
    Path.home(),
]

_MAX_READ_CHARS = 2500   # chars to read before truncating
_MAX_RESULTS    = 20


class FileOps:

    # ── Find files by name / pattern ─────────────────────────────────────────

    @staticmethod
    def find_file(name: str, folder: str = "") -> str:
        """Search for files matching `name` (supports wildcards like *.pdf)."""
        import fnmatch

        roots = [Path(folder)] if folder and Path(folder).exists() else _SEARCH_ROOTS
        found: list[str] = []

        for root in roots:
            try:
                for p in root.rglob("*"):
                    if fnmatch.fnmatch(p.name.lower(), name.lower()):
                        found.append(str(p))
                        if len(found) >= _MAX_RESULTS:
                            break
            except PermissionError:
                continue

        if not found:
            return f"No files matching '{name}' found in common locations, sir."

        lines = [f"Found {len(found)} match(es) for '{name}':"]
        for f in found[:_MAX_RESULTS]:
            lines.append(f"  • {f}")
        return "\n".join(lines)

    # ── Read text content of a file ──────────────────────────────────────────

    @staticmethod
    def read_file_text(path: str) -> str:
        """Read and return the text content of a file."""
        p = Path(path.strip('"').strip("'"))

        if not p.exists():
            # Try Desktop + Documents as fallback
            for root in _SEARCH_ROOTS:
                candidate = root / p.name
                if candidate.exists():
                    p = candidate
                    break
            else:
                return f"File not found: {path}"

        if p.stat().st_size > 5_000_000:  # 5MB cap
            return "That file is too large for me to read aloud, sir. I'd suggest opening it directly."

        text_exts = {".txt", ".md", ".py", ".js", ".ts", ".html", ".css", ".json",
                     ".csv", ".log", ".ini", ".cfg", ".yaml", ".yml", ".xml",
                     ".bat", ".sh", ".env", ".toml", ".rst"}

        if p.suffix.lower() not in text_exts:
            return (
                f"'{p.name}' is a {p.suffix} file — I can't read binary files directly, sir. "
                f"I can open it for you instead."
            )

        try:
            text = p.read_text(encoding="utf-8", errors="replace")
            if len(text) > _MAX_READ_CHARS:
                return text[:_MAX_READ_CHARS] + f"\n\n... [truncated — {len(text)} chars total]"
            return text
        except Exception as e:
            return f"Could not read file: {e}"

    # ── List folder contents ─────────────────────────────────────────────────

    @staticmethod
    def list_folder(path: str = "") -> str:
        """List files and subfolders in a directory."""
        if not path or path.lower() in ("desktop", "~desktop"):
            p = Path.home() / "Desktop"
        elif path.lower() in ("documents", "docs"):
            p = Path.home() / "Documents"
        elif path.lower() == "downloads":
            p = Path.home() / "Downloads"
        elif path.lower() in ("home", "~", "user"):
            p = Path.home()
        else:
            p = Path(path.strip('"'))

        if not p.exists():
            return f"Folder not found: {path}"

        try:
            entries = sorted(p.iterdir(), key=lambda x: (x.is_file(), x.name.lower()))
        except PermissionError:
            return f"Access denied to '{p}', sir."

        folders = [e.name + "/" for e in entries if e.is_dir()]
        files   = [e.name        for e in entries if e.is_file()]

        lines = [f"Contents of {p}:", f"  {len(folders)} folder(s), {len(files)} file(s)"]
        for f in folders[:30]:
            lines.append(f"  📁 {f}")
        for f in files[:30]:
            lines.append(f"  📄 {f}")
        if len(files) > 30 or len(folders) > 30:
            lines.append(f"  ... and more.")
        return "\n".join(lines)

    # ── Open file with default app ───────────────────────────────────────────

    @staticmethod
    def open_file(path: str) -> str:
        """Open a file using Windows' default application."""
        p = Path(path.strip('"'))
        if not p.exists():
            # Search for it
            for root in _SEARCH_ROOTS:
                candidate = root / p.name
                if candidate.exists():
                    p = candidate
                    break
            else:
                return f"File not found: {path}"
        try:
            os.startfile(str(p))
            return f"Opening '{p.name}', sir."
        except Exception as e:
            return f"Could not open file: {e}"

    # ── Delete (Recycle Bin) ─────────────────────────────────────────────────

    @staticmethod
    def delete_file(path: str) -> str:
        """Move a file to the Recycle Bin (safe — recoverable)."""
        try:
            import send2trash
            p = Path(path.strip('"'))
            if not p.exists():
                return f"File not found: {path}"
            send2trash.send2trash(str(p))
            return f"'{p.name}' moved to the Recycle Bin, sir."
        except ImportError:
            return (
                "Safe delete requires the send2trash package, sir. "
                "Run: pip install send2trash"
            )
        except Exception as e:
            return f"Could not delete file: {e}"

    # ── Search file contents ─────────────────────────────────────────────────

    @staticmethod
    def search_content(keyword: str, folder: str = "", extension: str = "") -> str:
        """Search inside files for a keyword (like grep)."""
        roots = [Path(folder)] if folder and Path(folder).exists() else [
            Path.home() / "Desktop",
            Path.home() / "Documents",
        ]
        pattern = f"*{extension}" if extension else "*"
        matches: list[str] = []

        text_exts = {".txt", ".md", ".py", ".js", ".ts", ".html", ".css",
                     ".json", ".csv", ".log", ".ini", ".cfg", ".yaml", ".yml"}

        for root in roots:
            try:
                for p in root.rglob(pattern):
                    if not p.is_file():
                        continue
                    if p.suffix.lower() not in text_exts:
                        continue
                    try:
                        text = p.read_text(encoding="utf-8", errors="replace")
                        if keyword.lower() in text.lower():
                            # Find snippet
                            idx  = text.lower().find(keyword.lower())
                            snip = text[max(0, idx - 40): idx + 80].replace("\n", " ").strip()
                            matches.append(f"  {p}  →  ...{snip}...")
                    except Exception:
                        continue
                    if len(matches) >= 10:
                        break
            except PermissionError:
                continue

        if not matches:
            return f"No files containing '{keyword}' found, sir."

        lines = [f"Found '{keyword}' in {len(matches)} file(s):"] + matches
        return "\n".join(lines)
