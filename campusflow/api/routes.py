from flask import Blueprint, request, jsonify
from agent.graph import campusflow_graph
from agent.state import AgentState
from db.models import Registration
from db.database import get_db_session
import uuid

api_bp = Blueprint("api", __name__)


@api_bp.route("/chat", methods=["POST"])
def chat():
    """
    Main chat endpoint. Accepts a student query and returns
    the agent's full response with metadata.

    Body: {
        "student_id":   "STU001",
        "student_name": "Priya Sharma",
        "message":      "What events are happening this week?",
        "session_id":   "optional-uuid",
        "history":      [{"role": "user", "content": "..."}, {"role": "assistant", "content": "..."}]
    }
    """
    if not request.is_json:
        return jsonify({"error": "Content-Type must be application/json"}), 400

    data = request.get_json() or {}
    student_id = data.get("student_id", "anonymous")
    message = data.get("message", "").strip()
    session_id = data.get("session_id") or str(uuid.uuid4())

    if not message:
        return jsonify({"error": "message is required"}), 400

    # Parse and rebuild conversation history
    from langchain_core.messages import HumanMessage, AIMessage
    history_data = data.get("history", [])
    langchain_messages = []
    
    for msg in history_data:
        role = msg.get("role")
        content = msg.get("content")
        if role == "user" and content:
            langchain_messages.append(HumanMessage(content=content))
        elif role == "assistant" and content:
            langchain_messages.append(AIMessage(content=content))
            
    # Add current user message
    langchain_messages.append(HumanMessage(content=message))

    initial_state: AgentState = {
        "messages":         langchain_messages,
        "student_id":       student_id,
        "student_name":     data.get("student_name", "Student"),
        "session_id":       session_id,
        "current_query":    message,
        "tool_calls_made":  [],
        "observations":     [],
        "iteration_count":  0,
        "next_action":      "tool_call",
        "selected_tool":    None,
        "tool_input":       None,
        "final_response":   None,
        "response_metadata": None,
    }

    try:
        final_state = campusflow_graph.invoke(initial_state, {"recursion_limit": 50})
    except Exception as e:
        return jsonify({"error": f"Agent graph execution failed: {str(e)}"}), 500

    return jsonify({
        "response":   final_state.get("final_response"),
        "session_id": session_id,
        "metadata":   final_state.get("response_metadata", {}),
    })


@api_bp.route("/registrations/<student_id>", methods=["GET"])
def get_registrations(student_id: str):
    """Returns all event registrations for a student."""
    session = get_db_session()
    try:
        regs = session.query(Registration).filter(
            Registration.student_id == student_id
        ).all()
        result = [{
            "event_id":      r.event_id,
            "registered_at": r.registered_at.isoformat(),
            "status":        r.status,
        } for r in regs]
    except Exception as e:
        session.close()
        return jsonify({"error": f"Failed to retrieve registrations: {str(e)}"}), 500
    
    session.close()
    return jsonify(result)


@api_bp.route("/health", methods=["GET"])
def health():
    from config import LLM_PROVIDER, OLLAMA_MODEL, GROQ_MODEL
    # Format model name depending on active provider
    model_name = GROQ_MODEL if LLM_PROVIDER.lower() == "groq" else OLLAMA_MODEL
    provider_formatted = "Groq Cloud" if LLM_PROVIDER.lower() == "groq" else "Ollama Local"
    return jsonify({
        "status": "ok", 
        "service": "CampusFlow",
        "llm_provider": provider_formatted,
        "model_name": model_name
    })


@api_bp.route("/admin/ingest", methods=["POST"])
def admin_ingest():
    """Trigger data ingestion. Admin-only in production."""
    try:
        from ingest.noticeboard_ingestor import ingest_notices
        from ingest.email_ingestor import ingest_emails
        count_n = ingest_notices()
        count_e = ingest_emails()
        return jsonify({
            "status": "success",
            "notices_ingested": count_n, 
            "emails_ingested": count_e
        })
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500
