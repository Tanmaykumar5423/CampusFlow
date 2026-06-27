# 🎓 CampusFlow: Intelligent Student Information & Event Agent

CampusFlow is an agentic AI assistant designed to streamline campus life for students. Built on **LangGraph**, it enables students to query official email digests, search semantic noticeboards, find events, check schedule conflicts, and register for events using natural language.

CampusFlow supports local execution using **Ollama** as well as high-performance cloud processing through the **Groq API**.

---

## 🏗️ System Architecture

CampusFlow uses a cyclic agent loop implemented via a [LangGraph](https://github.com/langchain-ai/langgraph) state machine.

```mermaid
graph TD
    Start([Start]) --> Input[input_node]
    Input --> Reason[reason_node]
    Reason --> Router{router_node}
    
    Router -- "next_action = tool_call" --> Tools[tools_node]
    Tools --> Reason
    
    Router -- "next_action = respond" --> Respond[respond_node]
    Respond --> End([END])
    
    subgraph Tools Executor
        Tools --> EventTool[query_events]
        Tools --> NoticeTool[search_noticeboard]
        Tools --> EmailTool[search_emails]
        Tools --> ConflictTool[check_conflicts]
        Tools --> RegisterTool[register_event]
    end
```

### Flow Lifecycle
1. **[input_node](file:///C:/Users/dell/geminicli/campusflow/agent/nodes/input_node.py)**: Formats incoming messages and sets up initial student context.
2. **[reason_node](file:///C:/Users/dell/geminicli/campusflow/agent/nodes/reason_node.py)**: Prompts the LLM to decide if it needs to query tools or reply directly.
3. **[router_node](file:///C:/Users/dell/geminicli/campusflow/agent/nodes/router_node.py)**: Validates state and routes execution to either `tools_node` or `respond_node`.
4. **[tools_node](file:///C:/Users/dell/geminicli/campusflow/agent/nodes/tools_node.py)**: Dynamically runs selected python tools, feeding observations back into the agent loop.
5. **[respond_node](file:///C:/Users/dell/geminicli/campusflow/agent/nodes/respond_node.py)**: Synthesizes final results into a user-friendly answer.

---

## 🛠️ Features & Integrated Tools

CampusFlow integrates several agentic tools that query SQL databases and vector stores:

| Tool Name | Class / Function Name | Data Store | Purpose |
| :--- | :--- | :--- | :--- |
| **Noticeboard Search** | `search_noticeboard` | ChromaDB Vector Store | Performs semantic vector searches over campus notices using `all-MiniLM-L6-v2`. |
| **Event Querier** | `query_events` | SQLite | Searches upcoming campus events with filters (keyword, date, category). |
| **Schedule Conflict Checker** | `check_conflicts` | SQLite | Cross-checks event start/end times against the student's personal calendar. |
| **Event Registrar** | `register_event` | SQLite | Registers students for events (requires explicit confirmation). |
| **Official Email Searcher** | `search_emails` | SQLite | Searches through archived campus administrative emails. |

---

## 📁 Repository Structure

```
campusflow/
├── agent/                         # Core LangGraph Agent
│   ├── nodes/                     # Stategraph Nodes
│   │   ├── input_node.py          # Input parser
│   │   ├── reason_node.py         # LLM prompt and parsing logic
│   │   ├── respond_node.py        # Response compiler
│   │   ├── router_node.py         # Loop router
│   │   └── tools_node.py          # Agent tools execution mapper
│   ├── tools/                     # Python Tools available to the Agent
│   │   ├── conflict_tool.py       # Calendar conflict detection
│   │   ├── email_tool.py          # Email archives searcher
│   │   ├── event_tool.py          # Campus event query engine
│   │   ├── noticeboard_tool.py    # Semantic noticeboard searches
│   │   └── register_tool.py       # Event registration engine
│   ├── graph.py                   # Graph compilation logic
│   └── state.py                   # TypedDict state specification
├── api/                           # Flask HTTP Server Routes
│   ├── routes.py                  # API endpoints definition
│   └── schemas.py                 # Request validation schemas
├── data/                          # Seed & Sample Datasets
│   ├── sample_emails.json         # Administrative emails seed data
│   ├── sample_events.json         # Campus events seed data
│   └── sample_notices.json        # Noticeboard seed data
├── db/                            # SQLAlchemy ORM Database Setup
│   ├── database.py                # Session initialization and seeding hook
│   └── models.py                  # Declarative SQL models
├── ingest/                        # Seeding & Ingestion Pipeline
│   ├── email_ingestor.py          # Populates emails database
│   └── noticeboard_ingestor.py    # Populates noticeboard posts & ChromaDB
├── templates/                     # Frontend templates
│   └── index.html                 # Chat GUI client
├── tests/                         # Test Suite
│   ├── test_agent.py              # Test suite for agent Graph execution
│   ├── test_api.py                # Test suite for Flask API endpoints
│   └── test_tools.py              # Test suite for Python tools
├── app.py                         # Application Entry Point
├── config.py                      # Global Environment Settings
├── requirements.txt               # Dependencies list
└── .env                           # Environment configurations
```

---

## 🚀 Getting Started

### 1. Prerequisites
- **Python 3.11+**
- **Ollama** (for local LLM execution, optional if using Groq)

### 2. Setup Virtual Environment
```bash
# Clone the repository (or go to project folder)
cd campusflow

# Create and activate virtual environment
python -m venv venv
venv\Scripts\activate      # Windows
source venv/bin/activate    # macOS/Linux
```

### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables
Create a `.env` file in the root directory (based on the sample `.env` configuration):

```ini
# Application configuration
FLASK_ENV=development
FLASK_PORT=5050
SECRET_KEY=your-secret-key-here

# LLM Selection ("groq" or "ollama")
LLM_PROVIDER=groq
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=openai/gpt-oss-20b

# Local Ollama Configuration (Fallback)
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3
OLLAMA_TEMPERATURE=0.2

# Database & Storage
DATABASE_URL=sqlite:///campusflow.db
CHROMA_PERSIST_DIR=./chroma_store
CHROMA_COLLECTION_NAME=campus_notices

# Agent Settings
MAX_ITERATIONS=10
```

### 5. Ingest Sample Data
Initialize SQLite database and seed the noticeboard (ChromaDB + SQLite) and events:
```bash
python -m ingest.noticeboard_ingestor
python -m ingest.email_ingestor
```

### 6. Run the Application
Start the Flask web server:
```bash
python app.py
```
Visit **`http://localhost:5050`** in your browser to interact with the CampusFlow assistant dashboard.

---

## 🧪 Running Tests
CampusFlow uses `pytest` for unit testing. To run tests, execute:
```bash
pytest
```

---

## 📡 API Endpoints

### `POST /api/chat`
Submit a user message to the agent loop.
- **Request Body:**
```json
{
  "student_id": "STU001",
  "student_name": "Arjun Mehta",
  "message": "Are there any events on Friday that clash with my lab?",
  "session_id": "optional-uuid",
  "history": []
}
```
- **Response:**
```json
{
  "response": "The 'IoT & Embedded Systems Workshop' on Friday, Nov 8th starts at 10:00. This is right after your Chemistry Lab ends at 09:50, so there is no clash!",
  "session_id": "uuid-here",
  "metadata": {}
}
```

### `GET /api/registrations/<student_id>`
Get all event registrations confirmed for a student.

### `GET /api/health`
Check service health and currently configured active LLM provider details.

### `POST /api/admin/ingest`
Manually trigger ingestion of events, noticeboard postings, and emails.
