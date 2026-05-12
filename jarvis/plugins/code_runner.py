"""
J.A.R.V.I.S. — Code Runner / Sandbox Plugin  v1.0

"Run this Python snippet"
"Execute: print(2 ** 10)"
"Test this function for me"
"Run a quick benchmark"
"What's the output of this code?"
"Run the script at C:\\Users\\...\\test.py"
"Run this in an isolated environment"

Security model:
  • Code runs in a subprocess with a 30-second wall-clock timeout
  • stdout + stderr captured, not printed to main process
  • No network access blocking (configurable) — user is trusted on own machine
  • Dangerous builtins (os.system, subprocess inside sandbox) are NOT blocked
    because JARVIS runs on a trusted personal machine — user controls it.
    For production multi-user deployment, add RestrictedPython instead.
  • Temporary files cleaned up after execution

Supports:
  • Python (inline code or .py file)
  • PowerShell (inline or .ps1 file)
  • Batch (.bat / .cmd file)
  • Node.js (inline or .js file, if node is on PATH)
  • Bash (WSL, if available)
"""

import os
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path
from typing import Optional


# ── Constants ────────────────────────────────────────────────────────────────

_TIMEOUT  = 30   # seconds per execution
_MAX_OUT  = 4000  # max chars of output to return


# ── Internal helpers ──────────────────────────────────────────────────────────

def _run_subprocess(cmd: list, stdin_text: Optional[str] = None,
                    cwd: Optional[str] = None) -> dict:
    """Run a command and capture output. Returns {stdout, stderr, returncode}."""
    try:
        result = subprocess.run(
            cmd,
            input=stdin_text,
            capture_output=True,
            text=True,
            timeout=_TIMEOUT,
            cwd=cwd,
            encoding="utf-8",
            errors="replace",
        )
        return {
            "stdout":     result.stdout,
            "stderr":     result.stderr,
            "returncode": result.returncode,
        }
    except subprocess.TimeoutExpired:
        return {"stdout": "", "stderr": "Execution timed out (30 seconds).", "returncode": -1}
    except FileNotFoundError as e:
        return {"stdout": "", "stderr": str(e), "returncode": -1}


def _format_result(res: dict, lang: str = "python") -> str:
    """Format execution result into a readable string."""
    out = res["stdout"].strip()
    err = res["stderr"].strip()
    rc  = res["returncode"]

    lines = []
    if out:
        if len(out) > _MAX_OUT:
            out = out[:_MAX_OUT] + f"\n[...truncated — {len(out) - _MAX_OUT} more chars]"
        lines.append(f"Output:\n{out}")
    if err:
        if len(err) > _MAX_OUT:
            err = err[:_MAX_OUT] + f"\n[...truncated]"
        lines.append(f"Errors / Warnings:\n{err}")
    if not out and not err:
        lines.append("(No output)")

    lines.append(f"Exit code: {rc}")
    return "\n\n".join(lines)


# ── Public API ────────────────────────────────────────────────────────────────

def run_python(code: str, timeout: int = _TIMEOUT) -> str:
    """
    Execute Python code in an isolated subprocess.

    Args:
        code: Python source code string.
        timeout: Max seconds to wait (default 30).

    Returns:
        stdout + stderr + exit code as a formatted string.
    """
    # Dedent in case user provides indented code block
    code = textwrap.dedent(code)

    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".py", delete=False, encoding="utf-8"
    ) as f:
        f.write(code)
        tmp = f.name

    try:
        res = _run_subprocess([sys.executable, tmp])
        return _format_result(res, "python")
    finally:
        try:
            os.unlink(tmp)
        except Exception:
            pass


def run_python_file(filepath: str) -> str:
    """
    Run a .py file directly.

    Args:
        filepath: Absolute or relative path to a Python script.

    Returns:
        Execution output.
    """
    fp = Path(filepath)
    if not fp.exists():
        return f"File not found: {filepath}"
    if fp.suffix.lower() != ".py":
        return f"Expected a .py file, got: {fp.suffix}"

    res = _run_subprocess([sys.executable, str(fp)], cwd=str(fp.parent))
    return _format_result(res, "python")


