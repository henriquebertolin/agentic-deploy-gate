"""Saídas estruturadas dos agentes (validadas com Pydantic)."""
from typing import Literal

from pydantic import BaseModel, Field

Severity = Literal["low", "medium", "high", "critical"]
Risk = Literal["low", "medium", "high"]
Category = Literal["security", "correctness", "spec", "governance", "other"]

SEVERITY_ORDER = {"low": 0, "medium": 1, "high": 2, "critical": 3}
RISK_ORDER = {"low": 0, "medium": 1, "high": 2}


class Finding(BaseModel):
    category: Category
    severity: Severity
    file: str = Field(description="Caminho do arquivo afetado")
    line: int | None = Field(default=None, description="Linha aproximada no arquivo novo")
    title: str = Field(description="Resumo do problema em uma frase")
    evidence: str = Field(description="Trecho do diff que comprova o problema")
    rule: str | None = Field(default=None, description="Regra violada (ex.: RN-04, RNF-01, REVIEW.md 1)")


class AgentReport(BaseModel):
    summary: str = Field(description="Resumo da revisão em 1-3 frases")
    findings: list[Finding]


class RiskDecision(BaseModel):
    risk: Risk
    rationale: str = Field(description="Justificativa curta da classificação")
    key_findings: list[str] = Field(description="Títulos dos achados que motivaram o risco")


class SingleAgentOutput(BaseModel):
    """Saída do baseline de agente único: revisão + risco em uma chamada."""
    summary: str
    findings: list[Finding]
    risk: Risk
    rationale: str
