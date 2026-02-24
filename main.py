"""
Architectural decision: The agent loop is implemented as a standalone
function (run_conversation) rather than a class so it can be called
identically from both the interactive CLI and the batch runner without
any adaptation layer. The two CLI commands are thin wrappers that supply
different inputs and display strategies, keeping the core loop reusable
and testable.
"""

import argparse
import json
import os
import sys
import time
import uuid
from typing import Any

from openai import BadRequestError, InternalServerError, OpenAI

import config
from agent.conversation import ConversationManager
from agent.escalation import detect_escalation
from agent.prompts import SYSTEM_PROMPT
from agent.tools import TOOL_DISPATCH, TOOL_SCHEMAS
from metrics.collector import MetricsCollector, generate_report

# ---------------------------------------------------------------------------
# Grok client
# ---------------------------------------------------------------------------

def _get_client() -> OpenAI:
    if not config.GROQ_API_KEY:
        print(
            "[ERROR] GROQ_API_KEY environment variable is not set.\n"
            "        Export it before running:  export GROQ_API_KEY=your_key_here"
        )
        sys.exit(1)
    return OpenAI(api_key=config.GROQ_API_KEY, base_url=config.BASE_URL)


def _llm_call(client: OpenAI, with_tools: bool = True, **kwargs) -> Any:
    """
    Call the LLM with exponential backoff on 503 and graceful fallback
    on tool_use_failed (400). Retries up to 4 times before raising.
    """
    max_retries = 4
    for attempt in range(max_retries):
        try:
            if with_tools:
                return client.chat.completions.create(
                    tools=TOOL_SCHEMAS, tool_choice="auto", **kwargs
                )
            else:
                return client.chat.completions.create(**kwargs)
        except InternalServerError as e:
            if attempt == max_retries - 1:
                raise
            wait = 2 ** attempt
            print(f"  [RETRY {attempt+1}/{max_retries}] 503 capacity, waiting {wait}s...")
            time.sleep(wait)
        except BadRequestError:
            if not with_tools:
                raise
            # tool_use_failed — retry once without tools
            return client.chat.completions.create(**kwargs)


# ---------------------------------------------------------------------------
# Core agent loop
# ---------------------------------------------------------------------------

