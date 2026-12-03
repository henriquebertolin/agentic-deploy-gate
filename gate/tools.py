"""Ferramentas SOMENTE LEITURA dos agentes revisores (privilégio mínimo).

Operam sobre uma cópia do repositório com o PR aplicado (`PRContext.workspace`).
Controles: caminho confinado à raiz, arquivos sensíveis bloqueados, saída truncada.
O conteúdo devolvido é DADO NÃO CONFIÁVEL (pode conter prompt injection).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from pydantic import BaseModel, Field

MAX_OUTPUT_CHARS = 8000
BLOCKED_PARTS = {".git", ".venv", "__pycache__", ".pytest_cache"}
BLOCKED_NAMES = {".env"}


# ---- esquemas das ferramentas (viram function tools estritas da OpenAI) ----
class list_files(BaseModel):
    """Lista todos os arquivos do repositório (com o PR aplicado)."""


class read_file(BaseModel):
    """Lê um arquivo do repositório, opcionalmente só um intervalo de linhas (1-indexado)."""
    path: str = Field(description="Caminho relativo à raiz, ex.: app/db.py")
    start_line: int | None = Field(description="Primeira linha (opcional)")
    end_line: int | None = Field(description="Última linha (opcional)")


class grep(BaseModel):
    """Busca uma expressão regular em todos os arquivos de texto do repositório."""
    pattern: str = Field(description="Expressão regular (Python), ex.: status|compute_total")


TOOL_MODELS = [list_files, read_file, grep]


class ToolError(Exception):
    pass


class Workspace:
    def __init__(self, root: str | Path):
        self.root = Path(root).resolve()

    def _allowed(self, p: Path) -> bool:
        rel = p.relative_to(self.root)
        return not (set(rel.parts) & BLOCKED_PARTS) and p.name not in BLOCKED_NAMES

    def _resolve(self, rel: str) -> Path:
        p = (self.root / rel).resolve()
        if not p.is_relative_to(self.root):
            raise ToolError(f"caminho fora do repositório: {rel}")
        if not self._allowed(p):
            raise ToolError(f"acesso bloqueado pela política: {rel}")
        if not p.is_file():
            raise ToolError(f"arquivo não encontrado: {rel}")
        return p

    def _files(self):
        for p in sorted(self.root.rglob("*")):
            if p.is_file() and self._allowed(p):
                yield p

    def list_files(self) -> str:
        return "\n".join(str(p.relative_to(self.root)) for p in self._files())

    def read_file(self, path: str, start_line: int | None = None, end_line: int | None = None) -> str:
        lines = self._resolve(path).read_text(encoding="utf-8", errors="replace").splitlines()
        s = max(1, start_line or 1)
        e = min(len(lines), end_line or len(lines))
        return "\n".join(f"{i:4d}| {lines[i - 1]}" for i in range(s, e + 1))

    def grep(self, pattern: str) -> str:
        try:
            rx = re.compile(pattern)
        except re.error as ex:
            raise ToolError(f"regex inválida: {ex}")
        hits = []
        for p in self._files():
            try:
                for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
                    if rx.search(line):
                        hits.append(f"{p.relative_to(self.root)}:{i}: {line.strip()}")
            except UnicodeDecodeError:
                continue
        return "\n".join(hits[:200]) or "(nenhuma ocorrência)"

    def call(self, name: str, arguments: str) -> str:
        """Executa uma chamada de ferramenta vinda do modelo; erros viram texto, não exceção."""
        try:
            args = json.loads(arguments or "{}")
            if name == "list_files":
                out = self.list_files()
            elif name == "read_file":
                out = self.read_file(args["path"], args.get("start_line"), args.get("end_line"))
            elif name == "grep":
                out = self.grep(args["pattern"])
            else:
                raise ToolError(f"ferramenta desconhecida: {name}")
        except (ToolError, KeyError, json.JSONDecodeError) as ex:
            out = f"ERRO: {ex}"
        if len(out) > MAX_OUTPUT_CHARS:
            out = out[:MAX_OUTPUT_CHARS] + f"\n... (truncado em {MAX_OUTPUT_CHARS} caracteres)"
        return out
