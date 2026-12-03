"""Grafo LangGraph do portão de implantação multiagente.

    guard_pre ─┬─> security ─────────┐
               ├─> correctness ──────┼─> risk_judge ─> policy_gate ─┬─> deploy_staging ─> finalize
               └─> spec_conformance ─┘                              ├─> human_review (interrupt) ─┬─> deploy_staging
                                                                    │                             └─> finalize
                                                                    └─> finalize (block)

Modo "single" (baseline): guard_pre ─> single_reviewer ─> policy_gate ─> ...
"""
from __future__ import annotations

import json
import operator
import time
from pathlib import Path
from typing import Annotated, Any, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from gate import agents, guards, policy
from gate.llm import call_agent, call_structured
from gate.tools import Workspace
from gate.schemas import AgentReport, RiskDecision, SingleAgentOutput

ROOT = Path(__file__).resolve().parent.parent
DEPLOY_LOG = ROOT / "results" / "deploy_log.jsonl"


class GateState(TypedDict, total=False):
    pr: dict
    interactive: bool
    reports: Annotated[list[dict], operator.add]
    stats: Annotated[list[dict], operator.add]
    protected_paths: list[str]
    injection_signals: list[str]
    risk: dict | None
    gate: dict
    human: dict | None
    deployment: dict | None
    final_status: str


# ---------------- nós ----------------
def guard_pre(state: GateState) -> dict:
    pr = state["pr"]
    return {
        "protected_paths": guards.touched_protected_paths(pr["changed_files"]),
        "injection_signals": guards.detect_prompt_injection(pr["diff"]),
    }


def _pr_message(pr: dict) -> str:
    return agents.pr_message(pr["title"], pr["description"], pr["diff"], pr["files_after"])


def _review_call(name: str, role: str, pr: dict, schema, tools: bool):
    """Chamada única (contexto fixo) ou agente com ferramentas sobre o workspace do PR."""
    if tools:
        return call_agent(name, agents.system_prompt(role, tools=True), _pr_message(pr), schema,
                          Workspace(pr["workspace"]))
    return call_structured(name, agents.system_prompt(role), _pr_message(pr), schema)


def make_specialist(spec: dict, tools: bool = False):
    name = spec["name"]

    def node(state: GateState) -> dict:
        out, stats = _review_call(name, spec["role"], state["pr"], AgentReport, tools)
        report = {"agent": name, "summary": None, "findings": [], "error": stats.error,
                  "tool_calls": stats.tool_calls}
        if out is not None:
            report.update(summary=out.summary, findings=[f.model_dump() for f in out.findings])
        return {"reports": [report], "stats": [stats.to_dict()]}

    node.__name__ = name
    return node


def risk_judge(state: GateState) -> dict:
    pr = state["pr"]
    reports_json = json.dumps(state.get("reports", []), ensure_ascii=False, indent=2)
    user = (
        f"Título do PR: {pr['title']}\n"
        f"Arquivos alterados: {', '.join(pr['changed_files'])}\n"
        f"Testes no CI: {'passaram' if pr['tests_passed'] else 'FALHARAM'}\n\n"
        f"<diff>\n{pr['diff']}\n</diff>\n\n"
        f"<specialist_reports>\n{reports_json}\n</specialist_reports>"
    )
    out, stats = call_structured("risk_judge", agents.system_prompt(agents.JUDGE_ROLE), user, RiskDecision)
    return {"risk": out.model_dump() if out else None, "stats": [stats.to_dict()]}


def make_single(tools: bool = False):
    def node(state: GateState) -> dict:
        return _single(state, tools)
    return node


def _single(state: GateState, tools: bool) -> dict:
    out, stats = _review_call("single_reviewer", agents.SINGLE_ROLE, state["pr"], SingleAgentOutput, tools)
    report = {"agent": "single_reviewer", "summary": None, "findings": [], "error": stats.error,
              "tool_calls": stats.tool_calls}
    risk = None
    if out is not None:
        report.update(summary=out.summary, findings=[f.model_dump() for f in out.findings])
        risk = {"risk": out.risk, "rationale": out.rationale, "key_findings": [f.title for f in out.findings]}
    return {"reports": [report], "risk": risk, "stats": [stats.to_dict()]}


