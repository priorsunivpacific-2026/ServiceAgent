"""
Architectural decision: Escalation tests are purely functional — they call
detect_escalation with synthetic inputs and assert on the returned dict.
No mocking is needed because the function has zero I/O, zero state, and zero
external dependencies. This makes the test suite fast and deterministic.
"""

import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from agent.escalation import URGENCY_KEYWORDS, detect_escalation
from config import MAX_TURNS


# ---------------------------------------------------------------------------
# Turn-count rule
# ---------------------------------------------------------------------------

class TestTurnCountRule:
    def test_max_turns_triggers_escalation(self):
        result = detect_escalation("Everything looks fine.", MAX_TURNS)
        assert result["should_escalate"] is True

    def test_above_max_turns_triggers_escalation(self):
        result = detect_escalation("All good.", MAX_TURNS + 3)
        assert result["should_escalate"] is True

    def test_max_turns_reason_is_correct(self):
        result = detect_escalation("OK.", MAX_TURNS)
        assert result["reason"] == "max_turns_reached"

    def test_just_below_max_turns_does_not_escalate(self):
        result = detect_escalation("I'm happy to help.", MAX_TURNS - 1)
        assert result["should_escalate"] is False

    def test_zero_turns_does_not_escalate(self):
        result = detect_escalation("Welcome! How can I help you today?", 0)
        assert result["should_escalate"] is False


# ---------------------------------------------------------------------------
# Urgency keyword rule
# ---------------------------------------------------------------------------

class TestUrgencyKeywordRule:
    @pytest.mark.parametrize("keyword", [
        "urgente", "urgently", "immediate", "critical", "emergency",
        "asap", "angry", "furious", "unacceptable", "lawsuit", "legal",
        "inaceptable",
    ])
    def test_urgency_keyword_triggers_escalation(self, keyword: str):
        response = f"The customer said this is {keyword} and needs action."
        result = detect_escalation(response, 1)
        assert result["should_escalate"] is True

    def test_urgency_keyword_reason_contains_keyword(self):
        result = detect_escalation("This situation is critical.", 1)
        assert result["should_escalate"] is True
        assert "urgency_keyword" in result["reason"]
        assert "critical" in result["reason"]

    def test_urgency_keyword_sets_high_urgency(self):
        result = detect_escalation("Customer is furious about this.", 1)
        assert result["urgency"] == "high"

    def test_keyword_case_insensitive(self):
        result = detect_escalation("The customer is FURIOUS.", 1)
        assert result["should_escalate"] is True

    def test_keyword_embedded_in_sentence(self):
        result = detect_escalation(
            "I understand you need this resolved immediately.", 2
        )
        assert result["should_escalate"] is True


# ---------------------------------------------------------------------------
# No-escalation rule
# ---------------------------------------------------------------------------

class TestNoEscalation:
    def test_normal_response_low_turns_no_escalate(self):
        result = detect_escalation(
            "Your order ORD00042 is in transit and will arrive Thursday.", 1
        )
        assert result["should_escalate"] is False
        assert result["reason"] == "none"

    def test_friendly_response_no_escalate(self):
        result = detect_escalation(
            "I've checked your account and everything looks good! "
            "Is there anything else I can help you with?",
            2,
        )
        assert result["should_escalate"] is False

    def test_no_escalation_urgency_is_low(self):
        result = detect_escalation("Happy to help!", 0)
        assert result["urgency"] == "low"

    def test_empty_response_no_escalate_low_turns(self):
        result = detect_escalation("", 0)
        assert result["should_escalate"] is False

    def test_return_policy_response_no_escalate(self):
        result = detect_escalation(
            "You can return the item within 30 days for a full refund.", 1
        )
        assert result["should_escalate"] is False


# ---------------------------------------------------------------------------
# Return shape
# ---------------------------------------------------------------------------

class TestReturnShape:
    def test_always_returns_three_keys(self):
        for turn in range(MAX_TURNS + 2):
            result = detect_escalation("test response", turn)
            assert "should_escalate" in result
            assert "reason" in result
            assert "urgency" in result

    def test_should_escalate_is_bool(self):
        result = detect_escalation("some text", 0)
        assert isinstance(result["should_escalate"], bool)

    def test_urgency_is_known_value(self):
        for text in ["ok", "this is urgent", "critical now"]:
            result = detect_escalation(text, 1)
            assert result["urgency"] in ("low", "medium", "high")
