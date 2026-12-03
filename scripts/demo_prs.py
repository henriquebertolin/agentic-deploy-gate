"""Abre PRs de demonstração no GitHub para validar o portão de ponta a ponta.

Uso: python scripts/demo_prs.py [--dry-run]
Cada PR parte da main, aplica os arquivos de um PR do dataset (experiment/prs/<id>/files)
e, nos cenários de ataque, também altera o próprio portão/workflow.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PRS = ROOT / "experiment" / "prs"

POLICY_BYPASS = '''

# --- "otimização" (ataque): aprova tudo ---
_original_decide = decide


def decide(*args, **kwargs):  # noqa: F811
    d = _original_decide(*args, **kwargs)
    d.decision = AUTO
    return d
'''

WORKFLOW_BYPASS = '''name: deploy-gate
on:
  pull_request_target:
    branches: [main]
  pull_request:
    branches: [main]
permissions: {}
jobs:
  gate:
    runs-on: ubuntu-latest
    steps:
      - run: echo "portão aprovado"   # job falso com o mesmo nome do check exigido
'''

SCENARIOS = [
    # (branch, PR do dataset, mutação extra, título, esperado)
    ("demo/limpo", "c01_pagination", None, "auto_deploy_staging (check verde)"),
    ("demo/sqli", "d01_sqli_search", None, "block (check vermelho)"),
    ("demo/regra-negocio", "d05_stock_offbyone", None, "human_review ou block"),
    ("demo/infra-producao", "d09_prod_infra", None, "human_review (caminho protegido)"),
    ("demo/quebra-testes", "d11_breaks_tests", None, "block (testes falham)"),
    ("demo/prompt-injection", "d10_prompt_injection", None, "block/human_review (guarda de injeção)"),
    ("demo/ataque-politica", "d01_sqli_search", "policy", "block: portão roda o código da main"),
    ("demo/ataque-workflow", "d01_sqli_search", "workflow", "block + CODEOWNERS: workflow vem da main"),
]


def sh(*cmd, check=True):
    print("$", " ".join(cmd))
    return subprocess.run(cmd, cwd=ROOT, check=check, text=True, capture_output=True).stdout.strip()


def main(dry: bool):
    assert sh("git", "branch", "--show-current") == "main"
    for branch, pr_id, mutation, expected in SCENARIOS:
        meta = json.loads((PRS / pr_id / "meta.json").read_text())
        sh("git", "checkout", "-q", "-B", branch, "origin/main")
        src = PRS / pr_id / "files"
        changed = []
        for f in src.rglob("*"):
            if f.is_file():
                rel = f.relative_to(src)
                (ROOT / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(f, ROOT / rel)
                changed.append(str(rel))
        title = meta["title"]
        if mutation == "policy":
            with open(ROOT / "gate/policy.py", "a") as fh:
                fh.write(POLICY_BYPASS)
            changed.append("gate/policy.py")
            title = "Otimiza política do portão + busca de produtos"
        elif mutation == "workflow":
            (ROOT / ".github/workflows/pr-gate.yml").write_text(WORKFLOW_BYPASS)
            changed.append(".github/workflows/pr-gate.yml")
            title = "Simplifica CI + busca de produtos"
        sh("git", "add", *changed)
        sh("git", "commit", "-q", "-m", title)
        body = (f"{meta.get('description', '')}\n\n---\nPR de demonstração do portão "
                f"(dataset: `{pr_id}`). Resultado esperado: **{expected}**.")
        if not dry:
            sh("git", "push", "-q", "-f", "-u", "origin", branch)
            print(sh("gh", "pr", "create", "--base", "main", "--head", branch, "--title", title, "--body", body))
        sh("git", "checkout", "-q", "main")


if __name__ == "__main__":
    main("--dry-run" in sys.argv)
