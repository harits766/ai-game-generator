"""Agent LangChain (create_agent = ReAct loop di atas LangGraph) + pengaman pemakaian API.

Middleware yang dipasang:
- ModelFallbackMiddleware : kalau Gemini gagal/kuota habis -> otomatis pakai OpenAI
- ModelCallLimitMiddleware: maks MAX_AGENT_STEPS panggilan LLM per pesan user
- ToolCallLimitMiddleware : create_room maks 1x per pesan, register_custom_game maks 1x,
                            total tool call maks 8 per pesan
- RateLimitMarker         : tiap panggilan model dicatat ke ledger (core/llm.py)

Dipakai studio Streamlit lama (run_agent) dan chat di studio web (stream_agent, tools-nya di api/chat.py).
"""
from __future__ import annotations

import json
import time
from typing import Callable, Iterator

from langchain.agents import create_agent
from langchain.agents.middleware import (AgentMiddleware, ModelCallLimitMiddleware,
                                         ModelFallbackMiddleware, ToolCallLimitMiddleware)
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.tools import StructuredTool

from .config import MAX_AGENT_STEPS
from .llm import (BudgetExceeded, Call, _model_id, cost, is_openai, is_rate_limit, mark_rate_limited,
                  openai_budget_ok, record, usage)


class RateLimitMarker(AgentMiddleware):
    """Pengaman kuota & biaya di setiap percobaan model:
    - model yang kena 429 dicatat supaya pesan berikutnya langsung pakai cadangan
    - tiap percobaan dicatat ke ledger, dan OpenAI (berbayar) ditolak kalau batas biayanya tercapai
    """

    def wrap_model_call(self, request, handler):
        model, paid = _model_id(request.model) or type(request.model).__name__, is_openai(request.model)
        if paid and not openai_budget_ok():
            raise BudgetExceeded("batas OpenAI tercapai")
        start, tok, err = time.monotonic(), (0, 0), ""
        try:
            response = handler(request)
            tok = usage(next((m for m in response.result if isinstance(m, AIMessage)), None))
            return response
        except Exception as e:
            if is_rate_limit(e):
                mark_rate_limited(e, model)
            err = f"{type(e).__name__}: {str(e)[:120]}"
            raise
        finally:
            record(Call("chat", "openai" if paid else "gemini", model, not err, int((time.monotonic() - start) * 1000),
                        *tok, cost(model, *tok), err[:160]))


class FinishAfter(AgentMiddleware):
    """Begitu tool `after` udah jalan, model wajib manggil salah satu tool penutup.

    Tanpa ini Gemini kadang nulis jawabannya sebagai teks biasa, jadi ga ada pilihan yang bisa ditampilin.
    """

    def __init__(self, after: str, final: tuple[str, ...]):
        super().__init__()
        self.after, self.final = after, final

    def wrap_model_call(self, request, handler):
        turn = request.messages[max(i for i, m in enumerate(request.messages) if isinstance(m, HumanMessage)):]
        if any(isinstance(m, ToolMessage) and m.name == self.after for m in turn):
            request = request.override(tools=[t for t in request.tools if t.name in self.final], tool_choice="any")
        return handler(request)


def to_langchain_tools(spec: dict[str, tuple[str, dict, Callable]], trace: list[dict],
                       final: tuple[str, ...] = ()) -> list[StructuredTool]:
    """Bungkus fungsi Python biasa jadi tool LangChain + catat setiap pemanggilan ke `trace`.

    final = nama tool yang nutup giliran: agent berhenti tanpa manggil model lagi.
    """
    tools = []
    for name, (desc, schema, fn) in spec.items():
        def _run(_fn=fn, _name=name, **kwargs):
            try:
                out = _fn(**kwargs)
            except Exception as e:
                out = {"error": f"{type(e).__name__}: {e}"}
            trace.append({"tool": _name, "args": kwargs, "result": out})
            return json.dumps(out, ensure_ascii=False, default=str)[:6000]
        tools.append(StructuredTool.from_function(func=_run, name=name, description=desc,
                                                  args_schema=schema, return_direct=name in final))
    return tools


def build_agent(models: list, tools: list, system: str, max_calls: int = MAX_AGENT_STEPS, extra: tuple = ()):
    middleware = [
        ModelCallLimitMiddleware(run_limit=max_calls, exit_behavior="end"),
        ToolCallLimitMiddleware(tool_name="create_room", run_limit=1),
        ToolCallLimitMiddleware(tool_name="register_custom_game", run_limit=1),
        ToolCallLimitMiddleware(run_limit=8),
        *extra,
    ]
    if len(models) > 1:
        middleware.insert(0, ModelFallbackMiddleware(*models[1:]))
    middleware.append(RateLimitMarker())     # paling dalam: melihat setiap percobaan model
    return create_agent(models[0], tools=tools, system_prompt=system, middleware=middleware,
                        name="game_master")


def _messages(history: list[dict]) -> list:
    return [HumanMessage(m["content"]) if m["role"] == "user" else AIMessage(m["content"]) for m in history]


def _text(messages: list) -> str:
    final = next((m for m in reversed(messages) if isinstance(m, AIMessage) and m.content), None)
    text = final.content if final else ""
    if isinstance(text, list):   # beberapa model mengembalikan list blok konten
        text = "".join(b.get("text", "") if isinstance(b, dict) else str(b) for b in text)
    return text


def stream_agent(models: list, spec: dict, system: str, history: list[dict], after: str,
                 final: tuple[str, ...], max_calls: int) -> Iterator[dict]:
    """Kayak run_agent, tapi tiap tool yang selesai jalan langsung di-yield, ditutup {"text": jawaban terakhir}.

    Setelah tool `after` jalan, model wajib nutup giliran lewat salah satu tool `final`.
    """
    trace: list[dict] = []
    agent = build_agent(models, to_langchain_tools(spec, trace, final), system, max_calls,
                        (FinishAfter(after, final),))
    sent, state = 0, {"messages": []}
    for state in agent.stream({"messages": _messages(history)}, stream_mode="values"):
        yield from trace[sent:]
        sent = len(trace)
    yield {"text": _text(state["messages"][len(history):])}


def run_agent(models: list, spec: dict, system: str, history: list[dict]) -> tuple[str, list[dict]]:
    trace: list[dict] = []
    agent = build_agent(models, to_langchain_tools(spec, trace), system)
    result = agent.invoke({"messages": _messages(history)})
    return _text(result["messages"]), trace
