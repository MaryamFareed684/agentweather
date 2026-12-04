"""Toy LangGraph: three nodes add text to a state, one conditional edge."""
from typing import TypedDict
from langgraph.graph import StateGraph, START, END


class State(TypedDict):
    text: str
    count: int


def node_a(state: State) -> dict:
    return {"text": state["text"] + " A", "count": state["count"] + 1}


def node_b(state: State) -> dict:
    return {"text": state["text"] + " B", "count": state["count"] + 1}


def node_c(state: State) -> dict:
    return {"text": state["text"] + " C", "count": state["count"] + 1}


def choose(state: State) -> str:
    """Conditional edge: run node_b only if the text is short."""
    return "b" if len(state["text"]) < 3 else "c"


g = StateGraph(State)
g.add_node("a", node_a)
g.add_node("b", node_b)
g.add_node("c", node_c)
g.add_edge(START, "a")
g.add_conditional_edges("a", choose, {"b": "b", "c": "c"})
g.add_edge("b", "c")
g.add_edge("c", END)
app = g.compile()

if __name__ == "__main__":
    print("start empty :", app.invoke({"text": "", "count": 0}))
    print("start long  :", app.invoke({"text": "xxxx", "count": 0}))