"""
Architectural decision: ConversationManager tests use no fixtures and no
file I/O because the class is purely in-memory by design. Each test
instantiates a fresh manager to guarantee isolation — the same principle
that makes functional components (React, pure functions) easy to test.
"""

import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from agent.conversation import ConversationManager
from config import MAX_TURNS


# ---------------------------------------------------------------------------
# add_message
# ---------------------------------------------------------------------------

class TestAddMessage:
    def test_add_user_message_increases_history(self):
        cm = ConversationManager()
        cm.add_message("user", "Hello")
        assert len(cm.get_history()) == 1

    def test_add_assistant_message_increases_turn_count(self):
        cm = ConversationManager()
        cm.add_message("assistant", "Hi there!")
        assert cm.turn_count == 1

    def test_add_user_message_does_not_increase_turn_count(self):
        cm = ConversationManager()
        cm.add_message("user", "Hello")
        assert cm.turn_count == 0

    def test_alternating_messages_correct_turn_count(self):
        cm = ConversationManager()
        for i in range(3):
            cm.add_message("user", f"Message {i}")
            cm.add_message("assistant", f"Reply {i}")
        assert cm.turn_count == 3

    def test_message_role_and_content_preserved(self):
        cm = ConversationManager()
        cm.add_message("user", "Track my order ORD00001")
        history = cm.get_history()
        assert history[0]["role"] == "user"
        assert history[0]["content"] == "Track my order ORD00001"

    def test_system_message_does_not_count_as_turn(self):
        cm = ConversationManager()
        cm.add_message("system", "You are a support agent.")
        cm.add_message("user", "Help me")
        assert cm.turn_count == 0


# ---------------------------------------------------------------------------
# get_history
# ---------------------------------------------------------------------------

class TestGetHistory:
    def test_empty_history(self):
        cm = ConversationManager()
        assert cm.get_history() == []

    def test_returns_list_of_dicts(self):
        cm = ConversationManager()
        cm.add_message("user", "hi")
        history = cm.get_history()
        assert isinstance(history, list)
        assert isinstance(history[0], dict)

    def test_returns_copy_not_reference(self):
        cm = ConversationManager()
        cm.add_message("user", "hi")
        h1 = cm.get_history()
        h1.append({"role": "hacker", "content": "injected"})
        assert len(cm.get_history()) == 1  # original not mutated

    def test_order_preserved(self):
        cm = ConversationManager()
        cm.add_message("user", "first")
        cm.add_message("assistant", "second")
        cm.add_message("user", "third")
        history = cm.get_history()
        assert history[0]["content"] == "first"
        assert history[1]["content"] == "second"
        assert history[2]["content"] == "third"


# ---------------------------------------------------------------------------
# should_escalate
# ---------------------------------------------------------------------------

class TestShouldEscalate:
    def test_false_at_zero_turns(self):
        cm = ConversationManager()
        assert cm.should_escalate() is False

    def test_false_below_max_turns(self):
        cm = ConversationManager()
        for _ in range(MAX_TURNS - 1):
            cm.add_message("user", "q")
            cm.add_message("assistant", "a")
        assert cm.should_escalate() is False

    def test_true_at_max_turns(self):
        cm = ConversationManager()
        for _ in range(MAX_TURNS):
            cm.add_message("user", "q")
            cm.add_message("assistant", "a")
        assert cm.should_escalate() is True

    def test_true_above_max_turns(self):
        cm = ConversationManager()
        for _ in range(MAX_TURNS + 2):
            cm.add_message("user", "q")
            cm.add_message("assistant", "a")
        assert cm.should_escalate() is True

    def test_one_before_max_is_false(self):
        cm = ConversationManager()
        for _ in range(MAX_TURNS - 1):
            cm.add_message("assistant", "reply")
        assert cm.should_escalate() is False

    def test_exactly_max_is_true(self):
        cm = ConversationManager()
        for _ in range(MAX_TURNS):
            cm.add_message("assistant", "reply")
        assert cm.should_escalate() is True


# ---------------------------------------------------------------------------
# reset
# ---------------------------------------------------------------------------

class TestReset:
    def test_reset_clears_history(self):
        cm = ConversationManager()
        cm.add_message("user", "hello")
        cm.add_message("assistant", "hi")
        cm.reset()
        assert cm.get_history() == []

    def test_reset_clears_turn_count(self):
        cm = ConversationManager()
        for _ in range(3):
            cm.add_message("assistant", "reply")
        cm.reset()
        assert cm.turn_count == 0

    def test_reset_allows_reuse(self):
        cm = ConversationManager()
        for _ in range(MAX_TURNS):
            cm.add_message("assistant", "reply")
        assert cm.should_escalate() is True
        cm.reset()
        assert cm.should_escalate() is False
