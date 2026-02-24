"""
Architectural decision: All configuration lives in one module and reads from
environment variables rather than .env files or hardcoded values. This keeps
secrets out of source control while making the constants importable anywhere
without side-effects — a pattern that scales cleanly to CI/CD and containers.
"""

import os

GROK_API_KEY: str = os.environ.get("GROK_API_KEY", "")

MODEL: str = "grok-3-mini"
BASE_URL: str = "https://api.x.ai/v1"
MAX_TURNS: int = 5
MAX_TOKENS: int = 1024
TEMPERATURE: float = 0.3

# File paths (all relative to the project root so the CLI can be run from
# any working directory by adjusting DATA_DIR if needed).
DATA_DIR: str = "data"
CUSTOMERS_FILE: str = f"{DATA_DIR}/customers.json"
ORDERS_FILE: str = f"{DATA_DIR}/orders.json"
FAQ_FILE: str = f"{DATA_DIR}/faq.json"
SCENARIOS_FILE: str = f"{DATA_DIR}/scenarios.json"
TICKETS_FILE: str = f"{DATA_DIR}/tickets.json"
METRICS_FILE: str = "metrics.jsonl"
REPORT_FILE: str = "report.json"
