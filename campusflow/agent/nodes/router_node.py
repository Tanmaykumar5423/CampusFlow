from agent.state import AgentState

VALID_TOOLS = {
    "search_noticeboard",
    "query_events",
    "search_emails",
    "check_conflicts",
    "register_event",
}


def router_node(state: AgentState) -> AgentState:
    """
    Pure routing logic. Reads the next_action signal from the
    reason node and validates the tool selection.
    """
    if state.get("next_action") == "respond":
        return state

    selected = state.get("selected_tool", "")

    if selected not in VALID_TOOLS:
        # Unknown tool - force a respond with graceful error
        return {
            **state,
            "next_action":    "respond",
            "final_response": f"I tried to use an unknown tool '{selected}'. Please rephrase your question.",
        }

    # Track which tools have been used
    calls_made = state.get("tool_calls_made", [])
    calls_made.append(selected)

    return {
        **state,
        "next_action":      "tool_call",
        "tool_calls_made":  calls_made,
    }
