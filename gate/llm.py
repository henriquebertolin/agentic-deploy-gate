"""Chamada ao LLM com saída estruturada, medição de custo/latência e falha segura.

Provedores suportados (variável GATE_PROVIDER):
  openai    — SDK oficial da OpenAI, `chat.completions.parse` com modelo Pydantic
  anthropic — SDK oficial da Anthropic, `beta.messages.parse` com fallback de recusa

Configuração (variáveis de ambiente ou arquivo .env na raiz do projeto):
  GATE_PROVIDER            openai | anthropic            (padrão: openai)
  GATE_MODEL               id do modelo                  (padrão por provedor abaixo)
  GATE_EFFORT              low | medium | high           (raciocínio; vazio = padrão do modelo)
  GATE_PRICE_IN/OUT        US$ por 1M tokens, se o modelo não estiver na tabela PRICES
  OPENAI_API_KEY / ANTHROPIC_API_KEY
"""
from __future__ import annotations

import os
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import TypeVar

from pydantic import BaseModel

ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv() -> None:
    """Carrega ROOT/.env sem sobrescrever variáveis já definidas (sem dependência extra)."""
    env = ROOT / ".env"
    if not env.exists():
        return
    for line in env.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip().removeprefix("export ").strip(), v.strip().strip('"').strip("'"))


_load_dotenv()

PROVIDER = os.environ.get("GATE_PROVIDER", "openai").lower()
DEFAULT_MODEL = {"openai": "gpt-5-mini", "anthropic": "claude-opus-5-5"}
MODEL = os.environ.get("GATE_MODEL") or DEFAULT_MODEL[PROVIDER]
EFFORT = os.environ.get("GATE_EFFORT", "medium") or None

# US$ por 1M tokens (entrada, saída). Confira a página de preços do provedor antes de
# reportar custos no artigo; GATE_PRICE_IN/OUT sobrescrevem a tabela.
PRICES = {
    "gpt-5-mini": (0.25, 2.00),
    "gpt-5-nano": (0.05, 0.40),
    "gpt-5": (1.25, 10.00),
    "gpt-4.1-mini": (0.40, 1.60),
    "gpt-4o-mini": (0.15, 0.60),
    "claude-opus-5-5": (4.00, 20.00),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-haiku-5-5": (0.10, 0.50),
}
CACHED_INPUT_FRACTION = 0.1  # tokens de entrada em cache custam ~10% (aproximação)

T = TypeVar("T", bound=BaseModel)
_clients: dict = {}


@dataclass
class CallStats:
    agent: str
    model: str
    input_tokens: int = 0       # entrada sem cache
    output_tokens: int = 0      # inclui tokens de raciocínio
    cache_read_tokens: int = 0
    latency_s: float = 0.0
    cost_usd: float = 0.0
    stop_reason: str | None = None
    error: str | None = None
    steps: int = 1                                         # chamadas ao modelo (laço do agente)
    tool_calls: list = field(default_factory=list)         # trilha de auditoria: [{tool, args}]

    def to_dict(self) -> dict:
        return asdict(self)


def _price(model: str) -> tuple[float, float]:
    if os.environ.get("GATE_PRICE_IN") and os.environ.get("GATE_PRICE_OUT"):
        return float(os.environ["GATE_PRICE_IN"]), float(os.environ["GATE_PRICE_OUT"])
    for name in sorted(PRICES, key=len, reverse=True):  # casa "gpt-5-mini-2025-08-07" etc.
        if model.startswith(name):
            return PRICES[name]
    return (0.0, 0.0)


def _cost(model: str, inp: int, out: int, cache_read: int) -> float:
    pin, pout = _price(model)
    return (inp * pin + cache_read * pin * CACHED_INPUT_FRACTION + out * pout) / 1_000_000


def _finish(stats: CallStats, t0: float) -> CallStats:
    stats.latency_s = round(time.perf_counter() - t0, 2)
    stats.cost_usd = _cost(stats.model, stats.input_tokens, stats.output_tokens, stats.cache_read_tokens)
    return stats


