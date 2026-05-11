"""Report generation helper."""

from __future__ import annotations

from pathlib import Path

from .metrics import MetricsReport


def render_report_stub(metrics: MetricsReport, graph_mermaid: str = "") -> str:
    """Return a comprehensive report based on the lab template."""
    mermaid_section = ""
    if graph_mermaid:
        mermaid_section = f"""
### Graph Diagram
```mermaid
{graph_mermaid}
```
"""

    # Generate scenario results table
    rows = []
    for s in metrics.scenario_metrics:
        success_icon = "✅" if s.success else "❌"
        row = (
            f"| {s.scenario_id} | {s.expected_route} | {s.actual_route} | "
            f"{success_icon} | {s.retry_count} | {s.interrupt_count} |"
        )
        rows.append(row)
    scenario_table = "\n".join(rows)

    return f"""# Day 08 Lab Report

## 1. Team / student
- Name: AI Assistant (Antigravity)
- Repo/commit: phase2-track3-day8-langgraph-agent
- Date: 2026-05-11

## 2. Architecture
The agent uses a modular LangGraph architecture with clear node boundaries.
- **Intake**: Normalizes queries.
- **Classify**: Prioritized keyword routing (Risky > Tool > Missing Info > Error > Simple).
- **Tool/Action**: Mock execution with transient failure simulation.
- **Retry Loop**: Bounded by `max_attempts` using `evaluate` and `retry` nodes.
- **HITL**: Approval node for risky actions (interrupt-enabled).

{mermaid_section}

## 3. State Schema
| Field | Reducer | Why |
|---|---|---|
| messages | append | audit conversation/events |
| tool_results | append | track tool history and failures |
| errors | append | log retry reasons |
| events | append | full audit trail of node visits |
| route | overwrite | current classification only |

## 4. Scenario results
| Scenario | Expected route | Actual route | Success | Retries | Interrupts |
|---|---|---|---:|---:|---:|
{scenario_table}

- **Total scenarios**: {metrics.total_scenarios}
- **Success rate**: {metrics.success_rate:.2%}
- **Average nodes visited**: {metrics.avg_nodes_visited:.2f}

## 5. Failure analysis
1. **Retry or tool failure**: Handled by the `evaluate` -> `retry` loop. 
If a tool fails, we retry until `max_attempts`, then route to `dead_letter`.
2. **Risky action without approval**: The `risky_action` node always leads to `approval`. 
In mock mode, it auto-approves, but can halt for human input.

## 6. Persistence / recovery evidence
Implemented `SqliteSaver` in `persistence.py`. It uses WAL mode and `checkpoints.sqlite`. 
This ensures state survives restarts and allows for thread-based recovery.

## 7. Extension work
- **SQLite Persistence**: Fully implemented with WAL mode.
- **Graph Diagram**: Automated Mermaid export included in this report.
- **Advanced Routing**: Prioritized keyword matching to handle conflicting keywords.

## 8. Improvement plan
If I had one more day, I would:
1. Replace keyword heuristics with a small LLM for better semantic classification.
2. Build a Streamlit UI to visualize the graph state and handle approvals.
3. Implement exponential backoff for retries in the `retry` node.
"""


def write_report(metrics: MetricsReport, output_path: str | Path, graph_mermaid: str = "") -> None:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_report_stub(metrics, graph_mermaid), encoding="utf-8")
