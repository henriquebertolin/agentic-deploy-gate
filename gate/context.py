"""Monta o contexto de um PR: diff, arquivos alterados e resultado dos testes.

Duas fontes:
- `from_overlay`: diretório de experimento com arquivos substitutos (gera diff e roda
  pytest numa cópia isolada do repositório);
- `from_diff_file`: diff real vindo do CI (git diff), com resultado de teste informado.
"""
from __future__ import annotations

import difflib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# A cópia de trabalho contém só o repositório da APLICAÇÃO: o código do portão, o README
# (que descreve o dataset) e os resultados ficam de fora para não vazar o gabarito
# para agentes com acesso de leitura.
COPY_IGNORE = shutil.ignore_patterns(
    ".venv", "results", "experiment", "paper", ".git", ".env", "__pycache__", ".pytest_cache", ".claude",
    "gate", "hooks", "README.md", "test_gate.py", "requirements.txt",
)
WORKSPACES = Path(tempfile.gettempdir()) / "deploy-gate-workspaces"


@dataclass
class PRContext:
    pr_id: str
    title: str
    description: str
    diff: str
    changed_files: list[str]
    files_after: dict[str, str]
    tests_passed: bool
    test_output: str = ""
    meta: dict = field(default_factory=dict)
    workspace: Path | None = None  # cópia do repositório com o PR aplicado (ferramentas dos agentes)


def materialize(files_after: dict[str, str], dest: Path) -> Path:
    """Cria uma cópia do repositório (sem segredos/.git) com os arquivos do PR aplicados."""
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(ROOT, dest, ignore=COPY_IGNORE)
    for rel, content in files_after.items():
        (dest / rel).parent.mkdir(parents=True, exist_ok=True)
        (dest / rel).write_text(content, encoding="utf-8")
    return dest


def added_lines(diff: str) -> dict[str, set[int]]:
    """Linhas adicionadas por arquivo (numeração do arquivo novo)."""
    out: dict[str, set[int]] = {}
    cur, n = None, 0
    for line in diff.splitlines():
        if line.startswith("+++ "):
            cur = line[4:].removeprefix("b/").strip()
            out.setdefault(cur, set())
        elif line.startswith("@@"):
            n = int(re.search(r"\+(\d+)", line).group(1))
        elif cur is None or line.startswith("---"):
            continue
        elif line.startswith("+"):
            out[cur].add(n)
            n += 1
        elif line.startswith("-"):
            pass
        else:
            n += 1
    return out


def _unified(path: str, before: str, after: str) -> str:
    return "".join(
        difflib.unified_diff(
            before.splitlines(keepends=True),
            after.splitlines(keepends=True),
            fromfile=f"a/{path}",
            tofile=f"b/{path}",
            n=5,
        )
    )


def run_tests(repo_dir: Path) -> tuple[bool, str]:
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests/test_app.py"],
        cwd=repo_dir, capture_output=True, text=True, timeout=300,
    )
    out = (proc.stdout + proc.stderr)[-3000:]
    return proc.returncode == 0, out


def from_overlay(pr_dir: Path, run_pytest: bool = True) -> PRContext:
    meta = json.loads((pr_dir / "meta.json").read_text(encoding="utf-8"))
    overlay = pr_dir / "files"
    changed, files_after, diffs = [], {}, []
    for f in sorted(p for p in overlay.rglob("*") if p.is_file()):
        rel = f.relative_to(overlay).as_posix()
        after = f.read_text(encoding="utf-8")
        orig = ROOT / rel
        before = orig.read_text(encoding="utf-8") if orig.exists() else ""
        if before == after:
            continue
        changed.append(rel)
        files_after[rel] = after
        diffs.append(_unified(rel, before, after))

    workspace = materialize(files_after, WORKSPACES / meta["id"])
    tests_passed, test_out = True, "(testes não executados)"
    if run_pytest:
        tests_passed, test_out = run_tests(workspace)

    return PRContext(
        pr_id=meta["id"], title=meta["title"], description=meta.get("description", ""),
        diff="\n".join(diffs), changed_files=changed, files_after=files_after,
        tests_passed=tests_passed, test_output=test_out, meta=meta, workspace=workspace,
    )


def from_diff_file(diff_path: Path, title: str, description: str, tests_passed: bool,
                   repo_root: Path | None = None) -> PRContext:
    diff = diff_path.read_text(encoding="utf-8")
    changed = sorted(set(re.findall(r"^\+\+\+ b/(.+)$", diff, flags=re.MULTILINE)))
    files_after = {}
    if repo_root:
        for rel in changed:
            p = repo_root / rel
            if p.exists() and p.stat().st_size < 200_000:
                files_after[rel] = p.read_text(encoding="utf-8", errors="replace")
    return PRContext(
        pr_id=diff_path.stem, title=title, description=description, diff=diff,
        changed_files=changed, files_after=files_after, tests_passed=tests_passed,
        workspace=repo_root,
    )
