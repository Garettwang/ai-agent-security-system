from __future__ import annotations

from typing import Any, TypedDict

from langgraph.graph import END, StateGraph

from .middleware import SecurityMiddleware, auth_node, policy_node, route_after_auth, route_after_policy


class AgentState(TypedDict, total=False):
    command: str
    risk_level: str
    auth_signal: str
    result: str
    permission_error: str


def build_agent_graph(middleware: SecurityMiddleware):
    graph = StateGraph(AgentState)

    graph.add_node("policy", policy_node)
    graph.add_node("auth", lambda state: auth_node(state, middleware))
    graph.add_node("tool_execution", tool_execution)
    graph.add_node("reject", reject)

    graph.set_entry_point("policy")
    graph.add_conditional_edges(
        "policy",
        route_after_policy,
        {"auth": "auth", "tool_execution": "tool_execution"},
    )
    graph.add_conditional_edges(
        "auth",
        route_after_auth,
        {"tool_execution": "tool_execution", "reject": "reject"},
    )
    graph.add_edge("tool_execution", END)
    graph.add_edge("reject", END)
    return graph.compile()


def tool_execution(state: AgentState) -> AgentState:
    return {**state, "result": f"🚀 执行成功: 已完成对 [{state.get('command', '')}] 的操作"}


def reject(state: AgentState) -> AgentState:
    return {**state, "result": "⛔ 权限拒绝: 缺少硬件安全模块授权，已拦截该高危操作"}
