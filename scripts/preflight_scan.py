"""Zero-dependency pre-delivery / pre-push scanner for Engineering Toolkit."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = PLUGIN_ROOT / "config.json"
LOCAL_CONFIG_PATH = PLUGIN_ROOT / "config.local.json"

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

JUNK_NAMES = {".ds_store", "thumbs.db", "desktop.ini"}
JUNK_EXTENSIONS = {".tmp", ".bak", ".orig", ".swp", ".swo", ".log"}

SECRET_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP )?PRIVATE KEY-----"), "Chiave privata trovata nel file"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "Possibile AWS Access Key ID"),
    (re.compile(r"\bghp_[A-Za-z0-9]{36}\b"), "Possibile GitHub Personal Access Token"),
    (re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"), "Possibile GitHub Fine-Grained Token"),
    (re.compile(r"\bAIza[0-9A-Za-z\-_]{35}\b"), "Possibile Google API Key"),
    (re.compile(r"\bxox[baprs]-[0-9A-Za-z\-]{10,}\b"), "Possibile Slack Token"),
    (
        re.compile(
            r"""(?i)\b(api[_-]?key|secret[_-]?key|client[_-]?secret|access[_-]?token|private[_-]?key|password|passwd)\b\s*[:=]\s*["']([^"'\s]{10,})["']"""
        ),
        "Possibile credenziale o segreto hardcoded",
    ),
]

PLACEHOLDER_TOKENS = (
    "example",
    "sample",
    "placeholder",
    "changeme",
    "your_",
    "your-",
    "dummy",
    "fake",
    "test",
    "xxxx",
    "replace_me",
    "todo",
    "<",
    "${",
)

CRITICAL_MARKER_RE = re.compile(
    r"(?:^|\s)(?:#|//|/\*|<!--|--)\s*[^\n]*\b(" + "|".join(["DO NOT" + " COMMIT", "FIX" + "ME", "HA" + "CK", "XX" + "X"]) + r")\b"
)

HARDCODED_PATH_RE = re.compile(
    r"""([A-Za-z]:[\\/]Users[\\/][^\\/\s"'`]+|(?<![\w~])/home/[a-zA-Z0-9._-]+/|(?<![\w~])/Users/[a-zA-Z0-9._-]+/)"""
)

DOC_EXTENSIONS = {".md", ".rst", ".txt"}


def load_preflight_config() -> tuple[set[str], float]:
    ignore_dirs = set(DEFAULT_IGNORE_DIRS)
    max_mb = 10.0
    for path in (CONFIG_PATH, LOCAL_CONFIG_PATH):
        try:
            if path.is_file():
                cfg = json.loads(path.read_text(encoding="utf-8"))
                pf = cfg.get("preflight", {})
                if isinstance(pf, dict):
                    if isinstance(pf.get("ignoreDirs"), list):
                        ignore_dirs.update(str(d) for d in pf["ignoreDirs"])
                    if pf.get("maxFileSizeMb"):
                        max_mb = float(pf["maxFileSizeMb"])
        except Exception:
            pass
    return ignore_dirs, max_mb


def is_placeholder(value: str) -> bool:
    low = value.lower()
    return any(tok in low for tok in PLACEHOLDER_TOKENS)


def is_probably_binary(raw: bytes) -> bool:
    return b"\x00" in raw[:4096]


def scan_project(root: Path) -> dict[str, Any]:
    ignore_dirs, max_mb = load_preflight_config()
    max_bytes = int(max_mb * 1024 * 1024)

    blockers: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []
    hygiene: list[dict[str, Any]] = []
    files_scanned = 0

    for path in root.rglob("*"):
        if path.is_dir():
            continue
        rel_parts = path.relative_to(root).parts
        if any(part in ignore_dirs for part in rel_parts[:-1]):
            continue

        rel_str = path.relative_to(root).as_posix()
        name_lower = path.name.lower()
        suffix = path.suffix.lower()
        files_scanned += 1

        # 1. Sensitive .env files.
        if name_lower == ".env" or (
            name_lower.startswith(".env.")
            and not any(ok in name_lower for ok in ("example", "sample", "template", "dist"))
        ):
            blockers.append(
                {
                    "rule": "env-file-present",
                    "file": rel_str,
                    "line": 0,
                    "message": "File .env sensibile presente nella directory del progetto (assicurati sia in .gitignore e non committato).",
                }
            )

        # 2. Junk files.
        if name_lower in JUNK_NAMES or suffix in JUNK_EXTENSIONS:
            warnings.append(
                {
                    "rule": "junk-file",
                    "file": rel_str,
                    "line": 0,
                    "message": "File temporaneo, di log o di sistema trovato nel progetto.",
                }
            )

        # 3. File size check.
        try:
            size = path.stat().st_size
        except OSError:
            continue

        if size > max_bytes:
            mb = size / (1024 * 1024)
            warnings.append(
                {
                    "rule": "large-file",
                    "file": rel_str,
                    "line": 0,
                    "message": f"File molto grande ({mb:.1f} MB > {max_mb:.0f} MB): valuta se escluderlo dal repository.",
                }
            )
            continue  # Skip regex scanning on huge files.

        try:
            raw = path.read_bytes()
        except OSError:
            continue

        if is_probably_binary(raw):
            continue

        # 4. CRLF in Unix scripts.
        if (suffix in {".sh", ".bash", ".zsh"} or raw.startswith(b"#!")) and b"\r\n" in raw:
            warnings.append(
                {
                    "rule": "unix-script-crlf",
                    "file": rel_str,
                    "line": 1,
                    "message": "Script Unix con fine riga CRLF (su Linux può fallire).",
                }
            )

        text = raw.decode("utf-8", errors="replace")
        is_doc = suffix in DOC_EXTENSIONS
        lines = text.splitlines()

        for lineno, line in enumerate(lines, start=1):
            # 5. Secrets scan.
            for pat, msg in SECRET_PATTERNS:
                m = pat.search(line)
                if m:
                    if m.lastindex and m.lastindex >= 2 and is_placeholder(m.group(2)):
                        continue
                    blockers.append(
                        {
                            "rule": "possible-secret",
                            "file": rel_str,
                            "line": lineno,
                            "message": msg,
                        }
                    )
                    break

            # 6. Critical markers & hardcoded user paths (skip docs to avoid noise).
            if not is_doc:
                cm = CRITICAL_MARKER_RE.search(line)
                if cm:
                    warnings.append(
                        {
                            "rule": "critical-marker",
                            "file": rel_str,
                            "line": lineno,
                            "message": f"Marker '{cm.group(1)}' trovato nel codice.",
                        }
                    )
                if HARDCODED_PATH_RE.search(line):
                    warnings.append(
                        {
                            "rule": "hardcoded-user-path",
                            "file": rel_str,
                            "line": lineno,
                            "message": "Percorso assoluto legato a un utente rilevato.",
                        }
                    )

    # 7. Repository hygiene checklist.
    for fname, label in (
        ("README.md", "Documentazione principale (README.md)"),
        (".gitignore", "Regole esclusione Git (.gitignore)"),
        (".gitattributes", "Normalizzazione fine riga (.gitattributes)"),
        ("HANDOFF.md", "Registro di handoff (HANDOFF.md)"),
    ):
        present = (root / fname).is_file()
        hygiene.append({"file": fname, "present": present, "label": label})

    if blockers:
        verdict = "BLOCK"
    elif warnings:
        verdict = "WARN"
    else:
        verdict = "PASS"

    return {
        "root": str(root.resolve()),
        "verdict": verdict,
        "filesScanned": files_scanned,
        "counts": {"blockers": len(blockers), "warnings": len(warnings)},
        "blockers": blockers,
        "warnings": warnings,
        "hygiene": hygiene,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Esegue un preflight check statico su un progetto.")
    parser.add_argument("target", nargs="?", default=".", help="Cartella del progetto da controllare")
    parser.add_argument("--json", action="store_true", help="Output JSON strutturato")
    parser.add_argument("--strict", action="store_true", help="Ritorna exit code 1 anche in presenza di warning")
    args = parser.parse_args()

    target = Path(args.target).expanduser().resolve()
    if not target.is_dir():
        print(f"Errore: cartella non trovata: {target}", file=sys.stderr)
        return 2

    report = scan_project(target)

    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(f"Preflight Check: {report['root']}")
        print(
            f"Esito: {report['verdict']} | File scansionati: {report['filesScanned']} | "
            f"Blocker: {report['counts']['blockers']} | Warning: {report['counts']['warnings']}"
        )
        if report["blockers"]:
            print("\nBLOCKER:")
            for b in report["blockers"]:
                loc = f"{b['file']}:{b['line']}" if b["line"] else b["file"]
                print(f"  [BLOCK] {loc} ({b['rule']}) - {b['message']}")
        if report["warnings"]:
            print("\nWARNING:")
            for w in report["warnings"][:30]:
                loc = f"{w['file']}:{w['line']}" if w["line"] else w["file"]
                print(f"  [WARN]  {loc} ({w['rule']}) - {w['message']}")
            if len(report["warnings"]) > 30:
                print(f"  ... e altri {len(report['warnings']) - 30} warning")
        print("\nIGIENE REPO:")
        for h in report["hygiene"]:
            mark = "OK" if h["present"] else "MANCANTE"
            print(f"  [{mark}] {h['file']} — {h['label']}")

    if report["verdict"] == "BLOCK":
        return 2
    if args.strict and report["verdict"] == "WARN":
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
