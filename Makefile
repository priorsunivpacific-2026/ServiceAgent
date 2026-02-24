# Architectural decision: The Makefile is the single entry-point for all
# developer workflows (seed, test, run, report) so any contributor — or CI
# pipeline — can reproduce any step with one command without reading docs.
# Using .PHONY prevents conflicts with files named the same as targets.

.PHONY: seed test chat batch report all help

# ──────────────────────────────────────────────────────────────────────────
# Help (default target)
# ──────────────────────────────────────────────────────────────────────────
help:
	@echo ""
	@echo "  Customer Support Agent — Grok (xAI)"
	@echo ""
	@echo "  Usage:  make <target>"
	@echo ""
	@echo "  Targets:"
	@echo "    seed    Generate all JSON data files (customers, orders, faq, scenarios)"
	@echo "    test    Run the full test suite with pytest"
	@echo "    chat    Start an interactive support session (CUSTOMER=C001)"
	@echo "    batch   Run all 20 test scenarios and print a summary"
	@echo "    report  Print the aggregated metrics report from metrics.jsonl"
	@echo "    all     seed → test → batch → report"
	@echo ""
	@echo "  Environment:"
	@echo "    GROQ_API_KEY   Required for chat and batch targets"
	@echo "    CUSTOMER       Customer ID for chat mode (default: C001)"
	@echo ""

# ──────────────────────────────────────────────────────────────────────────
# Data
# ──────────────────────────────────────────────────────────────────────────
seed:
	python3 data/seed.py

# ──────────────────────────────────────────────────────────────────────────
# Tests
# ──────────────────────────────────────────────────────────────────────────
test:
	python3 -m pytest tests/ -v

# ──────────────────────────────────────────────────────────────────────────
# Run
# ──────────────────────────────────────────────────────────────────────────
CUSTOMER ?= C001

chat:
	python3 main.py chat --customer $(CUSTOMER)

batch:
	python3 main.py batch

# ──────────────────────────────────────────────────────────────────────────
# Report
# ──────────────────────────────────────────────────────────────────────────
report:
	python3 -c "from metrics.collector import generate_report; import json; print(json.dumps(generate_report('metrics.jsonl'), indent=2))"

# ──────────────────────────────────────────────────────────────────────────
# Full pipeline
# ──────────────────────────────────────────────────────────────────────────
all: seed test batch report
