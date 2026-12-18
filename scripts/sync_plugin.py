"""Cross-platform Git auto-sync hook (SessionStart) and CLI helper for Engineering Toolkit.

Modes:
  - hook   : Used by Antigravity `SessionStart` hook. Runs a fast, throttled,
             non-interactive `git pull --rebase --autostash` (fail-open offline,
             auto-aborts rebase on conflict to never leave broken plugin files).
  - pull   : Manual pull (`git pull --rebase --autostash`).
  - push   : Stage changes, pull --rebase --autostash, commit, and push.
  - status : Show git sync state, branch, HEAD, and active `config.local.json`.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = PLUGIN_ROOT / "config.json"
LOCAL_CONFIG_PATH = PLUGIN_ROOT / "config.local.json"
STATE_DIR = PLUGIN_ROOT / ".state"
SYNC_STATE_FILE = STATE_DIR / "last_sync.json"

DEFAULT_SYNC_CONFIG: dict[str, Any] = {
    "autoPullOnSessionStart": True,
    "minPullIntervalSeconds": 120,
    "timeoutSeconds": 6,
    "remote": "origin",
    "branch": "main",
}


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(merged.get(k), dict):
            merged[k] = _deep_merge(merged[k], v)
        else:
            merged[k] = v
    return merged


def load_sync_config() -> dict[str, Any]:
    raw_cfg: dict[str, Any] = {}
    for path in (CONFIG_PATH, LOCAL_CONFIG_PATH):
        try:
            if path.is_file():
                data = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    raw_cfg = _deep_merge(raw_cfg, data)
        except Exception:
            pass
    sync_cfg = dict(DEFAULT_SYNC_CONFIG)
    if isinstance(raw_cfg.get("sync"), dict):
        sync_cfg.update(raw_cfg["sync"])
    return sync_cfg


def resolve_git_binary() -> str | None:
    found = shutil.which("git")
    if found:
        return found
    if os.name == "nt":
        candidates = [
            Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Git" / "cmd" / "git.exe",
            Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Git" / "cmd" / "git.exe",
            Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Git" / "cmd" / "git.exe",
        ]
    else:
        candidates = [
            Path("/usr/bin/git"),
            Path("/usr/local/bin/git"),
            Path("/opt/homebrew/bin/git"),
        ]
    for cand in candidates:
        if cand.is_file():
            return str(cand)
    return None


def _git_env() -> dict[str, str]:
    env = dict(os.environ)
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["GCM_INTERACTIVE"] = "never"
    if os.name == "nt":
        extra_dirs = [
            str(Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Git" / "cmd"),
            str(Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "GitHub CLI"),
        ]
        current_path = env.get("PATH", "")
        missing = [d for d in extra_dirs if Path(d).is_dir() and d.lower() not in current_path.lower()]
        if missing:
            env["PATH"] = ";".join(missing) + (";" + current_path if current_path else "")
    return env


def run_git(
    git_bin: str,
    args: list[str],
    timeout_s: int = 15,
    cwd: Path | None = None,
) -> subprocess.CompletedProcess[str]:
    kwargs: dict[str, Any] = {
        "cwd": str(cwd or PLUGIN_ROOT),
        "env": _git_env(),
        "capture_output": True,
        "text": True,
        "encoding": "utf-8",
        "errors": "replace",
        "timeout": max(1, timeout_s),
    }
    if os.name == "nt":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return subprocess.run([git_bin, *args], **kwargs)


def _read_last_sync_epoch() -> float:
    try:
        if SYNC_STATE_FILE.is_file():
            data = json.loads(SYNC_STATE_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return float(data.get("lastPullEpoch") or 0.0)
    except Exception:
        pass
    return 0.0


def _write_last_sync_state(status: str, head: str = "") -> None:
    try:
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        SYNC_STATE_FILE.write_text(
            json.dumps(
                {"lastPullEpoch": time.time(), "lastStatus": status, "head": head},
                ensure_ascii=True,
            ),
            encoding="utf-8",
        )
    except OSError:
        pass


def _is_rebase_in_progress(repo_dir: Path) -> bool:
    git_dir = repo_dir / ".git"
    return (git_dir / "rebase-merge").exists() or (git_dir / "rebase-apply").exists()


def perform_pull(
    cfg: dict[str, Any],
    repo_dir: Path = PLUGIN_ROOT,
    respect_throttle: bool = False,
) -> dict[str, Any]:
    if not (repo_dir / ".git").exists():
        return {"status": "not_git_repo"}

    if respect_throttle:
        min_interval = int(cfg.get("minPullIntervalSeconds") or 120)
        if min_interval > 0 and (time.time() - _read_last_sync_epoch()) < min_interval:
            return {"status": "throttled"}

    git_bin = resolve_git_binary()
    if not git_bin:
        return {"status": "no_git"}

    remote = str(cfg.get("remote") or "origin")
    branch = str(cfg.get("branch") or "main")
    timeout_s = int(cfg.get("timeoutSeconds") or 6)

    try:
        before_proc = run_git(git_bin, ["rev-parse", "--short", "HEAD"], timeout_s=5, cwd=repo_dir)
        before_sha = before_proc.stdout.strip() if before_proc.returncode == 0 else ""

        pull_proc = run_git(
            git_bin,
            ["pull", "--rebase", "--autostash", remote, branch],
            timeout_s=timeout_s,
            cwd=repo_dir,
        )
    except subprocess.TimeoutExpired:
        _write_last_sync_state("timeout")
        return {"status": "timeout"}
    except Exception as exc:
        _write_last_sync_state("error")
        return {"status": "error", "detail": str(exc)}

    if pull_proc.returncode != 0:
        conflict = False
        if _is_rebase_in_progress(repo_dir):
            conflict = True
            try:
                run_git(git_bin, ["rebase", "--abort"], timeout_s=5, cwd=repo_dir)
            except Exception:
                pass
        _write_last_sync_state("conflict" if conflict else "offline_or_error", before_sha)
        return {
            "status": "conflict" if conflict else "failed",
            "stderr": (pull_proc.stderr or pull_proc.stdout or "").strip(),
        }

    after_proc = run_git(git_bin, ["rev-parse", "--short", "HEAD"], timeout_s=5, cwd=repo_dir)
    after_sha = after_proc.stdout.strip() if after_proc.returncode == 0 else before_sha
    _write_last_sync_state("ok", after_sha)

    if before_sha and after_sha and before_sha != after_sha:
        cnt_proc = run_git(
            git_bin,
            ["rev-list", "--count", f"{before_sha}..{after_sha}"],
            timeout_s=5,
            cwd=repo_dir,
        )
        commit_count = int(cnt_proc.stdout.strip()) if cnt_proc.returncode == 0 and cnt_proc.stdout.strip().isdigit() else 1
        return {
            "status": "updated",
            "before": before_sha,
            "after": after_sha,
            "commits": commit_count,
        }

    return {"status": "up_to_date", "head": after_sha}


def handle_session_start_hook() -> dict[str, Any]:
    cfg = load_sync_config()
    if not bool(cfg.get("autoPullOnSessionStart", True)):
        return {}

    res = perform_pull(cfg, repo_dir=PLUGIN_ROOT, respect_throttle=True)
    status = res.get("status")

    if status == "updated":
        commits = int(res.get("commits") or 1)
        count_label = "1 nuovo commit" if commits == 1 else f"{commits} nuovi commit"
        md = (
            f"🔄 **engineering-toolkit aggiornato** da GitHub "
            f"(`{res.get('before')}` → `{res.get('after')}`, {count_label})."
        )
        return {
            "injectSteps": [
                {
                    "systemMessage": {
                        "systemMessage": "",
                        "metadata": {"user_markdown": md},
                    }
                }
            ]
        }

    if status == "conflict":
        md = (
            "⚠️ **engineering-toolkit:** conflitto Git rilevato durante l'auto-pull "
            "(rebase annullato in sicurezza). Esegui `python scripts/sync_plugin.py status` per risolvere."
        )
        return {
            "injectSteps": [
                {
                    "systemMessage": {
                        "systemMessage": "",
                        "metadata": {"user_markdown": md},
                    }
                }
            ]
        }

    return {}


def perform_push(cfg: dict[str, Any], message: str, repo_dir: Path = PLUGIN_ROOT) -> int:
    git_bin = resolve_git_binary()
    if not git_bin:
        print("Errore: git non trovato nel PATH.", file=sys.stderr)
        return 1
    if not (repo_dir / ".git").exists():
        print(f"Errore: {repo_dir} non è un repository Git.", file=sys.stderr)
        return 1

    remote = str(cfg.get("remote") or "origin")
    branch = str(cfg.get("branch") or "main")

    # 1. Stage all local changes
    add_proc = run_git(git_bin, ["add", "-A"], timeout_s=15, cwd=repo_dir)
    if add_proc.returncode != 0:
        print(add_proc.stderr.strip(), file=sys.stderr)
        return add_proc.returncode

    # 2. Check if there are staged changes to commit
    diff_proc = run_git(git_bin, ["diff", "--cached", "--quiet"], timeout_s=10, cwd=repo_dir)
    has_staged = diff_proc.returncode == 1
    if has_staged:
        commit_msg = message.strip() or "chore: sync engineering-toolkit updates"
        cm_proc = run_git(git_bin, ["commit", "-m", commit_msg], timeout_s=15, cwd=repo_dir)
        if cm_proc.returncode != 0:
            print((cm_proc.stderr or cm_proc.stdout).strip(), file=sys.stderr)
            return cm_proc.returncode
        print(f"[OK] Commit creato: {commit_msg}")
    else:
        print("[INFO] Nessuna nuova modifica locale da committare.")

    # 3. Pull with rebase to integrate updates from other devices
    pull_proc = run_git(
        git_bin,
        ["pull", "--rebase", "--autostash", remote, branch],
        timeout_s=30,
        cwd=repo_dir,
    )
    if pull_proc.returncode != 0:
        if _is_rebase_in_progress(repo_dir):
            run_git(git_bin, ["rebase", "--abort"], timeout_s=5, cwd=repo_dir)
            print("Errore: conflitto durante pull --rebase (annullato in sicurezza).", file=sys.stderr)
        else:
            print((pull_proc.stderr or pull_proc.stdout).strip(), file=sys.stderr)
        return pull_proc.returncode

    # 4. Push to remote
    push_proc = run_git(git_bin, ["push", remote, branch], timeout_s=30, cwd=repo_dir)
    if push_proc.returncode != 0:
        print((push_proc.stderr or push_proc.stdout).strip(), file=sys.stderr)
        return push_proc.returncode

    head_proc = run_git(git_bin, ["rev-parse", "--short", "HEAD"], timeout_s=5, cwd=repo_dir)
    head = head_proc.stdout.strip() if head_proc.returncode == 0 else ""
    _write_last_sync_state("pushed", head)
    print(f"[OK] Sincronizzato su {remote}/{branch} (HEAD: {head}).")
    return 0


def perform_status(cfg: dict[str, Any], repo_dir: Path = PLUGIN_ROOT) -> int:
    git_bin = resolve_git_binary()
    if not git_bin:
        print("git non trovato nel PATH.")
        return 1
    if not (repo_dir / ".git").exists():
        print(f"{repo_dir} non è un repository Git.")
        return 1

    branch_proc = run_git(git_bin, ["branch", "--show-current"], timeout_s=5, cwd=repo_dir)
    head_proc = run_git(git_bin, ["log", "-1", "--oneline"], timeout_s=5, cwd=repo_dir)
    st_proc = run_git(git_bin, ["status", "--short"], timeout_s=5, cwd=repo_dir)
    remote_proc = run_git(git_bin, ["remote", "get-url", str(cfg.get("remote") or "origin")], timeout_s=5, cwd=repo_dir)

    print(f"Plugin: {repo_dir}")
    print(f"Remote: {remote_proc.stdout.strip() or '(nessuno)'}")
    print(f"Branch: {branch_proc.stdout.strip()} | HEAD: {head_proc.stdout.strip()}")
    print(f"config.local.json: {'attivo' if LOCAL_CONFIG_PATH.is_file() else 'non presente'}")
    print(f"Auto-pull SessionStart: {cfg.get('autoPullOnSessionStart', True)}")
    changes = st_proc.stdout.strip()
    print("Modifiche locali:\n" + (changes if changes else "  (nessuna, working tree pulito)"))
    return 0


def main() -> None:
    if len(sys.argv) >= 2 and sys.argv[1].lower() == "hook":
        try:
            _ = sys.stdin.buffer.read()
        except Exception:
            pass
        try:
            result = handle_session_start_hook()
        except Exception:
            result = {}
        print(json.dumps(result, ensure_ascii=True))
        return

    parser = argparse.ArgumentParser(description="Engineering Toolkit Git sync helper")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("pull", help="Scarica gli ultimi aggiornamenti (git pull --rebase --autostash)")
    p_push = sub.add_parser("push", help="Stage, commit, pull --rebase e push delle modifiche locali")
    p_push.add_argument("-m", "--message", default="", help="Messaggio di commit")
    sub.add_parser("status", help="Mostra stato Git e configurazione sync")

    args = parser.parse_args()
    cfg = load_sync_config()

    if args.cmd == "pull":
        res = perform_pull(cfg, repo_dir=PLUGIN_ROOT, respect_throttle=False)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        sys.exit(0 if res.get("status") in {"ok", "up_to_date", "updated"} else 1)
    elif args.cmd == "push":
        sys.exit(perform_push(cfg, message=args.message, repo_dir=PLUGIN_ROOT))
    elif args.cmd == "status":
        sys.exit(perform_status(cfg, repo_dir=PLUGIN_ROOT))


if __name__ == "__main__":
    main()
