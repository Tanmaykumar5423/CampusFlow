from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any


class ChatRequest(BaseModel):
    student_id: str = Field(default="anonymous", description="Unique identifier for the student")
    student_name: str = Field(default="Student", description="Name of the student")
    message: str = Field(..., min_length=1, description="The user message to send to the agent")
    session_id: Optional[str] = Field(default=None, description="Optional UUID session identifier")


class ChatResponse(BaseModel):
    response: str = Field(..., description="The final response text from the agent")
    session_id: str = Field(..., description="The session ID used for this chat")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Execution metadata (tools used, iterations)")


class RegistrationResponse(BaseModel):
    event_id: str
    registered_at: str
    status: str
