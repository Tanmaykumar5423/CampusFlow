from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, description="The user message to send to the agent")
    session_id: Optional[str] = Field(default=None, description="Optional UUID session identifier")
    history: List[Dict[str, str]] = Field(default_factory=list, description="Prior conversation messages; excludes the current message")


class ChatResponse(BaseModel):
    response: str = Field(..., description="The final response text from the agent")
    session_id: str = Field(..., description="The session ID used for this chat")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Execution metadata (tools used, iterations)")


class RegistrationResponse(BaseModel):
    event_id: str
    registered_at: str
    status: str
