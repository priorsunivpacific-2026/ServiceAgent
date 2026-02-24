"""
Architectural decision: Metrics are written as newline-delimited JSON
(JSON Lines / .jsonl) rather than a single JSON array because JSONL supports
append-only writes — no need to read-parse-rewrite the whole file on every
conversation. This is the same format used by large-scale logging pipelines
(Datadog, BigQuery streaming inserts), making it trivially portable to
production observability stacks.
"""

import json
import os
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any

import config


class MetricsCollector:
    """
    Appends one JSON record per conversation to metrics.jsonl.

    Each record is self-contained so the file can be analysed with any
    tool that understands JSON Lines (jq, pandas, BigQuery, etc.).
    """

    def __init__(self, metrics_file: str = config.METRICS_FILE) -> None:
        self._file = metrics_file

    # ------------------------------------------------------------------
    # Write
    # ------------------------------------------------------------------

    def record_conversation(
        self,
        session_id: str,
        turns: int,
        resolved: bool,
        escalated: bool,
        escalation_reason: str = "none",
        tools_used: list[str] | None = None,
        latencies: list[float] | None = None,
    ) -> None:
        """
        Append a single conversation summary record to the metrics file.

        Args:
            session_id:        Unique identifier for this conversation.
            turns:             Number of LLM turns completed.
            resolved:          True if the issue was resolved without escalation.
            escalated:         True if the conversation was escalated to human.
            escalation_reason: The reason string from detect_escalation.
            tools_used:        List of tool names called during the session.
            latencies:         List of per-LLM-call latencies in milliseconds.
        """
        record: dict[str, Any] = {
            "session_id": session_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "turns": turns,
            "resolved": resolved,
            "escalated": escalated,
            "escalation_reason": escalation_reason,
            "tools_used": tools_used or [],
            "latencies_ms": latencies or [],
            "avg_latency_ms": (
                round(sum(latencies) / len(latencies), 2)
                if latencies
                else 0.0
            ),
        }

        with open(self._file, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

    # ------------------------------------------------------------------
    # Read convenience
    # ------------------------------------------------------------------

    def read_all(self) -> list[dict]:
        """Return all records from the metrics file as a list."""
        if not os.path.exists(self._file):
            return []
        records = []
        with open(self._file, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        records.append(json.loads(line))
                    except json.JSONDecodeError:
                        continue
        return records


# ---------------------------------------------------------------------------
# Report generator (standalone function so it's callable from Makefile)
# ---------------------------------------------------------------------------

def generate_report(metrics_file: str = config.METRICS_FILE) -> dict:
    """
    Read metrics.jsonl and compute aggregated statistics.

    Saves the report to report.json and returns it as a dict so callers
    can both inspect it programmatically and display it in the terminal.
    """
    collector = MetricsCollector(metrics_file)
    records = collector.read_all()

    total = len(records)
    if total == 0:
        report: dict[str, Any] = {
            "total_conversations": 0,
            "note": "No metrics recorded yet. Run 'make batch' first.",
        }
        _save_report(report)
        return report

    resolved_count = sum(1 for r in records if r.get("resolved"))
    escalated_count = sum(1 for r in records if r.get("escalated"))

    # Escalation reasons breakdown
    reasons: dict[str, int] = defaultdict(int)
    for r in records:
        reason = r.get("escalation_reason", "none")
        if r.get("escalated") and reason != "none":
            reasons[reason] += 1

    # Average turns for resolved conversations
    resolved_records = [r for r in records if r.get("resolved")]
    avg_turns = (
        round(sum(r["turns"] for r in resolved_records) / len(resolved_records), 2)
        if resolved_records
        else 0.0
    )

    # Average LLM latency across all calls
    all_latencies = [lat for r in records for lat in r.get("latencies_ms", [])]
    avg_latency = (
        round(sum(all_latencies) / len(all_latencies), 2)
        if all_latencies
        else 0.0
    )

    # Tools called breakdown
    tools_breakdown: dict[str, int] = defaultdict(int)
    for r in records:
        for tool in r.get("tools_used", []):
            tools_breakdown[tool] += 1

    report = {
        "total_conversations": total,
        "resolved_autonomously": {
            "count": resolved_count,
            "percentage": round(resolved_count / total * 100, 1),
        },
        "escalated": {
            "count": escalated_count,
            "percentage": round(escalated_count / total * 100, 1),
        },
        "escalation_reasons": dict(reasons),
        "avg_turns_to_resolution": avg_turns,
        "avg_llm_latency_ms": avg_latency,
        "tools_called": dict(tools_breakdown),
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }

    _save_report(report)
    return report


def _save_report(report: dict) -> None:
    with open(config.REPORT_FILE, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