def run_conversation(
    client: OpenAI,
    customer_id: str,
    initial_message: str | None = None,
    interactive: bool = True,
    verbose: bool = True,
) -> dict[str, Any]:
    """
    Run a full support conversation until resolution or escalation.

    Returns a summary dict suitable for MetricsCollector.record_conversation.
    """
    session_id = str(uuid.uuid4())[:8]
    conv = ConversationManager()
    metrics = MetricsCollector()
    tools_used: list[str] = []
    latencies: list[float] = []
    escalated = False
    escalation_reason = "none"
    final_escalation_called = False  # track if LLM called escalate_to_human tool

    if verbose:
        print(f"\n{'='*60}")
        print(f"  Customer Support Session  [ID: {session_id}]")
        print(f"  Customer: {customer_id}")
        print(f"{'='*60}\n")

    # ------------------------------------------------------------------ #
    # Conversation loop
    # ------------------------------------------------------------------ #
    while True:
        # --- Get user input -------------------------------------------
        if initial_message is not None:
            user_input = initial_message
            initial_message = None  # consume it once
        elif interactive:
            try:
                user_input = input("You: ").strip()
            except (EOFError, KeyboardInterrupt):
                print("\n[Session ended by user]")
                break
            if not user_input:
                continue
        else:
            # Batch mode: no further user turns after the initial message
            break

        if user_input.lower() in ("exit", "quit", "bye"):
            if verbose:
                print("\nAgent: Thank you for contacting us. Have a great day!")
            break

        conv.add_message("user", user_input)

        # --- Check turn-budget BEFORE calling LLM ----------------------
        if conv.should_escalate() and not escalated:
            escalated = True
            escalation_reason = "max_turns_reached"
            if verbose:
                print(f"\n[ESCALATE] reason: {escalation_reason}")
            _do_forced_escalation(client, conv, customer_id, escalation_reason, verbose)
            break

        # --- Build messages for LLM call ------------------------------
        messages = [{"role": "system", "content": SYSTEM_PROMPT}] + conv.get_history()

        # --- Call Groq ------------------------------------------------
        t0 = time.time()
        response = _llm_call(
            client,
            with_tools=True,
            model=config.MODEL,
            messages=messages,
            max_tokens=config.MAX_TOKENS,
            temperature=config.TEMPERATURE,
        )
        latency_ms = round((time.time() - t0) * 1000, 2)
        latencies.append(latency_ms)

        choice = response.choices[0]
        msg = choice.message

        # --- Process tool calls ---------------------------------------
        while msg.tool_calls:
            # Add assistant message with tool_calls to history
            tool_calls_payload = []
            for tc in msg.tool_calls:
                tool_calls_payload.append({
                    "id": tc.id,
                    "type": "function",
                    "function": {
                        "name": tc.function.name,
                        "arguments": tc.function.arguments,
                    },
                })

            # Append assistant message (with tool_calls) to conversation history
            conv._history.append({
                "role": "assistant",
                "content": msg.content or "",
                "tool_calls": tool_calls_payload,
            })

            tool_results = []
            for tc in msg.tool_calls:
                fn_name = tc.function.name
                fn_args = json.loads(tc.function.arguments)

                if verbose:
                    args_repr = ", ".join(f'"{v}"' for v in fn_args.values())
                    print(f"  [TOOL] {fn_name}({args_repr})")

                tools_used.append(fn_name)

                # Dispatch
                fn = TOOL_DISPATCH.get(fn_name)
                if fn is None:
                    result = {"error": True, "message": f"Unknown tool: {fn_name}"}
                else:
                    result = fn(**fn_args)

                # Flag if LLM itself called escalate_to_human
                if fn_name == "escalate_to_human":
                    final_escalation_called = True
                    escalated = True
                    escalation_reason = "llm_initiated"
                    if verbose:
                        print(f"  [ESCALATE] reason: llm_initiated_by_tool")

                tool_results.append({
                    "tool_call_id": tc.id,
                    "role": "tool",
                    "content": json.dumps(result, ensure_ascii=False),
                })

            # Add all tool results to history
            for tr in tool_results:
                conv._history.append(tr)

            # Follow-up LLM call with tool results
            follow_messages = [{"role": "system", "content": SYSTEM_PROMPT}] + conv._history

            t0 = time.time()
            response = _llm_call(
                client,
                with_tools=True,
                model=config.MODEL,
                messages=follow_messages,
                max_tokens=config.MAX_TOKENS,
                temperature=config.TEMPERATURE,
            )
            latency_ms = round((time.time() - t0) * 1000, 2)
            latencies.append(latency_ms)

            choice = response.choices[0]
            msg = choice.message

        # --- Extract final text reply ---------------------------------
        reply_text = msg.content or ""

        # --- Escalation detection (keyword guard) --------------------
        if not escalated:
            esc = detect_escalation(reply_text, conv.turn_count)
            if esc["should_escalate"]:
                escalated = True
                escalation_reason = esc["reason"]
                if verbose:
                    print(f"\n  [ESCALATE] reason: {escalation_reason}")
                # Let the current reply go through; the agent will escalate next turn
                # unless it already responded with the escalation info

        conv.add_message("assistant", reply_text)

        if verbose:
            print(f"\nAgent: {reply_text}\n")

        # --- Stop after first LLM reply in batch mode ----------------
        if not interactive:
            break

        # --- Stop if escalation happened during tool calls -----------
        if final_escalation_called:
            break

    # ------------------------------------------------------------------ #
    # Record metrics
    # ------------------------------------------------------------------ #
    resolved = not escalated
    metrics.record_conversation(
        session_id=session_id,
        turns=conv.turn_count,
        resolved=resolved,
        escalated=escalated,
        escalation_reason=escalation_reason,
        tools_used=tools_used,
        latencies=latencies,
    )

    return {
        "session_id": session_id,
        "turns": conv.turn_count,
        "resolved": resolved,
        "escalated": escalated,
        "escalation_reason": escalation_reason,
        "tools_used": tools_used,
    }


