# Day 08 Lab Report

## 1. Team / student
- Name: Phạm Thanh Lam
- Repo/commit: https://github.com/lamphamaudio/Day23-2A202600491.git
- Date: 2026-05-11

## 2. Architecture
The agent uses a modular LangGraph architecture with clear node boundaries.
- **Intake**: Normalizes queries.
- **Classify**: Prioritized keyword routing (Risky > Tool > Missing Info > Error > Simple).
- **Tool/Action**: Mock execution with transient failure simulation.
- **Retry Loop**: Bounded by `max_attempts` using `evaluate` and `retry` nodes.
- **HITL**: Approval node for risky actions (interrupt-enabled).


### Graph Diagram
```mermaid
---
config:
  flowchart:
    curve: linear
---
graph TD;
	__start__([<p>__start__</p>]):::first
	intake(intake)
	classify(classify)
	answer(answer)
	tool(tool)
	evaluate(evaluate)
	clarify(clarify)
	risky_action(risky_action)
	approval(approval)
	retry(retry)
	dead_letter(dead_letter)
	finalize(finalize)
	__end__([<p>__end__</p>]):::last
	__start__ --> intake;
	answer --> finalize;
	approval -.-> clarify;
	approval -.-> tool;
	clarify --> finalize;
	classify -.-> answer;
	classify -.-> clarify;
	classify -.-> retry;
	classify -.-> risky_action;
	classify -.-> tool;
	dead_letter --> finalize;
	evaluate -.-> answer;
	evaluate -.-> retry;
	intake --> classify;
	retry -.-> dead_letter;
	retry -.-> tool;
	risky_action --> approval;
	tool --> evaluate;
	finalize --> __end__;
	classDef default fill:#f2f0ff,line-height:1.2
	classDef first fill-opacity:0
	classDef last fill:#bfb6fc

```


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
| S01_simple | simple | simple | ✅ | 0 | 0 |
| S02_tool | tool | tool | ✅ | 0 | 0 |
| S03_missing | missing_info | missing_info | ✅ | 0 | 0 |
| S04_risky | risky | risky | ✅ | 0 | 4 |
| S05_error | error | error | ✅ | 8 | 0 |
| S06_delete | risky | risky | ✅ | 0 | 4 |
| S07_dead_letter | error | error | ✅ | 4 | 0 |

- **Total scenarios**: 7
- **Success rate**: 100.00%
- **Average nodes visited**: 25.71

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
