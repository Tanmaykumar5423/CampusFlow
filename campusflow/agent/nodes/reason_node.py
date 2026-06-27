from langchain_core.messages import SystemMessage, AIMessage
from agent.state import AgentState
from config import (
    OLLAMA_MODEL, 
    OLLAMA_BASE_URL, 
    MAX_ITERATIONS,
    LLM_PROVIDER,
    GROQ_API_KEY,
    GROQ_MODEL
)

SYSTEM_PROMPT = """You are CampusFlow, an autonomous AI assistant for university student bodies.

You help students by:
- Searching campus noticeboards and announcements
- Querying event schedules, deadlines, and club activities
- Checking their personal schedule for conflicts
- Registering them for events upon explicit request
- Summarizing official email digests

To gather facts or perform actions, you must output a tool command. Available tools:
- search_noticeboard: searches the bulletin board for notices. Params: "query" (search string).
- query_events: queries the events database. Params: "keyword" (optional keyword), "date_from" (optional start date), "date_to" (optional end date), "category" (optional category).
- search_emails: searches email digests. Params: "query" (optional keyword), "sender" (optional sender name), "date_from" (optional date).
- check_conflicts: checks for schedule overlaps. Params: "student_id" (string), "event_id" (string).
- register_event: registers student for an event. Params: "student_id" (string), "event_id" (string), "confirm" (boolean).

REASONING FORMAT - You must format your output EXACTLY as text lines:

Thought: <your step-by-step reasoning about what to do next>
Action: <tool_name>
Action Input: <JSON object with tool parameters>

OR, if you have enough information to answer:

Thought: <reasoning why you can answer now>
Final Answer: <complete, friendly response for the student>

Rules:
- Always check noticeboard or query events before answering factual campus questions.
- Never register a student for an event without their explicit confirmation (e.g. "register me", "yes", "go ahead").
- Always call check_conflicts before registering or recommending an event.
- Keep answers friendly, helpful, concise, and appropriate.
- CRITICAL: Output ONLY standard text lines. Do NOT write native code block function calls or use provider-level tool-call schemas. Follow the exact text template above.
"""

# Dynamically set up LLM provider (Groq Cloud API vs Local Ollama)
if LLM_PROVIDER.lower() == "groq" and GROQ_API_KEY and "your-groq-api-key" not in GROQ_API_KEY:
    from langchain_groq import ChatGroq
    llm = ChatGroq(
        model=GROQ_MODEL,
        groq_api_key=GROQ_API_KEY,
        temperature=0.2,
    )
else:
    from langchain_ollama import ChatOllama
    llm = ChatOllama(
        base_url=OLLAMA_BASE_URL,
        model=OLLAMA_MODEL,
        temperature=0.2,
    )


TOOL_ALIASES = {
    "tool_query_events": "query_events",
    "search_events": "query_events",
    "find_events": "query_events",
    "tool_search_noticeboard": "search_noticeboard",
    "search_notice": "search_noticeboard",
    "tool_search_emails": "search_emails",
    "search_email": "search_emails",
    "tool_register_event": "register_event",
    "register_for_event": "register_event",
    "tool_check_conflicts": "check_conflicts",
    "check_schedule": "check_conflicts",
    "query_calendar": "check_conflicts"
}


def resolve_tool_name(name: str) -> str:
    """Map similar LLM tool call aliases to the registered backend tools."""
    if not name:
        return ""
    cleaned = name.lower().strip()
    if cleaned in TOOL_ALIASES:
        return TOOL_ALIASES[cleaned]
    return name


def _extract_failed_generation(error_str: str) -> str:
    """Extract model generated output from Groq API bad request exception with balanced bracket parsing."""
    import re
    if "failed_generation" not in error_str:
        return ""
    
    parts = error_str.split("failed_generation")
    if len(parts) < 2:
        return ""
        
    after_failed = parts[1]
    match_json = re.search(r"(\{.*\})", after_failed, re.DOTALL)
    if match_json:
        raw_json = match_json.group(1)
        # Clean escaped quotes and backslashes
        cleaned = raw_json.replace('\\"', '"').replace("\\'", "'").replace('\\\\', '\\').replace('\\n', '\n')
        
        # Balance brackets to extract the exact JSON object
        brackets = 0
        end_idx = 0
        for i, char in enumerate(cleaned):
            if char == '{':
                brackets += 1
            elif char == '}':
                brackets -= 1
                if brackets == 0:
                    end_idx = i + 1
                    break
        if end_idx > 0:
            return cleaned[:end_idx]
        return cleaned
        
    return ""


