"""
Architectural decision: All configuration lives in one module and reads from
environment variables rather than .env files or hardcoded values. This keeps
secrets out of source control while making the constants importable anywhere
without side-effects — a pattern that scales cleanly to CI/CD and containers.
"""

import os

# Load .env file if it exists (no extra dependencies needed)
_env_path = os.path.join(os.path.dirname(__file__), ".env")
if os.path.exists(_env_path):
    with open(_env_path) as _f:
        for _line in _f:
            _line = _line.strip()
            if _line and not _line.startswith("#") and "=" in _line:
                _k, _v = _line.split("=", 1)
                os.environ.setdefault(_k.strip(), _v.strip().strip('"').strip("'"))

GROQ_API_KEY: str = os.environ.get("GROQ_API_KEY", "")

MODEL: str = "meta-llama/llama-4-maverick-17b-128e-instruct"  # Llama 4, function calling estable en Groq
BASE_URL: str = "https://api.groq.com/openai/v1"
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
