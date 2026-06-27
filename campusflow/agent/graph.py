from langgraph.graph import StateGraph, END
from agent.state import AgentState
from agent.nodes.input_node import input_node
from agent.nodes.reason_node import reason_node
from agent.nodes.router_node import router_node
from agent.nodes.tools_node import tools_node
from agent.nodes.respond_node import respond_node


def build_graph() -> StateGraph:
    """
    Constructs the CampusFlow cyclic agent graph.

    Graph topology:
        input_node
             reason_node
                     router_node
                               tools_node -> reason_node (loop)
                               respond_node -> END
    """
    graph = StateGraph(AgentState)

    # --- Register Nodes ---
    graph.add_node("input",   input_node)
    graph.add_node("reason",  reason_node)
    graph.add_node("router",  router_node)
    graph.add_node("tools",   tools_node)
    graph.add_node("respond", respond_node)

    # --- Fixed Edges ---
    graph.set_entry_point("input")
    graph.add_edge("input",   "reason")
    graph.add_edge("reason",  "router")
    graph.add_edge("tools",   "reason")   # <- THE CYCLIC LOOP
    graph.add_edge("respond", END)

    # --- Conditional Edge: Router decides tool vs respond ---
    graph.add_conditional_edges(
        "router",
        lambda state: state["next_action"],
        {
            "tool_call": "tools",
            "respond":   "respond",
        }
    )

    return graph.compile()


# Singleton graph instance
campusflow_graph = build_graph()
