"""Report and trace export service (CSV, JSON, and Markdown)."""

import csv
import json
from pathlib import Path
from typing import Any, Optional

from app.core.config import Settings, get_settings


class ReportService:
    """Persists structured JSON traces and CSV/Markdown experiment reports."""

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self.settings = settings or get_settings()
        self.settings.traces_dir.mkdir(parents=True, exist_ok=True)
        self.settings.reports_dir.mkdir(parents=True, exist_ok=True)

    def write_trace_json(self, filename: str, payload: dict[str, Any]) -> Path:
        target = self.settings.traces_dir / filename
        target.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
        return target

    def write_csv(self, filename: str, fieldnames: list[str], rows: list[dict[str, Any]]) -> Path:
        target = self.settings.reports_dir / filename
        with target.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames)
            writer.writeheader()
            for row in rows:
                writer.writerow({k: row.get(k, "") for k in fieldnames})
        return target

    def write_markdown(self, filename: str, content: str) -> Path:
        target = self.settings.reports_dir / filename
        target.write_text(content, encoding="utf-8")
        return target
