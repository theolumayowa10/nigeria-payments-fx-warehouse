"""Logging: human-readable console plus a JSON-lines file per run.

Every step also lands a row in the etl_step_log table (see landing.py), so a
run can be audited from SQL as well as from the log file.
"""
from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path


class JsonLineFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        extra = getattr(record, "ctx", None)
        if extra:
            payload.update(extra)
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def setup_logging(log_dir: Path, run_id: str, level: int = logging.INFO) -> Path:
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / f"etl_{run_id}.jsonl"
    root = logging.getLogger("ngpay")
    root.setLevel(level)
    root.handlers.clear()
    console = logging.StreamHandler(sys.stderr)
    console.setFormatter(logging.Formatter("%(asctime)s %(levelname)-7s %(name)s: %(message)s", "%H:%M:%S"))
    fileh = logging.FileHandler(log_path, encoding="utf-8")
    fileh.setFormatter(JsonLineFormatter())
    root.addHandler(console)
    root.addHandler(fileh)
    root.propagate = False
    return log_path


def log(logger: logging.Logger, level: int, msg: str, **ctx) -> None:
    """Log with structured context that lands in the JSON file."""
    logger.log(level, msg + (" | " + ", ".join(f"{k}={v}" for k, v in ctx.items()) if ctx else ""), extra={"ctx": ctx})
