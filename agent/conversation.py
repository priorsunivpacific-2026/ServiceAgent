"""
Architectural decision: ConversationManager is a plain in-memory class with
no I/O side-effects so it is trivially unit-testable and can be instantiated
fresh for every session. Persistence (e.g., to Redis) is the caller's
responsibility — keeping concerns separated and the class reusable across
interactive and batch modes without modification.
"""

from config import MAX_TURNS


class ConversationManager:
    """
    Maintains the ordered message history and turn counter for a single
    support session.

    'turn' is incremented on every assistant reply (not every message) so
    the MAX_TURNS limit reflects LLM round-trips, not raw message count.
    """

    def __init__(self) -> None:
        self._history: list[dict] = []
        self._turn_count: int = 0

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def add_message(self, role: str, content: str) -> None:
        """Append a message and increment turn count on assistant messages."""
        self._history.append({"role": role, "content": content})
        if role == "assistant":
            self._turn_count += 1

    def get_history(self) -> list[dict]:
        """Return a shallow copy of the message history."""
        return list(self._history)

    def should_escalate(self) -> bool:
        """Return True once the agent has exhausted its allowed turn budget."""
        return self._turn_count >= MAX_TURNS

    # ------------------------------------------------------------------
    # Inspection helpers (used by CLI and metrics)
    # ------------------------------------------------------------------

    @property
    def turn_count(self) -> int:
        return self._turn_count

    def reset(self) -> None:
        """Clear state for reuse (useful in batch scenarios)."""
        self._history.clear()
        self._turn_count = 0
