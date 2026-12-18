"""Zero-dependency Windows/Linux/macOS portability scanner for Engineering Toolkit."""

from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from pathlib import Path
from typing import Any

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = PLUGIN_ROOT / "config.json"

DEFAULT_IGNORE_DIRS = {
    ".git",
    "node_modules",
    ".venv",
    "venv",
    "__pycache__",
    "dist",
    "build",
    ".next",
    "target",
    ".idea",
    ".vscode",
}

TEXT_EXTENSIONS = {
    ".py",
    ".sh",
    ".bash",
    ".zsh",
    ".ps1",
    ".bat",
    ".cmd",
    ".js",
    ".ts",
    ".jsx",
    ".tsx",
    ".json",
    ".yaml",
    ".yml",
    ".toml",
    ".ini",
    ".cfg",
    ".conf",
    ".env",
    ".dockerfile",
    ".mk",
    ".c",
    ".h",
    ".cpp",
    ".hpp",
    ".rs",
    ".go",
    ".java",
    ".rb",
    ".php",
}

DOC_EXTENSIONS = {".md", ".rst", ".txt"}

HARDCODED_PATH_PATTERNS = [
    (re.compile(r"""[A-Za-z]:\\Users\\[^\\\s"'`]+"""), "Percorso assoluto Windows user-specific"),
    (re.compile(r"""[A-Za-z]:/Users/[^/\s"'`]+"""), "Percorso assoluto Windows user-specific"),
    (re.compile(r"""(?<![\w~])/home/[a-zA-Z0-9._-]+/"""), "Percorso assoluto Linux /home/<user>"),
    (re.compile(r"""(?<![\w~])/Users/[a-zA-Z0-9._-]+/"""), "Percorso assoluto macOS /Users/<user>"),
]

OS_CMD_PATTERNS = [
    (re.compile(r"""os\.system\s*\(\s*["'].*(rm\s+-rf|chmod\s+|chown\s+|cp\s+-r)"""), "Comando POSIX hardcoded in os.system()"),
    (re.compile(r"""["']command["']\s*:\s*["']python3\s+"""), "Comando 'python3' senza fallback Windows 'python'"),
]


def _check_python_ast_encoding(text: str, rel_str: str, findings: list[dict[str, Any]]) -> None:
    """Use AST to accurately flag open()/read_text()/write_text() without encoding=."""
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        kw_names = {kw.arg for kw in node.keywords if kw.arg}
        if "encoding" in kw_names:
            continue

        # open(...) or path.open(...)
        is_open = (isinstance(node.func, ast.Name) and node.func.id == "open") or (
            isinstance(node.func, ast.Attribute) and node.func.attr == "open"
        )
        if is_open:
            mode_val = ""
            if len(node.args) >= 2 and isinstance(node.args[1], ast.Constant) and isinstance(node.args[1].value, str):
                mode_val = node.args[1].value
            else:
                for kw in node.keywords:
                    if kw.arg == "mode" and isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str):
                        mode_val = kw.value.value
            if "b" in mode_val:
                continue
            findings.append(
                {
                    "severity": "WARNING",
                    "rule": "python-open-no-encoding",
                    "file": rel_str,
                    "line": getattr(node, "lineno", 1),
                    "message": "open() senza encoding='utf-8' esplicito (su Windows può usare cp1252).",
                }
            )
            continue

        if isinstance(node.func, ast.Attribute) and node.func.attr in {"read_text", "write_text"}:
            findings.append(
                {
                    "severity": "WARNING",
                    "rule": "python-pathlib-no-encoding",
                    "file": rel_str,
                    "line": getattr(node, "lineno", 1),
                    "message": f".{node.func.attr}() senza encoding='utf-8' esplicito.",
                }
            )


def load_ignore_dirs() -> set[str]:
    dirs = set(DEFAULT_IGNORE_DIRS)
    try:
        if CONFIG_PATH.is_file():
            cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            extra = cfg.get("preflight", {}).get("ignoreDirs", [])
            if isinstance(extra, list):
                dirs.update(str(d) for d in extra)
    except Exception:
        pass
    return dirs


def is_probably_binary(raw: bytes) -> bool:
    return b"\x00" in raw[:4096]