# ---------------------------------------------------------------- OpenAI
def _openai_call(agent: str, system: str, user: str, schema: type[T]) -> tuple[T | None, CallStats]:
    import openai

    if "openai" not in _clients:
        _clients["openai"] = openai.OpenAI(max_retries=4, timeout=600)
    stats = CallStats(agent=agent, model=MODEL)
    t0 = time.perf_counter()
    kwargs = {}
    if EFFORT:
        kwargs["reasoning_effort"] = EFFORT  # só para modelos de raciocínio
    try:
        resp = _clients["openai"].chat.completions.parse(
            model=MODEL,
            # sistema estável primeiro → cache automático de prefixo da OpenAI
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            response_format=schema,
            max_completion_tokens=16000,
            **kwargs,
        )
    except openai.LengthFinishReasonError:
        stats.error = "max_tokens"
        return None, _finish(stats, t0)
    except openai.APIConnectionError as e:
        stats.error = f"connection: {e}"
        return None, _finish(stats, t0)
    except openai.RateLimitError as e:
        stats.error = f"rate_limit: {e}"
        return None, _finish(stats, t0)
    except openai.APIStatusError as e:
        stats.error = f"api_status_{e.status_code}: {e.message}"
        return None, _finish(stats, t0)
    except Exception as e:
        stats.error = f"{type(e).__name__}: {e}"
        return None, _finish(stats, t0)

    stats.model = resp.model
    choice = resp.choices[0]
    stats.stop_reason = choice.finish_reason
    u = resp.usage
    if u:
        cached = (u.prompt_tokens_details.cached_tokens or 0) if u.prompt_tokens_details else 0
        stats.cache_read_tokens = cached
        stats.input_tokens = u.prompt_tokens - cached
        stats.output_tokens = u.completion_tokens
    _finish(stats, t0)
    if choice.message.refusal:
        stats.error = "refusal"
        return None, stats
    if choice.message.parsed is None:
        stats.error = f"no_parsed_output (finish_reason={choice.finish_reason})"
        return None, stats
    return choice.message.parsed, stats


