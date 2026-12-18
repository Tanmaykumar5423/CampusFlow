from agent.state import AgentState
from agent.tools.noticeboard_tool import search_noticeboard
from agent.tools.event_tool import query_events
from agent.tools.email_tool import search_emails
from agent.tools.register_tool import register_event
from agent.tools.conflict_tool import check_conflicts
import inspect

TOOL_REGISTRY = {
    "search_noticeboard": search_noticeboard,
    "query_events":       query_events,
    "search_emails":      search_emails,
    "register_event":     register_event,
    "check_conflicts":    check_conflicts,
}


def tools_node(state: AgentState) -> AgentState:
    """
    Executes the tool selected by the reason node.
    Appends the raw observation to state so the reason node
    can see it on the next cycle.
    """
    tool_name  = state.get("selected_tool")
    tool_input = state.get("tool_input", {}) or {}

    if not tool_name or tool_name not in TOOL_REGISTRY:
        observation = f"[ERROR] Tool '{tool_name}' not found in registry."
    else:
        try:
            # The authenticated API session is authoritative. Never let model-
            # generated tool arguments select a different student's records.
            sig = inspect.signature(TOOL_REGISTRY[tool_name])
            if "student_id" in sig.parameters:
                tool_input["student_id"] = state.get("student_id")

            # Filter tool_input to only include parameters expected by the function signature
            # to prevent unexpected argument errors
            filtered_input = {}
            for name, param in sig.parameters.items():
                if name in tool_input:
                    filtered_input[name] = tool_input[name]
                elif param.default == inspect.Parameter.empty:
                    # Parameter is required, try to get from state or leave empty
                    if name == "student_id":
                        filtered_input[name] = state.get("student_id")
            
            # Add any other parameters that match
            for k, v in tool_input.items():
                if k in sig.parameters and k not in filtered_input:
                    filtered_input[k] = v

            result     = TOOL_REGISTRY[tool_name](**filtered_input)
            observation = str(result)
        except Exception as e:
            observation = f"[ERROR] Tool '{tool_name}' raised: {str(e)}"

    observations = state.get("observations", [])
    observations.append(f"[{tool_name}] {observation}")

    return {
        **state,
        "observations":  observations,
        "next_action":   "tool_call",   # router will re-evaluate after reason
        "selected_tool": None,
        "tool_input":    None,
    }
