from langchain_core.messages import HumanMessage
from agent.state import AgentState


def input_node(state: AgentState) -> AgentState:
    """
    Entry point. Validates and normalises the incoming student query.
    Initialises all working-memory fields to clean defaults.
    """
    query = state["current_query"].strip()

    return {
        **state,
        "current_query":    query,
        "tool_calls_made":  [],
        "observations":     [],
        "iteration_count":  0,
        "next_action":      "tool_call",
        "selected_tool":    None,
        "tool_input":       None,
        "final_response":   None,
        "messages": state.get("messages", []) + [
            HumanMessage(content=query)
        ],
    }
