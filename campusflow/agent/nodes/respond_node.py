from agent.state import AgentState
from langchain_core.messages import AIMessage


def respond_node(state: AgentState) -> AgentState:
    """
    Terminal node. Packages the final_response for Flask to return.
    Annotates with metadata about which tools were used and how many
    reasoning cycles occurred.
    """
    response = state.get("final_response", "I'm not sure how to help with that.")

    metadata = {
        "tools_used":       state.get("tool_calls_made", []),
        "iterations":       state.get("iteration_count", 0),
        "session_id":       state.get("session_id"),
        "student_id":       state.get("student_id"),
    }

    return {
        **state,
        "final_response":   response,
        "response_metadata": metadata,
        "messages": state.get("messages", []) + [AIMessage(content=response)],
    }