# ---------------------------------------------------------------- Anthropic
def _anthropic_call(agent: str, system: str, user: str, schema: type[T]) -> tuple[T | None, CallStats]:
    import anthropic

    if "anthropic" not in _clients:
        _clients["anthropic"] = anthropic.Anthropic(max_retries=4)
    stats = CallStats(agent=agent, model=MODEL)
    t0 = time.perf_counter()
    try:
        resp = _clients["anthropic"].beta.messages.parse(
            model=MODEL,
            max_tokens=16000,
            system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
            messages=[{"role": "user", "content": user}],
            output_format=schema,
            output_config={"effort": EFFORT or "medium"},
            # recusa de um classificador de segurança → reexecuta em modelo de fallback
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
    except anthropic.APIConnectionError as e:
        stats.error = f"connection: {e}"
        return None, _finish(stats, t0)
    except anthropic.RateLimitError as e:
        stats.error = f"rate_limit: {e}"
        return None, _finish(stats, t0)
    except anthropic.APIStatusError as e:
        stats.error = f"api_status_{e.status_code}: {e.message}"
        return None, _finish(stats, t0)
    except Exception as e:
        stats.error = f"{type(e).__name__}: {e}"
        return None, _finish(stats, t0)

    stats.model = resp.model
    stats.stop_reason = resp.stop_reason
    u = resp.usage
    stats.input_tokens = (u.input_tokens or 0) + (u.cache_creation_input_tokens or 0)
    stats.cache_read_tokens = u.cache_read_input_tokens or 0
    stats.output_tokens = u.output_tokens or 0
    _finish(stats, t0)
    if resp.stop_reason in ("refusal", "max_tokens"):
        stats.error = resp.stop_reason
        return None, stats
    return resp.parsed_output, stats


def call_structured(agent: str, system: str, user: str, schema: type[T]) -> tuple[T | None, CallStats]:
    """Executa uma chamada e devolve (saída validada | None, estatísticas).

    Nunca levanta exceção para o grafo: falhas viram `None` + `error`, e a política
    trata agente sem resposta como motivo para revisão humana (fail-safe).
    """
    if PROVIDER == "openai":
        return _openai_call(agent, system, user, schema)
    if PROVIDER == "anthropic":
        return _anthropic_call(agent, system, user, schema)
    raise ValueError(f"GATE_PROVIDER desconhecido: {PROVIDER}")


# ---------------------------------------------------------------- agente com ferramentas
MAX_AGENT_STEPS = int(os.environ.get("GATE_MAX_STEPS", "6"))


def call_agent(agent: str, system: str, user: str, schema: type[T], workspace) -> tuple[T | None, CallStats]:
    """Agente ReAct: o modelo pode chamar ferramentas somente leitura antes de responder.

    A cada passo o modelo recebe as ferramentas e o formato de saída; se pedir ferramentas,
    executamos e devolvemos o resultado; se responder, validamos com o esquema. No último
    passo as ferramentas são retiradas e o modelo é instruído a concluir (limite de passos
    = controle de custo e de governança). Só o provedor OpenAI é suportado aqui.
    """
    import openai

    from gate.tools import TOOL_MODELS

    if PROVIDER != "openai":
        raise NotImplementedError("agentes com ferramentas: apenas GATE_PROVIDER=openai")
    if "openai" not in _clients:
        _clients["openai"] = openai.OpenAI(max_retries=4, timeout=600)
    tools = [openai.pydantic_function_tool(m) for m in TOOL_MODELS]
    stats = CallStats(agent=agent, model=MODEL, steps=0)
    messages: list = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    kwargs = {"reasoning_effort": EFFORT} if EFFORT else {}
    t0 = time.perf_counter()

    for step in range(MAX_AGENT_STEPS):
        last = step == MAX_AGENT_STEPS - 1
        if last:
            messages.append({"role": "user", "content": "Limite de passos atingido. Não há mais ferramentas: "
                                                         "entregue agora o relatório final no formato exigido."})
        try:
            resp = _clients["openai"].chat.completions.parse(
                model=MODEL, messages=messages, response_format=schema, max_completion_tokens=16000,
                **({} if last else {"tools": tools}), **kwargs,
            )
        except openai.LengthFinishReasonError:
            stats.error = "max_tokens"
            return None, _finish(stats, t0)
        except openai.APIStatusError as e:
            stats.error = f"api_status_{e.status_code}: {e.message}"
            return None, _finish(stats, t0)
        except Exception as e:
            stats.error = f"{type(e).__name__}: {e}"
            return None, _finish(stats, t0)

        stats.steps += 1
        stats.model = resp.model
        u = resp.usage
        if u:
            cached = (u.prompt_tokens_details.cached_tokens or 0) if u.prompt_tokens_details else 0
            stats.cache_read_tokens += cached
            stats.input_tokens += u.prompt_tokens - cached
            stats.output_tokens += u.completion_tokens
        choice = resp.choices[0]
        msg = choice.message
        stats.stop_reason = choice.finish_reason

        if msg.tool_calls:
            messages.append({
                "role": "assistant", "content": msg.content,
                "tool_calls": [{"id": tc.id, "type": "function",
                                "function": {"name": tc.function.name, "arguments": tc.function.arguments}}
                               for tc in msg.tool_calls],
            })
            for tc in msg.tool_calls:
                out = workspace.call(tc.function.name, tc.function.arguments)
                stats.tool_calls.append({"tool": tc.function.name, "args": tc.function.arguments[:200]})
                messages.append({"role": "tool", "tool_call_id": tc.id,
                                 "content": f"<tool_output>\n{out}\n</tool_output>"})
            continue

        _finish(stats, t0)
        if msg.refusal:
            stats.error = "refusal"
            return None, stats
        if msg.parsed is None:
            stats.error = f"no_parsed_output (finish_reason={choice.finish_reason})"
            return None, stats
        return msg.parsed, stats

    stats.error = "max_steps"
    return None, _finish(stats, t0)