def reason_node(state: AgentState) -> AgentState:
    """
    Core reasoning node. Calls LLM with the full conversation history.
    Catches gateway errors and resolves tool aliases to ensure robustness.
    """
    iteration = state.get("iteration_count", 0)

    # Safety: prevent runaway loops
    if iteration >= MAX_ITERATIONS:
        return {
            **state,
            "next_action":    "respond",
            "final_response": "I've done extensive searching but couldn't find a definitive answer. Please contact the student office directly.",
        }

    # Build the prompt context
    observations_text = ""
    for i, obs in enumerate(state.get("observations", [])):
        observations_text += f"\nObservation {i+1}: {obs}"

    context_message = SystemMessage(content=SYSTEM_PROMPT)

    if observations_text:
        context_message = SystemMessage(
            content=SYSTEM_PROMPT + f"\n\nPrevious tool results:{observations_text}"
        )

    # Call the LLM with gateway error recovery
    try:
        response = llm.invoke([context_message] + state["messages"])
        raw_output = response.content
    except Exception as e:
        extracted = _extract_failed_generation(str(e))
        if extracted:
            raw_output = extracted
        else:
            raise e

    # Parse the LLM output
    if "Final Answer:" in raw_output:
        final = raw_output.split("Final Answer:")[-1].strip()
        return {
            **state,
            "next_action":      "respond",
            "final_response":   final,
            "iteration_count":  iteration + 1,
            "messages": state["messages"] + [AIMessage(content=raw_output)],
        }

    # Extract Action + Action Input
    tool_name, tool_input = _parse_action(raw_output)
    
    # Resolve any tool aliases the model outputted
    tool_name = resolve_tool_name(tool_name)

    if not tool_name:
        # Fallback: treat the entire raw output as a conversational final answer
        # Clean thought statements from output if present
        clean_response = raw_output
        if "Final Answer:" in clean_response:
            clean_response = clean_response.split("Final Answer:")[-1].strip()
        elif "Thought:" in clean_response:
            # If it has a Thought but no Action/Final Answer, extract the text after Thought
            parts = clean_response.split("Thought:")
            if len(parts) > 1 and parts[1].strip():
                clean_response = parts[1].strip()
        
        return {
            **state,
            "next_action":      "respond",
            "final_response":   clean_response,
            "iteration_count":  iteration + 1,
            "messages": state["messages"] + [AIMessage(content=raw_output)],
        }

    return {
        **state,
        "next_action":      "tool_call",
        "selected_tool":    tool_name,
        "tool_input":       tool_input,
        "iteration_count":  iteration + 1,
        "messages": state["messages"] + [AIMessage(content=raw_output)],
    }


def _parse_action(text: str) -> tuple[str, dict]:
    """Parse Action and Action Input from LLM output with extreme robustness."""
    import json, re

    tool_name = ""
    tool_input = {}

    # 1. Try to find a JSON block in the text
    json_match = re.search(r"(\{.*\})", text, re.DOTALL)
    if json_match:
        try:
            parsed_json = json.loads(json_match.group(1))
            
            # Check if this JSON represents a tool call structure
            # Case A: {"name": "tool_name", "arguments": {...}}
            if "name" in parsed_json and "arguments" in parsed_json:
                tool_name = parsed_json["name"]
                args = parsed_json["arguments"]
                if isinstance(args, dict):
                    tool_input = args
                elif isinstance(args, str):
                    try:
                        tool_input = json.loads(args)
                    except:
                        tool_input = {"raw": args}
                return tool_name, tool_input
                
            # Case B: {"action": "tool_name", "input": {...}} or similar keys
            for action_key in ["action", "tool", "tool_name"]:
                if action_key in parsed_json:
                    tool_name = parsed_json[action_key]
                    break
            
            if tool_name:
                for input_key in ["input", "arguments", "params", "tool_input"]:
                    if input_key in parsed_json and isinstance(parsed_json[input_key], dict):
                        tool_input = parsed_json[input_key]
                        break
                if not tool_input:
                    # Treat remaining keys as arguments
                    tool_input = {k: v for k, v in parsed_json.items() if k not in ["action", "tool", "tool_name"]}
                return tool_name, tool_input
                
        except json.JSONDecodeError:
            pass

    # 2. Fall back to standard ReAct regex parsing
    action_match = re.search(r"Action:\s*(\w+)", text)
    if action_match:
        tool_name = action_match.group(1).strip()

    input_match = re.search(r"Action Input:\s*(\{.*?\})", text, re.DOTALL)
    if input_match:
        try:
            tool_input = json.loads(input_match.group(1))
        except json.JSONDecodeError:
            tool_input = {"raw": input_match.group(1)}
    else:
        # Check if there is a JSON block following Action
        if tool_name and json_match:
            try:
                tool_input = json.loads(json_match.group(1))
            except json.JSONDecodeError:
                pass

    return tool_name, tool_input
