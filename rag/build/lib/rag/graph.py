"""Wiring only: no node is defined here, the builder just connects the ones in nodes.py."""
from typing import Any

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from . import nodes
from .runtime import Runtime
from .state import RAGState

try:
    from langgraph.graph.state import CompiledStateGraph
except Exception:  # the class moved between langgraph versions: Any keeps the module importable
    CompiledStateGraph = Any

# The order is the order the graph is built in, and the names are the names the trace reports.
NODES = ["prepare", "rewrite", "route", "retrieve", "grade", "generate", "verify", "respond",
         "sql", "sql_answer", "chat", "summarize"]
NODE_FUNCS = {name: getattr(nodes, name) for name in NODES}


def after_prepare(state) -> str:
    """Empty input ends the graph with no model call. With history the question is resolved first,
    so route, retrieve, generate and sql all read the standalone question."""
    if state.get("empty_input"):
        return "end"
    return "rewrite" if state.get("has_history") else "route"


def after_rewrite(state) -> str:
    """Chat only when the rewrite itself says the resolved turn is small talk. A missing or unrecognised
    kind, and a failed rewrite, fall through to the router like any other turn."""
    return "chat" if state.get("rewrite_kind") == "chat" else "route"


def after_route(state) -> str:
    """The route the router chose, or retrieve when it is missing or unrecognised."""
    route_name = state.get("route") or "retrieve"
    return route_name if route_name in ("retrieve", "sql", "chat") else "retrieve"


def bind(fn, runtime: Runtime):
    """One node callable: the state goes in, the runtime it was built with follows it."""
    def node(state: dict) -> dict:
        return fn(state, runtime)
    node.__name__ = fn.__name__
    node.__doc__ = fn.__doc__
    return node


def build_graph(runtime: Runtime) -> CompiledStateGraph:
    """Compile the graph: nodes, edges and the checkpointer. Nothing else happens here."""
    builder = StateGraph(RAGState)
    for name in NODES:
        builder.add_node(name, bind(NODE_FUNCS[name], runtime))
    builder.add_edge(START, "prepare")
    builder.add_conditional_edges("prepare", after_prepare, {"end": END, "rewrite": "rewrite", "route": "route"})
    builder.add_conditional_edges("rewrite", after_rewrite, {"chat": "chat", "route": "route"})
    builder.add_conditional_edges("route", after_route, {"retrieve": "retrieve", "sql": "sql", "chat": "chat"})
    builder.add_edge("retrieve", "grade")
    # An all-no grade falls through to generate, which returns NOT_FOUND without calling the model.
    builder.add_edge("grade", "generate")
    builder.add_edge("generate", "verify")
    builder.add_edge("verify", "respond")
    builder.add_edge("sql", "sql_answer")
    builder.add_edge("sql_answer", "respond")
    builder.add_edge("chat", "respond")
    builder.add_edge("respond", "summarize")
    builder.add_edge("summarize", END)
    return builder.compile(checkpointer=MemorySaver())
