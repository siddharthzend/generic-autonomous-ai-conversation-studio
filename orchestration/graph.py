from __future__ import annotations

from typing import Awaitable, Callable

from orchestration.state import ConversationState


try:
    from langgraph.graph import END, StateGraph

    LANGGRAPH_AVAILABLE = True
except Exception:
    LANGGRAPH_AVAILABLE = False
    END = "__end__"
    StateGraph = None


Generate = Callable[[ConversationState], Awaitable[dict]]


class AutonomousConversationGraph:
    def __init__(self, generate_a: Generate, generate_b: Generate) -> None:
        self.generate_a = generate_a
        self.generate_b = generate_b
        self.compiled = None
        if LANGGRAPH_AVAILABLE:
            graph = StateGraph(ConversationState)
            graph.add_node("agent_a", self._generate_a)
            graph.add_node("agent_b", self._generate_b)
            graph.set_entry_point("agent_b")
            graph.add_edge("agent_b", "agent_a")
            graph.add_edge("agent_a", END)
            self.compiled = graph.compile()

    async def _generate_a(self, state: ConversationState) -> ConversationState:
        result = await self.generate_a(state)
        state["speaker"] = "A"
        state["messages"] = state.get("messages", []) + [result]
        return state

    async def _generate_b(self, state: ConversationState) -> ConversationState:
        result = await self.generate_b(state)
        state["speaker"] = "B"
        state["messages"] = state.get("messages", []) + [result]
        return state

    async def run_turn(self, state: ConversationState) -> ConversationState:
        if self.compiled is not None:
            return await self.compiled.ainvoke(state)
        state = await self._generate_b(state)
        state = await self._generate_a(state)
        return state
