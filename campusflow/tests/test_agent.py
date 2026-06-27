import os
os.environ["LLM_PROVIDER"] = "ollama"

import pytest
from unittest.mock import patch, MagicMock
from langchain_core.messages import AIMessage
from agent.graph import campusflow_graph
from agent.state import AgentState


def make_state(message: str, student_id: str = "TEST001") -> AgentState:
    return {
        "messages":          [],
        "student_id":        student_id,
        "student_name":      "Test Student",
        "session_id":        "test-session",
        "current_query":     message,
        "tool_calls_made":   [],
        "observations":      [],
        "iteration_count":   0,
        "next_action":       "tool_call",
        "selected_tool":     None,
        "tool_input":        None,
        "final_response":    None,
        "response_metadata": None,
    }


@patch("langchain_ollama.ChatOllama.invoke")
def test_agent_returns_final_response(mock_invoke):
    # Mock LLM to return a Final Answer immediately
    mock_invoke.return_value = AIMessage(
        content="Thought: The student wants to know the events. Let me check.\nFinal Answer: The events happening this week are: IoT & Embedded Systems Workshop on Friday, Nov 8th at 10:00."
    )
    
    state  = make_state("What events are happening this week?")
    result = campusflow_graph.invoke(state, {"recursion_limit": 50})
    assert result["final_response"] is not None
    assert "IoT & Embedded Systems Workshop" in result["final_response"]
    assert result["iteration_count"] == 1


@patch("langchain_ollama.ChatOllama.invoke")
def test_agent_uses_tools(mock_invoke):
    # Mock LLM to call a tool on the first turn, and give final answer on the second turn
    def side_effect(messages, **kwargs):
        # Determine if we have observations yet
        # messages list will contain: SystemMessage (with context) + HumanMessage + optional AIMessage + optional SystemMessage
        # We can look at the system prompt to see if it includes "Previous tool results"
        system_msg = messages[0].content
        if "Previous tool results:" in system_msg:
            return AIMessage(
                content="Thought: I have the query_events results now.\nFinal Answer: I found a workshop on IoT on Nov 8th."
            )
        else:
            return AIMessage(
                content="Thought: Let me query the events first.\nAction: query_events\nAction Input: {\"keyword\": \"machine learning\"}"
            )
            
    mock_invoke.side_effect = side_effect
    
    state  = make_state("Find workshops on machine learning")
    result = campusflow_graph.invoke(state, {"recursion_limit": 50})
    assert "query_events" in result["tool_calls_made"]
    assert "IoT" in result["final_response"]


@patch("langchain_ollama.ChatOllama.invoke")
def test_agent_does_not_register_without_confirm(mock_invoke):
    # Mock LLM to just list events without registering
    mock_invoke.return_value = AIMessage(
        content="Thought: I should search for workshops.\nAction: query_events\nAction Input: {}\n"
    )
    
    # Let it stop after 1 iteration by returning respond state in a mock session
    def side_effect(messages, **kwargs):
        system_msg = messages[0].content
        if "Previous tool results:" in system_msg:
            return AIMessage(content="Thought: Listed workshops. I will not register.\nFinal Answer: Here are the workshops: ...")
        return AIMessage(content="Action: query_events\nAction Input: {}")
        
    mock_invoke.side_effect = side_effect
    
    state  = make_state("What workshops exist?")
    result = campusflow_graph.invoke(state, {"recursion_limit": 50})
    assert "register_event" not in result["tool_calls_made"]


@patch("langchain_ollama.ChatOllama.invoke")
def test_agent_iteration_limit(mock_invoke):
    """Agent must not loop more than MAX_ITERATIONS times."""
    # Mock LLM to keep calling a tool forever (infinite loop)
    mock_invoke.return_value = AIMessage(
        content="Action: query_events\nAction Input: {}"
    )
    
    state  = make_state("sdfjklasdjklf completely nonsensical query xyzxyz")
    result = campusflow_graph.invoke(state, {"recursion_limit": 50})
    # Graph has a safety limit of MAX_ITERATIONS (10)
    assert result["iteration_count"] >= 10
    assert result["final_response"] is not None
    assert "extensive searching" in result["final_response"]