def run_powershell(code: str) -> str:
    """
    Execute a PowerShell snippet.

    Args:
        code: PowerShell source code string.

    Returns:
        Execution output.
    """
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".ps1", delete=False, encoding="utf-8"
    ) as f:
        f.write(code)
        tmp = f.name

    try:
        res = _run_subprocess([
            "powershell.exe",
            "-NonInteractive",
            "-ExecutionPolicy", "Bypass",
            "-File", tmp,
        ])
        return _format_result(res, "powershell")
    finally:
        try:
            os.unlink(tmp)
        except Exception:
            pass


def run_nodejs(code: str) -> str:
    """
    Execute JavaScript via Node.js.

    Args:
        code: JavaScript source code string.

    Returns:
        Execution output, or error if Node.js not installed.
    """
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".js", delete=False, encoding="utf-8"
    ) as f:
        f.write(code)
        tmp = f.name

    try:
        res = _run_subprocess(["node", tmp])
        return _format_result(res, "javascript")
    finally:
        try:
            os.unlink(tmp)
        except Exception:
            pass


def run_script_file(filepath: str) -> str:
    """
    Auto-detect and run a script file by extension.
    Supports: .py, .ps1, .bat, .cmd, .js

    Args:
        filepath: Path to the script file.

    Returns:
        Execution output.
    """
    fp = Path(filepath)
    if not fp.exists():
        return f"Script not found: {filepath}"

    ext = fp.suffix.lower()

    if ext == ".py":
        return run_python_file(filepath)
    elif ext == ".ps1":
        res = _run_subprocess([
            "powershell.exe", "-NonInteractive",
            "-ExecutionPolicy", "Bypass",
            "-File", str(fp),
        ], cwd=str(fp.parent))
        return _format_result(res)
    elif ext in (".bat", ".cmd"):
        res = _run_subprocess(["cmd.exe", "/c", str(fp)], cwd=str(fp.parent))
        return _format_result(res)
    elif ext == ".js":
        res = _run_subprocess(["node", str(fp)], cwd=str(fp.parent))
        return _format_result(res)
    else:
        return f"Unsupported script type: {ext}. Supported: .py .ps1 .bat .cmd .js"


def evaluate_expression(expression: str) -> str:
    """
    Quickly evaluate a Python expression (single line, returns repr).
    Faster than run_python for one-liners.

    Args:
        expression: A Python expression like '2 ** 32' or 'len("hello world")'

    Returns:
        The evaluated result as a string.
    """
    code = f"print(repr({expression}))"
    return run_python(code)


def list_installed_packages() -> str:
    """List installed Python packages in the current environment."""
    res = _run_subprocess([sys.executable, "-m", "pip", "list", "--format=columns"])
    out = res["stdout"].strip()
    if len(out) > _MAX_OUT:
        out = out[:_MAX_OUT] + "\n[...truncated]"
    return out or "Could not retrieve package list, sir."


def install_package(package: str) -> str:
    """
    Install a Python package via pip.

    Args:
        package: Package name (e.g. 'requests', 'numpy>=1.24').

    Returns:
        Installation output.
    """
    res = _run_subprocess(
        [sys.executable, "-m", "pip", "install", package, "--quiet"],
    )
    if res["returncode"] == 0:
        return f"Package '{package}' installed successfully, sir."
    return f"Installation failed:\n{res['stderr']}"


def check_syntax(code: str) -> str:
    """
    Check Python code for syntax errors without running it.

    Args:
        code: Python source code string.

    Returns:
        'Syntax OK' or a description of the syntax error.
    """
    try:
        compile(textwrap.dedent(code), "<string>", "exec")
        return "Syntax is valid, sir. No errors found."
    except SyntaxError as e:
        return f"Syntax error at line {e.lineno}: {e.msg}\n  {e.text}"
