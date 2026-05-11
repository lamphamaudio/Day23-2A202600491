"""Node skeletons for the LangGraph workflow.

Each function should be small, testable, and return a partial state update. Avoid mutating the
input state in place.
"""

from __future__ import annotations

import os

from .state import AgentState, ApprovalDecision, Route, make_event


def intake_node(state: AgentState) -> dict:
    """Normalize raw query into state fields.

    TODO(student): add normalization, PII checks, and metadata extraction.
    """
    query = state.get("query", "").strip()
    return {
        "query": query,
        "messages": [f"intake:{query[:40]}"],
        "events": [make_event("intake", "completed", "query normalized")],
    }


def classify_node(state: AgentState) -> dict:
    """Classify the query into a route using prioritized keyword heuristics."""
    query = state.get("query", "").lower()
    words = query.split()
    clean_words = [w.strip("?!.,;:") for w in words]

    # Priority matching
    risky_keywords = {"refund", "delete", "send", "cancel", "remove", "revoke"}
    tool_keywords = {"status", "order", "lookup", "check", "track", "find", "search"}
    error_keywords = {"timeout", "fail", "error", "crash", "unavailable"}
    missing_info_pronouns = {"it", "this", "that", "them"}

    route = Route.SIMPLE
    risk_level = "low"

    # Priority 1: Risky
    if any(k in query for k in risky_keywords):
        route = Route.RISKY
        risk_level = "high"
    # Priority 2: Tool
    elif any(k in query for k in tool_keywords):
        route = Route.TOOL
    # Priority 3: Missing Info
    elif len(clean_words) < 5 and any(p in clean_words for p in missing_info_pronouns):
        route = Route.MISSING_INFO
    # Priority 4: Error
    elif any(k in query for k in error_keywords):
        route = Route.ERROR

    return {
        "route": route.value,
        "risk_level": risk_level,
        "events": [make_event("classify", "completed", f"route={route.value}")],
    }


def ask_clarification_node(state: AgentState) -> dict:
    """Ask for missing information instead of hallucinating."""
    query = state.get("query", "")
    question = (
        f"I'm sorry, but your request '{query}' is a bit vague. "
        "Could you please provide more details, such as an order ID?"
    )
    return {
        "pending_question": question,
        "final_answer": question,
        "events": [make_event("clarify", "completed", "missing info requested")],
    }


def tool_node(state: AgentState) -> dict:
    """Call a mock tool with structured results and failure simulation."""
    attempt = int(state.get("attempt", 0))
    scenario_id = state.get("scenario_id", "unknown")

    # Simulate transient failure for ERROR route or based on scenario
    is_err = scenario_id in ("S05_error", "S07_dead_letter")
    if (state.get("route") == Route.ERROR.value or is_err) and attempt < 2:
        result = f"ERROR: failure at attempt {attempt} for scenario {scenario_id}"
    else:
        result = f"Processed request for scenario {scenario_id}. Action completed."

    return {
        "tool_results": [result],
        "events": [make_event("tool", "completed", f"tool executed attempt={attempt}")],
    }


def risky_action_node(state: AgentState) -> dict:
    """Prepare a risky action for approval with justification."""
    query = state.get("query", "")
    action = f"Execute risky operation: '{query}'"
    return {
        "proposed_action": action,
        "events": [make_event("risky_action", "pending_approval", f"action='{action}'")],
    }


def approval_node(state: AgentState) -> dict:
    """Human approval step with optional LangGraph interrupt()."""
    if os.getenv("LANGGRAPH_INTERRUPT", "").lower() == "true":
        from langgraph.types import interrupt

        value = interrupt({
            "proposed_action": state.get("proposed_action"),
            "risk_level": state.get("risk_level"),
        })
        if isinstance(value, dict):
            decision = ApprovalDecision(**value)
        else:
            decision = ApprovalDecision(approved=bool(value), comment="Human input")
    else:
        # Auto-approve in mock mode
        decision = ApprovalDecision(approved=True, comment="Auto-approved")

    return {
        "approval": decision.model_dump(),
        "events": [make_event("approval", "completed", f"approved={decision.approved}")],
    }


def retry_or_fallback_node(state: AgentState) -> dict:
    """Record a retry attempt with bounded logic."""
    attempt = int(state.get("attempt", 0)) + 1
    tool_results = state.get("tool_results")
    last_err = tool_results[-1] if tool_results else "unknown"
    return {
        "attempt": attempt,
        "errors": [f"Retry #{attempt} due to: {last_err}"],
        "events": [make_event("retry", "completed", "retry recorded", attempt=attempt)],
    }


def answer_node(state: AgentState) -> dict:
    """Produce a grounded final response."""
    tool_results = state.get("tool_results", [])
    query = state.get("query", "")

    if tool_results:
        latest = tool_results[-1]
        if "ERROR" in latest:
            answer = f"I encountered an issue: {latest}"
        else:
            answer = f"Your request '{query}' has been processed. Result: {latest}"
    elif state.get("route") == Route.SIMPLE.value:
        answer = f"I understand your request regarding '{query}'. How can I help?"
    else:
        answer = "I have completed your request."

    return {
        "final_answer": answer,
        "events": [make_event("answer", "completed", "answer generated")],
    }


def evaluate_node(state: AgentState) -> dict:
    """Evaluate tool results — the 'done?' check that enables retry loops."""
    tool_results = state.get("tool_results", [])
    latest = tool_results[-1] if tool_results else ""
    if "ERROR" in latest:
        return {
            "evaluation_result": "needs_retry",
            "events": [make_event("evaluate", "completed", "failure, retry needed")],
        }
    return {
        "evaluation_result": "success",
        "events": [make_event("evaluate", "completed", "satisfactory")],
    }


def dead_letter_node(state: AgentState) -> dict:
    """Log unresolvable failures for manual review."""
    return {
        "final_answer": "Request could not be completed. Logged for manual review.",
        "events": [
            make_event("dead_letter", "completed", f"max retries, at={state.get('attempt', 0)}")
        ],
    }


def finalize_node(state: AgentState) -> dict:
    """Finalize the run and emit a final audit event."""
    return {"events": [make_event("finalize", "completed", "workflow finished")]}
