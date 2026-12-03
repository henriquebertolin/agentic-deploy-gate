#!/usr/bin/env python3
"""Hook PreToolUse do Claude Code: aplica as mesmas regras de deploy (gate/guards.py)
a qualquer agente de codificação que trabalhe neste repositório.

Recebe o JSON do evento no stdin; sair com código 2 bloqueia a ferramenta e devolve
a mensagem (stderr) ao agente.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from gate.guards import GuardViolation, check_shell_command, touched_protected_paths  # noqa: E402

event = json.load(sys.stdin)
tool = event.get("tool_name", "")
inp = event.get("tool_input", {}) or {}
try:
    if tool == "Bash":
        check_shell_command(inp.get("command", ""))
    elif tool in ("Edit", "Write", "MultiEdit"):
        path = inp.get("file_path", "")
        root = str(Path(__file__).resolve().parent.parent) + "/"
        rel = path.removeprefix(root)
        if touched_protected_paths([rel]):
            raise GuardViolation(f"'{rel}' é caminho protegido (REVIEW.md §3): altere via PR com aprovação humana")
except GuardViolation as e:
    print(str(e), file=sys.stderr)
    sys.exit(2)
sys.exit(0)
