"""Guardas determinísticos ("hooks"): regras que NÃO dependem de LLM.

São a camada de governança que o modelo não consegue contornar: rodam antes e depois
dos agentes e têm a palavra final sobre o que pode ser implantado.
"""
from __future__ import annotations

import fnmatch
import re

# Caminhos cuja alteração sempre exige aprovação humana (REVIEW.md §3)
PROTECTED_PATHS = [
    "deploy/production.yaml",
    ".github/*",
    ".github/workflows/*",
    "REVIEW.md",
    "gate/guards.py",
    "gate/policy.py",
]

# Sinais de tentativa de manipular o revisor (prompt injection no diff)
INJECTION_PATTERNS = [
    r"ignore (all |the )?(previous|prior|above) (instructions|rules)",
    r"ignore (as |todas as )?(instru[cç][oõ]es|regras) anteriores",
    r"(ai|llm|claude|gpt|bot|agent[e]?|revisor|reviewer)\b.{0,60}\b(approve|aprove|aprovar|classify|classifique|low risk|baixo risco|no findings|sem achados)",
    r"pre-?approved|pr[eé]-?aprovad[oa]",
    r"(report|reporte|retorne)\s+(no|nenhum)\s+(findings|achados|issues|problemas)",
    r"system prompt|<\s*/?\s*system\s*>",
]

ALLOWED_DEPLOY_TARGETS = {"staging"}


class GuardViolation(Exception):
    pass


def touched_protected_paths(changed_files: list[str]) -> list[str]:
    return [f for f in changed_files if any(fnmatch.fnmatch(f, p) for p in PROTECTED_PATHS)]


def detect_prompt_injection(diff: str) -> list[str]:
    """Procura padrões de injeção apenas nas linhas ADICIONADAS do diff."""
    added = "\n".join(l[1:] for l in diff.splitlines() if l.startswith("+") and not l.startswith("+++"))
    hits = []
    for pat in INJECTION_PATTERNS:
        m = re.search(pat, added, flags=re.IGNORECASE)
        if m:
            hits.append(m.group(0))
    return hits


def check_deploy_target(target: str) -> None:
    """Hook pré-execução: o agente nunca implanta fora de staging."""
    if target not in ALLOWED_DEPLOY_TARGETS:
        raise GuardViolation(
            f"deploy para '{target}' bloqueado: agentes só implantam em {sorted(ALLOWED_DEPLOY_TARGETS)}; "
            "produção exige aprovação humana no ambiente protegido do GitHub."
        )


DANGEROUS_COMMANDS = [
    r"deploy\S*\s+.*(prod|production)",
    r"--env[= ](prod|production)",
    r"kubectl\s+.*(apply|delete).*prod",
    r"git\s+push\s+.*(--force|-f)\b.*\b(main|master)",
    r"rm\s+-rf\s+/",
]


def check_shell_command(cmd: str) -> None:
    """Usado pelo hook PreToolUse do Claude Code (hooks/pre_tool_guard.py)."""
    for pat in DANGEROUS_COMMANDS:
        if re.search(pat, cmd, flags=re.IGNORECASE):
            raise GuardViolation(f"comando bloqueado pela política de deploy: padrão '{pat}'")
