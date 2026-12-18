"""Unified PreInvocation / PostInvocation hook for Engineering Toolkit.

- PreInvocation (invocationNum == 0):
  1. Optional hard guard if context >= compactThresholdTokens and blockAboveCompactThreshold is true.
  2. Captures pre-turn epoch + `agy usage --json` snapshot.
  3. Shows an instant inline time estimate (`⏱️ Tempo stimato`) at zero context token cost.
- PostInvocation (final response only):
  1. Shows a minimal, easy-to-read 2-number status line:
     - Weekly quota remaining (via `agy usage --json`, or clean local 7-day fallback)
     - Current context size vs 100k `/compact` threshold + real turn duration
  2. Displays a prominent `/compact` alert whenever context >= compactThresholdTokens (default 100,000).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = PLUGIN_ROOT / "config.json"
LOCAL_CONFIG_PATH = PLUGIN_ROOT / "config.local.json"

DEFAULT_CONFIG: dict[str, Any] = {
    "agyPath": "",
    "handoffFilename": "HANDOFF.md",
    "weeklyBudgetTokens": 0,
    "rollingWindowDays": 7,
    "agyTimeoutSeconds": 6,
    "compactThresholdTokens": 100000,
    "blockAboveCompactThreshold": False,
    "showTimeEstimate": True,
}

HEAVY_KEYWORDS = (
    "progetto completo",
    "architettura",
    "refactor completo",
    "tutto il codebase",
    "intera codebase",
    "migra",
    "benchmark",
    "browser",
    "scrape",
    "ricerca approfondita",
    "full stack",
    "end-to-end",
    "e2e",
    "pipeline",
    "deploy",
    "riscrivi tutto",
    "presentazione completa",
)

ACTION_KEYWORDS = (
    "crea",
    "implementa",
    "aggiungi",
    "aggiorna",
    "modifica",
    "scrivi",
    "fix",
    "risolvi",
    "debug",
    "refactor",
    "test",
    "build",
    "script",
    "plugin",
    "skill",
    "hook",
    "api",
    "database",
    "integra",
    "configura",
    "installa",
    "ottimizza",
    "esporta",
    "rimuovi",
    "elimina",
    "unisci",
    "cambia",
    "slide",
    "presentazione",
    "preflight",
    "create",
    "implement",
    "update",
    "edit",
    "write",
    "add",
    "delete",
    "remove",
)


def load_config() -> dict[str, Any]:
    cfg = dict(DEFAULT_CONFIG)
    for path in (CONFIG_PATH, LOCAL_CONFIG_PATH):
        try:
            if path.is_file():
                raw = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    cfg.update(raw)
        except Exception:
            pass
    return cfg


def fmt_num(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def fmt_short_tokens(n: int) -> str:
    """Compact human-readable token count, e.g. 62k, 105k, 1,2M."""
    if n < 1000:
        return str(n)
    if n < 1_000_000:
        return f"{int(round(n / 1000.0))}k"
    return f"{n / 1_000_000.0:.1f}M".replace(".", ",")


def fmt_pct(value: float) -> str:
    if value <= 0:
        return "0%"
    if value < 0.01:
        return "<0,01%"
    if value < 10:
        return f"{value:.2f}%".replace(".", ",")
    return f"{value:.1f}%".replace(".", ",")


def fmt_pct_simple(value: float) -> str:
    """Clean single-glance percentage (integer above 10%, 1 decimal below)."""
    clamped = max(0.0, min(100.0, value))
    if clamped < 10.0 and clamped > 0.0:
        return f"{clamped:.1f}%".replace(".", ",")
    return f"{int(round(clamped))}%"


def fmt_duration_sec(seconds: float) -> str:
    secs = max(1, int(round(seconds)))
    if secs < 60:
        return f"{secs}s"
    mins, rem = divmod(secs, 60)
    if rem == 0:
        return f"{mins}m"
    return f"{mins}m {rem}s"


def _round_est(seconds: float) -> int:
    if seconds < 20:
        return max(5, int(round(seconds / 5.0) * 5))
    if seconds < 90:
        return int(round(seconds / 5.0) * 5)
    return int(round(seconds / 15.0) * 15)


def fmt_duration_range(low_s: float, high_s: float) -> str:
    lo = _round_est(low_s)
    hi = max(lo + 5, _round_est(high_s))
    if hi < 60:
        return f"~{lo}–{hi}s"
    if lo < 60:
        hi_min = round(hi / 60.0, 1)
        hi_str = f"{hi_min:.0f} min" if hi_min.is_integer() else f"{str(hi_min).replace('.', ',')} min"
        return f"~{lo}s–{hi_str}"
    lo_min = max(1, int(round(lo / 60.0)))
    hi_min = max(lo_min + 1, int(round(hi / 60.0)))
    return f"~{lo_min}–{hi_min} min"


def clean_user_input(raw_input: str) -> str:
    text = (raw_input or "").strip()
    m = re.search(r"<USER_REQUEST>\s*(.*?)\s*</USER_REQUEST>", text, flags=re.DOTALL)
    if m:
        text = m.group(1).strip()
    return text


def estimate_turn_duration(
    user_input: str,
    context_tokens: int,
    model_name: str,
) -> tuple[str, str]:
    text = clean_user_input(user_input)
    lower = text.lower()
    words = re.findall(r"\b\w+\b", lower)
    word_count = len(words)

    has_heavy = any(k in lower for k in HEAVY_KEYWORDS)
    action_hits = sum(1 for k in ACTION_KEYWORDS if re.search(rf"\b{re.escape(k)}", lower))
    has_multi_clauses = any(sep in lower for sep in (" e ", " poi ", " inoltre ", ";", "\n"))

    if has_heavy or word_count >= 90 or (action_hits >= 3 and word_count >= 30):
        lo, hi = 90.0, 210.0
        label = "task complesso multi-step"
    elif action_hits >= 1:
        if word_count >= 25 or (action_hits >= 2) or has_multi_clauses:
            lo, hi = 35.0, 85.0
            label = "modifica e verifica"
        else:
            lo, hi = 20.0, 45.0
            label = "modifica mirata"
    elif word_count <= 18:
        lo, hi = 5.0, 15.0
        label = "risposta rapida"
    else:
        lo, hi = 12.0, 30.0
        label = "analisi / spiegazione"

    m = (model_name or "").lower()
    if any(tok in m for tok in ("xhigh", "extra")):
        mult = 1.35
    elif any(tok in m for tok in ("high", "neon")):
        mult = 1.15
    elif any(tok in m for tok in ("flash", "hydrogen", "low", "lite")):
        mult = 0.75
    else:
        mult = 1.0

    lo *= mult
    hi *= mult

    if context_tokens >= 150_000:
        lo += 12.0
        hi += 25.0
    elif context_tokens >= 80_000:
        lo += 5.0
        hi += 12.0

    return fmt_duration_range(lo, hi), label


def resolve_agy_binary(cfg: dict[str, Any]) -> str | None:
    configured = str(cfg.get("agyPath") or "").strip()
    if configured:
        p = Path(configured).expanduser()
        if p.is_file():
            return str(p)

    found = shutil.which("agy")
    if found:
        return found

    if os.name == "nt":
        candidates = [
            Path(os.environ.get("LOCALAPPDATA", "")) / "agy" / "bin" / "agy.exe",
            Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "antigravity" / "agy.exe",
            Path.home() / ".antigravity" / "bin" / "agy.exe",
            Path(os.environ.get("APPDATA", "")) / "npm" / "agy.cmd",
        ]
    else:
        candidates = [
            Path.home() / ".local" / "bin" / "agy",
            Path.home() / ".agy" / "bin" / "agy",
            Path.home() / ".antigravity" / "bin" / "agy",
            Path("/opt/homebrew/bin/agy"),
            Path("/usr/local/bin/agy"),
        ]
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    return None


def fetch_agy_usage_json(agy_bin: str, timeout_s: int) -> dict[str, Any] | list[Any] | None:
    kwargs: dict[str, Any] = {
        "capture_output": True,
        "text": True,
        "timeout": max(1, timeout_s),
        "encoding": "utf-8",
        "errors": "replace",
    }
    if os.name == "nt":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)

    try:
        proc = subprocess.run([agy_bin, "usage", "--json"], **kwargs)
    except Exception:
        return None

    if proc.returncode != 0 or not proc.stdout.strip():
        return None

    text = proc.stdout.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        if start != -1:
            try:
                return json.loads(text[start:])
            except json.JSONDecodeError:
                return None
    return None


def _to_float(val: Any) -> float | None:
    if isinstance(val, bool) or val is None:
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def _extract_window_metrics(obj: dict[str, Any]) -> dict[str, Any] | None:
    used_pct: float | None = None
    remaining_pct: float | None = None

    for key in ("used_pct", "usedPct", "used_percent", "usedPercent"):
        v = _to_float(obj.get(key))
        if v is not None:
            used_pct = v
            break

    if used_pct is None:
        for key in ("used_fraction", "usedFraction"):
            v = _to_float(obj.get(key))
            if v is not None:
                used_pct = v * 100.0 if v <= 1.0 else v
                break

    for key in ("remaining_pct", "remainingPct", "remaining_percent", "remainingPercent"):
        v = _to_float(obj.get(key))
        if v is not None:
            remaining_pct = v
            break

    if remaining_pct is None:
        for key in ("remaining_fraction", "remainingFraction"):
            v = _to_float(obj.get(key))
            if v is not None:
                remaining_pct = v * 100.0 if v <= 1.0 else v
                break

    if used_pct is None and remaining_pct is not None:
        used_pct = max(0.0, min(100.0, 100.0 - remaining_pct))
    elif remaining_pct is None and used_pct is not None:
        remaining_pct = max(0.0, min(100.0, 100.0 - used_pct))

    if used_pct is None:
        return None

    resets_at = (
        obj.get("resets_at")
        or obj.get("reset_time")
        or obj.get("resetAt")
        or obj.get("resetTime")
        or ""
    )
    return {
        "used_pct": round(used_pct, 4),
        "remaining_pct": round(remaining_pct if remaining_pct is not None else 100.0 - used_pct, 4),
        "resets_at": str(resets_at) if resets_at else "",
    }


def _is_weekly_window(window: dict[str, Any], key_hint: str = "") -> bool:
    tokens = " ".join(
        str(window.get(k) or "")
        for k in ("name", "label", "type", "window", "period", "id", "bucket", "interval")
    ).lower()
    combined = f"{key_hint.lower()} {tokens}"
    if any(marker in combined for marker in ("week", "7d", "7-day", "7_day", "168h")):
        return True
    for dur_key in ("duration_seconds", "durationSeconds", "window_seconds", "windowSeconds"):
        d = _to_float(window.get(dur_key))
        if d is not None and 500_000 <= d <= 700_000:
            return True
    return False


def _extract_weekly_from_group(group: dict[str, Any]) -> dict[str, Any] | None:
    for direct_key in ("weekly", "weekly_quota", "weeklyQuota", "week"):
        val = group.get(direct_key)
        if isinstance(val, dict):
            metrics = _extract_window_metrics(val)
            if metrics:
                return metrics

    for flat_rem in ("weekly_remaining_fraction", "weeklyRemainingFraction"):
        v = _to_float(group.get(flat_rem))
        if v is not None:
            rem = v * 100.0 if v <= 1.0 else v
            return {
                "used_pct": round(max(0.0, min(100.0, 100.0 - rem)), 4),
                "remaining_pct": round(rem, 4),
                "resets_at": str(group.get("weekly_resets_at") or group.get("weeklyResetAt") or ""),
            }
    for flat_used in ("weekly_used_pct", "weeklyUsedPct"):
        v = _to_float(group.get(flat_used))
        if v is not None:
            return {
                "used_pct": round(v, 4),
                "remaining_pct": round(max(0.0, min(100.0, 100.0 - v)), 4),
                "resets_at": str(group.get("weekly_resets_at") or group.get("weeklyResetAt") or ""),
            }

    for list_key in ("windows", "buckets", "quotas", "limits", "rate_limits", "rateLimits"):
        container = group.get(list_key)
        if isinstance(container, list):
            for item in container:
                if isinstance(item, dict) and _is_weekly_window(item):
                    metrics = _extract_window_metrics(item)
                    if metrics:
                        return metrics
        elif isinstance(container, dict):
            for k, item in container.items():
                if isinstance(item, dict) and _is_weekly_window(item, key_hint=str(k)):
                    metrics = _extract_window_metrics(item)
                    if metrics:
                        return metrics

    if _is_weekly_window(group):
        return _extract_window_metrics(group)
    return None


def _model_family(model_name: str) -> str:
    m = (model_name or "").lower()
    if any(tok in m for tok in ("claude", "anthropic", "gpt", "openai", "o1", "o3", "o4")):
        return "third_party"
    return "gemini"


def _group_matches_family(group: dict[str, Any], family: str) -> bool:
    label = " ".join(
        str(group.get(k) or "")
        for k in ("name", "group", "id", "label", "pool", "modelGroup", "model_group")
    ).lower()
    if family == "third_party":
        return any(tok in label for tok in ("claude", "gpt", "third", "partner", "anthropic", "openai"))
    return "gemini" in label or "google" in label


def _is_five_hour_window(window: dict[str, Any], key_hint: str = "") -> bool:
    tokens = " ".join(
        str(window.get(k) or "")
        for k in ("name", "label", "type", "window", "period", "id", "bucket", "interval")
    ).lower()
    combined = f"{key_hint.lower()} {tokens}"
    if any(
        marker in combined
        for marker in ("5h", "5-hour", "5_hour", "5 hour", "five hour", "five-hour", "five_hour")
    ):
        return True
    for dur_key in ("duration_seconds", "durationSeconds", "window_seconds", "windowSeconds"):
        d = _to_float(window.get(dur_key))
        if d is not None and 15_000 <= d <= 21_600:
            return True
    return False


def _extract_five_hour_from_group(group: dict[str, Any]) -> dict[str, Any] | None:
    for direct_key in ("five_hour", "fiveHour", "5h", "short_term", "shortTerm"):
        val = group.get(direct_key)
        if isinstance(val, dict):
            metrics = _extract_window_metrics(val)
            if metrics:
                return metrics

    for flat_rem in ("five_hour_remaining_fraction", "fiveHourRemainingFraction"):
        v = _to_float(group.get(flat_rem))
        if v is not None:
            rem = v * 100.0 if v <= 1.0 else v
            return {
                "used_pct": round(max(0.0, min(100.0, 100.0 - rem)), 4),
                "remaining_pct": round(rem, 4),
                "resets_at": str(group.get("five_hour_resets_at") or group.get("fiveHourResetAt") or ""),
            }
    for flat_used in ("five_hour_used_pct", "fiveHourUsedPct"):
        v = _to_float(group.get(flat_used))
        if v is not None:
            return {
                "used_pct": round(v, 4),
                "remaining_pct": round(max(0.0, min(100.0, 100.0 - v)), 4),
                "resets_at": str(group.get("five_hour_resets_at") or group.get("fiveHourResetAt") or ""),
            }

    for list_key in ("windows", "buckets", "quotas", "limits", "rate_limits", "rateLimits"):
        container = group.get(list_key)
        if isinstance(container, list):
            for item in container:
                if isinstance(item, dict) and _is_five_hour_window(item):
                    metrics = _extract_window_metrics(item)
                    if metrics:
                        return metrics
        elif isinstance(container, dict):
            for k, item in container.items():
                if isinstance(item, dict) and _is_five_hour_window(item, key_hint=str(k)):
                    metrics = _extract_window_metrics(item)
                    if metrics:
                        return metrics

    if _is_five_hour_window(group):
        return _extract_window_metrics(group)
    return None


def _extract_quota_by_extractor(
    raw: dict[str, Any] | list[Any] | None,
    model_name: str,
    extractor: Any,
) -> dict[str, Any] | None:
    if raw is None:
        return None

    root: Any = raw
    if isinstance(root, dict):
        if isinstance(root.get("command"), dict) and isinstance(root["command"].get("data"), (dict, list)):
            root = root["command"]["data"]
        elif isinstance(root.get("data"), (dict, list)):
            root = root["data"]

    groups: list[dict[str, Any]] = []
    if isinstance(root, list):
        groups = [g for g in root if isinstance(g, dict)]
    elif isinstance(root, dict):
        for key in ("groups", "pools", "modelGroups", "model_groups", "buckets", "quotas", "models"):
            val = root.get(key)
            if isinstance(val, list):
                groups = [g for g in val if isinstance(g, dict)]
                break
        if not groups:
            return extractor(root)

    if not groups:
        return None

    family = _model_family(model_name)
    for group in groups:
        if _group_matches_family(group, family):
            metrics = extractor(group)
            if metrics:
                metrics["group"] = str(group.get("name") or group.get("group") or group.get("label") or family)
                return metrics

    for group in groups:
        metrics = extractor(group)
        if metrics:
            metrics["group"] = str(group.get("name") or group.get("group") or group.get("label") or "")
            return metrics
    return None


def extract_weekly_quota(raw: dict[str, Any] | list[Any] | None, model_name: str) -> dict[str, Any] | None:
    return _extract_quota_by_extractor(raw, model_name, _extract_weekly_from_group)


def extract_five_hour_quota(raw: dict[str, Any] | list[Any] | None, model_name: str) -> dict[str, Any] | None:
    return _extract_quota_by_extractor(raw, model_name, _extract_five_hour_from_group)


def get_scratch_dir(payload: dict[str, Any]) -> Path:
    artifact_dir = str(payload.get("artifactDirectoryPath") or "").strip()
    if artifact_dir:
        scratch = Path(artifact_dir) / "scratch"
    else:
        scratch = PLUGIN_ROOT / ".state"
    scratch.mkdir(parents=True, exist_ok=True)
    return scratch


def parse_iso_utc(ts: str) -> datetime | None:
    if not ts:
        return None
    try:
        cleaned = ts.strip()
        if cleaned.endswith("Z"):
            cleaned = cleaned[:-1] + "+00:00"
        dt = datetime.fromisoformat(cleaned)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def read_transcript_entries(path: Path) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    try:
        with path.open("r", encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                    if isinstance(obj, dict):
                        entries.append(obj)
                except json.JSONDecodeError:
                    continue
    except OSError:
        return []
    return entries


def get_latest_context_tokens(transcript_str: str) -> int:
    if not transcript_str:
        return 0
    path = Path(transcript_str)
    if not path.is_file():
        return 0
    last_ctx = 0
    try:
        with path.open("r", encoding="utf-8", errors="replace") as f:
            for line in f:
                if '"PLANNER_RESPONSE"' not in line:
                    continue
                try:
                    entry = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if entry.get("type") != "PLANNER_RESPONSE":
                    continue
                last_ctx = int(entry.get("input_tokens") or 0) + int(entry.get("cache_read_tokens") or 0)
    except OSError:
        return 0
    return last_ctx


def find_brain_root(transcript_path: Path) -> Path | None:
    for parent in transcript_path.parents:
        if parent.name.lower() == "brain":
            return parent
    fallback = Path.home() / ".gemini" / "antigravity" / "brain"
    return fallback if fallback.is_dir() else None


def compute_rolling_week_tokens(
    transcript_path: Path,
    window_days: int,
    current_turn_total: int,
) -> tuple[int, int]:
    brain_root = find_brain_root(transcript_path)
    if brain_root is None or not brain_root.is_dir():
        return current_turn_total, 1

    now_utc = datetime.now(timezone.utc)
    cutoff = now_utc - timedelta(days=max(1, window_days))
    cutoff_epoch = cutoff.timestamp() - 120.0

    week_total = 0
    conv_count = 0
    seen_current = False
    try:
        current_resolved = transcript_path.resolve()
    except OSError:
        current_resolved = transcript_path

    try:
        candidates = list(brain_root.glob("*/.system_generated/logs/transcript.jsonl"))
    except OSError:
        return current_turn_total, 1

    for tpath in candidates:
        try:
            is_current = tpath.resolve() == current_resolved
            stat = tpath.stat()
        except OSError:
            continue
        if not is_current and stat.st_mtime < cutoff_epoch:
            continue

        conv_tokens = 0
        try:
            with tpath.open("r", encoding="utf-8", errors="replace") as f:
                for line in f:
                    if '"PLANNER_RESPONSE"' not in line:
                        continue
                    try:
                        entry = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if entry.get("type") != "PLANNER_RESPONSE":
                        continue
                    dt = parse_iso_utc(str(entry.get("created_at") or ""))
                    if dt is not None and dt < cutoff:
                        continue
                    inp = int(entry.get("input_tokens") or 0)
                    cache = int(entry.get("cache_read_tokens") or 0)
                    out = int(entry.get("output_tokens") or 0)
                    conv_tokens += inp + cache + out
        except OSError:
            continue

        if is_current:
            seen_current = True
            conv_tokens = max(conv_tokens, current_turn_total)

        if conv_tokens > 0:
            week_total += conv_tokens
            conv_count += 1

    if not seen_current:
        week_total += current_turn_total
        conv_count += 1

    if week_total < current_turn_total:
        week_total = current_turn_total
        conv_count = max(1, conv_count)

    return week_total, conv_count


def handle_pre_invocation(payload: dict[str, Any], cfg: dict[str, Any]) -> dict[str, Any]:
    if int(payload.get("invocationNum") or 0) != 0:
        return {}

    transcript_str = str(payload.get("transcriptPath") or "").strip()
    latest_ctx = get_latest_context_tokens(transcript_str)
    compact_threshold = int(cfg.get("compactThresholdTokens") or 0)
    block_above = bool(cfg.get("blockAboveCompactThreshold", False))

    if block_above and compact_threshold > 0 and latest_ctx >= compact_threshold:
        return {
            "injectSteps": [
                {
                    "errorMessage": {
                        "userMessage": (
                            f"Contesto a {fmt_short_tokens(latest_ctx)} token "
                            f"(soglia: {fmt_short_tokens(compact_threshold)}). "
                            "Esegui /compact prima di inviare la prossima richiesta "
                            "(oppure imposta blockAboveCompactThreshold: false in config.json)."
                        )
                    }
                }
            ],
            "terminationBehavior": "terminate",
        }

    scratch = get_scratch_dir(payload)
    pre_file = scratch / ".eng_toolkit_pre.json"
    model_name = str(payload.get("modelName") or "")
    agy_bin = resolve_agy_binary(cfg)

    snapshot: dict[str, Any] = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "epoch": time.time(),
        "modelName": model_name,
        "preContextTokens": latest_ctx,
        "agyAvailable": bool(agy_bin),
        "agyOk": False,
        "rawUsage": None,
    }

    if agy_bin:
        raw = fetch_agy_usage_json(agy_bin, int(cfg.get("agyTimeoutSeconds") or 6))
        if raw is not None:
            snapshot["agyOk"] = True
            snapshot["rawUsage"] = raw

    try:
        pre_file.write_text(json.dumps(snapshot, ensure_ascii=True), encoding="utf-8")
    except OSError:
        pass

    if bool(cfg.get("showTimeEstimate", True)):
        raw_user_input = str(payload.get("lastUserInput") or "")
        cleaned = clean_user_input(raw_user_input)
        if cleaned.lower().startswith("/compact"):
            cleaned = cleaned[len("/compact"):].strip()
        if cleaned and not cleaned.startswith("/"):
            est_range, est_label = estimate_turn_duration(cleaned, latest_ctx, model_name)
            return {
                "injectSteps": [
                    {
                        "systemMessage": {
                            "systemMessage": "",
                            "metadata": {
                                "user_markdown": f"⏱️ **Tempo stimato:** `{est_range}` *({est_label})*",
                            },
                        }
                    }
                ]
            }

    return {}


def handle_post_invocation(payload: dict[str, Any], cfg: dict[str, Any]) -> dict[str, Any]:
    transcript_str = str(payload.get("transcriptPath") or "").strip()
    if not transcript_str:
        return {}

    transcript_path = Path(transcript_str)
    if not transcript_path.is_file():
        return {}

    entries = read_transcript_entries(transcript_path)
    if not entries:
        return {}

    last_planner_idx = -1
    for idx in range(len(entries) - 1, -1, -1):
        if entries[idx].get("type") == "PLANNER_RESPONSE":
            last_planner_idx = idx
            break
    if last_planner_idx == -1:
        return {}

    last_planner = entries[last_planner_idx]
    if last_planner.get("tool_calls"):
        return {}

    scratch = get_scratch_dir(payload)
    state_file = scratch / ".eng_toolkit_state.json"
    step_idx = last_planner.get("step_index")

    try:
        if state_file.is_file():
            prev_state = json.loads(state_file.read_text(encoding="utf-8"))
            if isinstance(prev_state, dict) and prev_state.get("lastReportedStepIdx") == step_idx:
                return {}
    except Exception:
        pass

    last_user_idx = -1
    for idx in range(last_planner_idx - 1, -1, -1):
        if entries[idx].get("type") == "USER_INPUT":
            last_user_idx = idx
            break

    turn_total = 0
    turn_calls = 0
    for idx in range(last_user_idx + 1, len(entries)):
        entry = entries[idx]
        if entry.get("type") != "PLANNER_RESPONSE":
            continue
        turn_total += (
            int(entry.get("input_tokens") or 0)
            + int(entry.get("cache_read_tokens") or 0)
            + int(entry.get("output_tokens") or 0)
        )
        turn_calls += 1

    if turn_calls == 0:
        return {}

    context_tokens = int(last_planner.get("input_tokens") or 0) + int(
        last_planner.get("cache_read_tokens") or 0
    )
    active_model = str(last_planner.get("model") or payload.get("modelName") or "")

    pre_snapshot: dict[str, Any] = {}
    pre_file = scratch / ".eng_toolkit_pre.json"
    if pre_file.is_file():
        try:
            loaded = json.loads(pre_file.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                pre_snapshot = loaded
        except Exception:
            pre_snapshot = {}

    dur_part = ""
    pre_epoch = _to_float(pre_snapshot.get("epoch"))
    if pre_epoch is not None:
        elapsed_s = time.time() - pre_epoch
        if 0.0 <= elapsed_s < 7200.0:
            dur_part = f" · ⏱️ {fmt_duration_sec(elapsed_s)}"

    compact_threshold = int(cfg.get("compactThresholdTokens") or 0)
    ctx_short = fmt_short_tokens(context_tokens)
    if compact_threshold > 0:
        ctx_part = f"**Contesto:** `{ctx_short}/{fmt_short_tokens(compact_threshold)}`"
    else:
        ctx_part = f"**Contesto:** `{ctx_short}`"

    # 1. Primary compact view: official weekly + 5h remaining % via `agy usage --json`.
    quota_part: str | None = None
    agy_bin = resolve_agy_binary(cfg)
    if agy_bin:
        post_raw = fetch_agy_usage_json(agy_bin, int(cfg.get("agyTimeoutSeconds") or 6))
        post_weekly = extract_weekly_quota(post_raw, active_model)
        post_5h = extract_five_hour_quota(post_raw, active_model)
        parts: list[str] = []
        if post_weekly:
            rem_pct = float(post_weekly["remaining_pct"])
            rem_str = fmt_pct_simple(rem_pct)
            pre_weekly = (
                extract_weekly_quota(pre_snapshot.get("rawUsage"), active_model)
                if pre_snapshot.get("agyOk")
                else None
            )
            delta_pct = (
                max(0.0, float(post_weekly["used_pct"]) - float(pre_weekly["used_pct"]))
                if pre_weekly
                else 0.0
            )
            if delta_pct >= 0.05:
                parts.append(f"**Settimana:** `{rem_str} rimasta` (`-{fmt_pct(delta_pct)}`)")
            else:
                parts.append(f"**Settimana:** `{rem_str} rimasta`")
        if post_5h:
            rem_5h_str = fmt_pct_simple(float(post_5h["remaining_pct"]))
            if post_weekly:
                parts.append(f"**5h:** `{rem_5h_str}`")
            else:
                parts.append(f"**5h:** `{rem_5h_str} rimasta`")
        if parts:
            quota_part = " · ".join(parts)

    # 2. Clean fallback when `agy` is unavailable.
    if quota_part is None:
        window_days = int(cfg.get("rollingWindowDays") or 7)
        budget_tokens = int(cfg.get("weeklyBudgetTokens") or 0)
        week_total, _ = compute_rolling_week_tokens(
            transcript_path, window_days=window_days, current_turn_total=turn_total
        )
        if budget_tokens > 0:
            rem_budget = max(0.0, 100.0 - (week_total / budget_tokens * 100.0))
            quota_part = f"**Budget {window_days}gg:** `{fmt_pct_simple(rem_budget)} rimasto`"
        else:
            share_pct = (turn_total / week_total * 100.0) if week_total > 0 else 0.0
            quota_part = f"**Turno:** `{fmt_short_tokens(turn_total)}` (`{fmt_pct(share_pct)}` {window_days}gg)"

    markdown = f"📊 {quota_part} · {ctx_part}{dur_part}"

    # 3. Prominent `/compact` warning above threshold (default 100,000 tokens).
    if compact_threshold > 0 and context_tokens >= compact_threshold:
        markdown += (
            f"\n⚠️ **Contesto oltre {fmt_short_tokens(compact_threshold)}** "
            f"(`{fmt_num(context_tokens)}` token): esegui **`/compact`** prima del prossimo messaggio."
        )

    try:
        state_file.write_text(
            json.dumps({"lastReportedStepIdx": step_idx}, ensure_ascii=True),
            encoding="utf-8",
        )
    except OSError:
        pass

    return {
        "injectSteps": [
            {
                "systemMessage": {
                    "systemMessage": "",
                    "metadata": {
                        "user_markdown": markdown,
                    },
                }
            }
        ]
    }


def main() -> None:
    try:
        raw_bytes = sys.stdin.buffer.read()
        raw_stdin = raw_bytes.decode("utf-8", errors="replace")
        payload = json.loads(raw_stdin) if raw_stdin.strip() else {}
        if not isinstance(payload, dict):
            payload = {}
    except Exception:
        print("{}")
        return

    cfg = load_config()
    mode = sys.argv[1].lower() if len(sys.argv) > 1 else ""
    event_name = str(payload.get("hookEventName") or "").lower()

    try:
        if mode == "pre" or (not mode and event_name == "preinvocation"):
            result = handle_pre_invocation(payload, cfg)
        elif mode == "post" or (not mode and event_name == "postinvocation"):
            result = handle_post_invocation(payload, cfg)
        else:
            result = {}
    except Exception:
        result = {}

    print(json.dumps(result, ensure_ascii=True))


if __name__ == "__main__":
    main()