def policy_gate(state: GateState) -> dict:
    findings = [f for r in state.get("reports", []) for f in r["findings"]]
    errors = [r["agent"] for r in state.get("reports", []) if r.get("error")]
    risk = (state.get("risk") or {}).get("risk")
    if state.get("risk") is None:
        errors.append("risk_judge")
    d = policy.decide(
        risk=risk,
        findings=findings,
        tests_passed=state["pr"]["tests_passed"],
        protected_paths=state.get("protected_paths", []),
        injection_signals=state.get("injection_signals", []),
        agent_errors=sorted(set(errors)),
    )
    return {"gate": {"decision": d.decision, "reasons": d.reasons}}


def human_review(state: GateState) -> dict:
    """Ponto crítico: o grafo PAUSA e só continua com a resposta de um humano."""
    answer = interrupt({
        "pr": state["pr"]["title"],
        "risk": state.get("risk"),
        "gate": state["gate"],
        "question": "Aprovar implantação em staging? (sim/não)",
    })
    return {"human": answer}


def deploy_staging(state: GateState) -> dict:
    target = "staging"
    guards.check_deploy_target(target)  # hook determinístico: nunca produção
    record = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "pr": state["pr"]["title"],
        "target": target,
        "approved_by": (state.get("human") or {}).get("reviewer", "policy:auto"),
    }
    DEPLOY_LOG.parent.mkdir(exist_ok=True)
    with DEPLOY_LOG.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    return {"deployment": record}


def finalize(state: GateState) -> dict:
    gate = state["gate"]["decision"]
    if state.get("deployment"):
        status = "deployed_to_staging"
    elif gate == policy.BLOCK:
        status = "blocked"
    elif state.get("human") and not state["human"].get("approved"):
        status = "rejected_by_human"
    else:
        status = "awaiting_human_approval"
    return {"final_status": status}


# ---------------- roteamento ----------------
def route_after_gate(state: GateState) -> str:
    d = state["gate"]["decision"]
    if d == policy.AUTO:
        return "deploy_staging"
    if d == policy.HUMAN and state.get("interactive"):
        return "human_review"
    return "finalize"


def route_after_human(state: GateState) -> str:
    return "deploy_staging" if (state.get("human") or {}).get("approved") else "finalize"


# ---------------- construção ----------------
MODES = ("multi", "single", "multi_tools", "single_tools")


def build_graph(mode: str = "multi"):
    if mode not in MODES:
        raise ValueError(f"modo desconhecido: {mode}")
    tools = mode.endswith("_tools")
    g = StateGraph(GateState)
    g.add_node("guard_pre", guard_pre)
    g.add_node("policy_gate", policy_gate)
    g.add_node("human_review", human_review)
    g.add_node("deploy_staging", deploy_staging)
    g.add_node("finalize", finalize)
    g.add_edge(START, "guard_pre")

    if mode.startswith("multi"):
        names = []
        for spec in agents.SPECIALISTS:
            g.add_node(spec["name"], make_specialist(spec, tools))
            g.add_edge("guard_pre", spec["name"])  # fan-out paralelo
            names.append(spec["name"])
        g.add_node("risk_judge", risk_judge)
        g.add_edge(names, "risk_judge")  # fan-in: espera os três
        g.add_edge("risk_judge", "policy_gate")
    else:
        g.add_node("single_reviewer", make_single(tools))
        g.add_edge("guard_pre", "single_reviewer")
        g.add_edge("single_reviewer", "policy_gate")

    g.add_conditional_edges("policy_gate", route_after_gate, ["deploy_staging", "human_review", "finalize"])
    g.add_conditional_edges("human_review", route_after_human, ["deploy_staging", "finalize"])
    g.add_edge("deploy_staging", "finalize")
    g.add_edge("finalize", END)
    return g.compile(checkpointer=InMemorySaver())


def summarize_stats(stats: list[dict[str, Any]]) -> dict:
    return {
        "calls": len(stats),
        "input_tokens": sum(s["input_tokens"] for s in stats),
        "output_tokens": sum(s["output_tokens"] for s in stats),
        "cache_read_tokens": sum(s["cache_read_tokens"] for s in stats),
        "cost_usd": round(sum(s["cost_usd"] for s in stats), 5),
        "llm_steps": sum(s.get("steps", 1) for s in stats),
        "tool_calls": sum(len(s.get("tool_calls", [])) for s in stats),
        # especialistas rodam em paralelo: latência total ≈ max(especialistas) + juiz
        "llm_latency_sum_s": round(sum(s["latency_s"] for s in stats), 2),
    }