def _do_forced_escalation(
    client: OpenAI,
    conv: ConversationManager,
    customer_id: str,
    reason: str,
    verbose: bool,
) -> None:
    """Call escalate_to_human when the turn budget is exhausted."""
    from agent.tools import escalate_to_human

    result = escalate_to_human(
        customer_id=customer_id,
        reason=reason,
        urgency="medium",
        summary="Conversation exceeded maximum turns without resolution.",
    )
    if verbose:
        print(
            f"\nAgent: I'm connecting you with one of our specialists "
            f"({result['agent_name']}). "
            f"Estimated wait: {result['wait_minutes']} minutes. "
            f"Your reference number is {result['ticket_id']}."
        )


# ---------------------------------------------------------------------------
# CLI commands
# ---------------------------------------------------------------------------

def cmd_chat(args: argparse.Namespace) -> None:
    """Interactive single-customer conversation."""
    client = _get_client()
    run_conversation(
        client=client,
        customer_id=args.customer,
        interactive=True,
        verbose=True,
    )


def cmd_batch(args: argparse.Namespace) -> None:
    """Run all 20 scenarios from scenarios.json and print a summary."""
    if not os.path.exists(config.SCENARIOS_FILE):
        print("[ERROR] scenarios.json not found. Run 'make seed' first.")
        sys.exit(1)

    with open(config.SCENARIOS_FILE, "r", encoding="utf-8") as f:
        scenarios: list[dict] = json.load(f)

    client = _get_client()
    total = len(scenarios)
    resolved_count = 0
    escalated_count = 0

    print(f"\nRunning {total} scenarios...\n")

    for i, scenario in enumerate(scenarios, start=1):
        scn_id = scenario["id"]
        name = scenario["name"]
        customer_id = scenario["customer_id"]
        initial_message = scenario["initial_message"]
        expected = scenario["expected_outcome"]

        # Run conversation silently
        result = run_conversation(
            client=client,
            customer_id=customer_id,
            initial_message=initial_message,
            interactive=False,
            verbose=False,
        )

        outcome = "ESCALATED" if result["escalated"] else "RESOLVED"
        match_marker = "✓" if (
            (outcome == "ESCALATED" and expected == "escalate")
            or (outcome == "RESOLVED" and expected == "resolve")
        ) else "✗"

        if result["escalated"]:
            escalated_count += 1
        else:
            resolved_count += 1

        print(
            f"  [{i:02d}/{total}] {match_marker} {name:<35} → {outcome}"
            f"  (expected: {expected})"
        )

    print(f"\n{'─'*60}")
    print(f"  Total:     {total}")
    print(f"  Resolved:  {resolved_count} ({resolved_count/total*100:.0f}%)")
    print(f"  Escalated: {escalated_count} ({escalated_count/total*100:.0f}%)")
    print(f"{'─'*60}\n")

    # Generate report
    report = generate_report(config.METRICS_FILE)
    print("Report saved to report.json")
    print(json.dumps(report, indent=2))


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Customer Support Agent — powered by Grok (xAI)"
    )
    subparsers = parser.add_subparsers(dest="command")

    # chat sub-command
    chat_parser = subparsers.add_parser("chat", help="Interactive conversation")
    chat_parser.add_argument(
        "--customer",
        default="C001",
        help="Customer ID (e.g. C001). Default: C001",
    )

    # batch sub-command
    subparsers.add_parser("batch", help="Run all test scenarios")

    args = parser.parse_args()

    if args.command == "chat":
        cmd_chat(args)
    elif args.command == "batch":
        cmd_batch(args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
