from typing import TypedDict, Annotated, List, Optional
from langgraph.graph.message import add_messages
from langchain_core.messages import BaseMessage


class AgentState(TypedDict):
    """
    The shared state object that flows through every node
    in the LangGraph cyclic loop.
    """
    # Core conversation
    messages: Annotated[List[BaseMessage], add_messages]

    # Student context
    student_id: str
    student_name: str
    session_id: str

    # Agent working memory
    current_query: str
    tool_calls_made: List[str]       # tracks which tools were used
    observations: List[str]          # tool results accumulated
    iteration_count: int             # prevents infinite loops

    # Routing signals
    next_action: str                 # "tool_call" | "respond" | "end"
    selected_tool: Optional[str]     # name of tool to call next
    tool_input: Optional[dict]       # parsed input for the selected tool

    # Output
    final_response: Optional[str]
    response_metadata: Optional[dict]  # sources, events found, etc.