def scan_project(root: Path, include_docs: bool = False, fix_crlf: bool = False) -> dict[str, Any]:
    ignore_dirs = load_ignore_dirs()
    findings: list[dict[str, Any]] = []
    files_scanned = 0
    fixed_files: list[str] = []
    has_sh = False
    has_win_script = False

    for path in root.rglob("*"):
        if path.is_dir():
            continue
        rel_parts = path.relative_to(root).parts
        if any(part in ignore_dirs for part in rel_parts[:-1]):
            continue

        suffix = path.suffix.lower()
        name_lower = path.name.lower()
        is_doc = suffix in DOC_EXTENSIONS
        is_known_text = (
            suffix in TEXT_EXTENSIONS
            or name_lower in {"makefile", "dockerfile", "jenkinsfile", ".gitattributes"}
            or (include_docs and is_doc)
        )
        if not is_known_text:
            continue

        try:
            raw = path.read_bytes()
        except OSError:
            continue
        if is_probably_binary(raw):
            continue

        files_scanned += 1
        rel_str = path.relative_to(root).as_posix()

        if suffix in {".sh", ".bash"}:
            has_sh = True
        if suffix in {".ps1", ".bat", ".cmd"}:
            has_win_script = True

        # 1. CRLF check in Unix scripts / shebang files.
        is_unix_script = suffix in {".sh", ".bash", ".zsh"} or raw.startswith(b"#!")
        if is_unix_script and b"\r\n" in raw:
            if fix_crlf:
                fixed = raw.replace(b"\r\n", b"\n")
                path.write_bytes(fixed)
                fixed_files.append(rel_str)
                raw = fixed
            else:
                findings.append(
                    {
                        "severity": "ERROR",
                        "rule": "unix-script-crlf",
                        "file": rel_str,
                        "line": 1,
                        "message": "Script Unix salvato con fine riga CRLF (causa errori su Linux). Usa LF o --fix-crlf.",
                    }
                )

        text = raw.decode("utf-8", errors="replace")
        lines = text.splitlines()

        if suffix == ".py":
            _check_python_ast_encoding(text, rel_str, findings)

        for lineno, line in enumerate(lines, start=1):
            # 2. Hardcoded user paths.
            if not is_doc:
                for pat, msg in HARDCODED_PATH_PATTERNS:
                    if pat.search(line):
                        findings.append(
                            {
                                "severity": "WARNING",
                                "rule": "hardcoded-user-path",
                                "file": rel_str,
                                "line": lineno,
                                "message": f"{msg}: evita percorsi assoluti legati a un singolo utente.",
                            }
                        )
                        break

            # 4. OS-specific command assumptions.
            if not is_doc:
                for pat, msg in OS_CMD_PATTERNS:
                    if pat.search(line):
                        findings.append(
                            {
                                "severity": "WARNING",
                                "rule": "os-specific-command",
                                "file": rel_str,
                                "line": lineno,
                                "message": msg,
                            }
                        )

    # 5. Mixed-platform repo without .gitattributes.
    if (root / ".git").exists() and has_sh and has_win_script and not (root / ".gitattributes").is_file():
        findings.append(
            {
                "severity": "INFO",
                "rule": "missing-gitattributes",
                "file": ".gitattributes",
                "line": 0,
                "message": "Repo con script sia Windows che Linux ma senza .gitattributes per bloccare LF/CRLF.",
            }
        )

    errors = sum(1 for f in findings if f["severity"] == "ERROR")
    warnings = sum(1 for f in findings if f["severity"] == "WARNING")
    infos = sum(1 for f in findings if f["severity"] == "INFO")

    return {
        "root": str(root.resolve()),
        "filesScanned": files_scanned,
        "fixedCrlfFiles": fixed_files,
        "summary": {"errors": errors, "warnings": warnings, "info": infos},
        "findings": findings,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Controlla la portabilità Windows/Linux/macOS di un progetto.")
    parser.add_argument("target", nargs="?", default=".", help="Cartella del progetto da scansionare")
    parser.add_argument("--json", action="store_true", help="Stampa output in formato JSON")
    parser.add_argument("--include-docs", action="store_true", help="Includi anche file .md/.rst/.txt")
    parser.add_argument("--fix-crlf", action="store_true", help="Converte automaticamente CRLF -> LF negli script Unix")
    args = parser.parse_args()

    target = Path(args.target).expanduser().resolve()
    if not target.is_dir():
        print(f"Errore: cartella non trovata: {target}", file=sys.stderr)
        return 2

    report = scan_project(target, include_docs=args.include_docs, fix_crlf=args.fix_crlf)

    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        s = report["summary"]
        print(f"Portability check: {report['root']}")
        print(
            f"File scansionati: {report['filesScanned']} | "
            f"Errori: {s['errors']} | Warning: {s['warnings']} | Info: {s['info']}"
        )
        if report["fixedCrlfFiles"]:
            print(f"CRLF corretti in LF: {', '.join(report['fixedCrlfFiles'])}")
        for item in report["findings"]:
            loc = f"{item['file']}:{item['line']}" if item["line"] else item["file"]
            print(f"  [{item['severity']}] {loc} ({item['rule']}) - {item['message']}")
        if not report["findings"]:
            print("  Nessun problema di portabilità rilevato.")

    return 1 if report["summary"]["errors"] > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
