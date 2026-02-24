"""
Architectural decision: Escalation logic is extracted into a pure function
rather than embedded in the agent loop so it can be unit-tested in isolation
and potentially swapped for an ML classifier later without touching the loop.
It acts as a last-resort guard: the LLM is expected to call escalate_to_human
proactively, but this function catches cases where it doesn't.
"""

from config import MAX_TURNS

# Keywords that signal a user is in distress or the situation is urgent.
# The list is intentionally multilingual (English + Spanish) since the agent
# must respond in the user's language, meaning the history may contain either.
URGENCY_KEYWORDS: list[str] = [
    "urgente", "urgently", "immediate", "immediately", "critical",
    "emergency", "right now", "asap", "angry", "furious",
    "unacceptable", "lawsuit", "legal", "inaceptable",
    "ahora mismo", "critico", "crítico",
]


def detect_escalation(llm_response: str, turn_count: int) -> dict:
    """
    Decide whether the current state warrants escalation to a human agent.

    Priority (first match wins):
      1. Turn budget exhausted  → escalate, reason='max_turns_reached'
      2. Urgency keyword found  → escalate, reason='urgency_keyword'
      3. Otherwise              → do not escalate

    Args:
        llm_response: The raw text content of the latest LLM reply.
        turn_count:   Number of completed assistant turns so far.

    Returns:
        {
            "should_escalate": bool,
            "reason": str,          # 'max_turns_reached' | 'urgency_keyword' | 'none'
            "urgency": str,         # 'high' | 'medium' | 'low'
        }
    """
    # Rule 1: turn budget
    if turn_count >= MAX_TURNS:
        return {
            "should_escalate": True,
            "reason": "max_turns_reached",
            "urgency": "medium",
        }

    # Rule 2: urgency keywords in latest LLM response
    response_lower = llm_response.lower()
    matched_keyword = next(
        (kw for kw in URGENCY_KEYWORDS if kw in response_lower), None
    )
    if matched_keyword:
        return {
            "should_escalate": True,
            "reason": f"urgency_keyword:{matched_keyword}",
            "urgency": "high",
        }

    return {
        "should_escalate": False,
        "reason": "none",
        "urgency": "low",
    }
