# Deep Agent with Automatic Context Management

## How to Run the Project

### 1. Install Dependencies

- **Python dependencies:**
  ```bash
  pip install -r requirements.txt
  ```
- **Frontend dependencies:**
  ```bash
  cd ui
  npm install
  cd ..
  ```

### 2. Configure Environment Variables

- Set api keys of `.env` file in the root directory:
  ```
  OLLAMA_API_KEY=your_api_key_here
  ```

### 3. Start the Application

- **Run the project using the batch file:**
  ```bat
  run.bat
  ```
  This will automatically start both the backend (FastAPI) and frontend (Vite) servers in separate windows.
  - Backend: http://localhost:8000
  - Frontend: http://localhost:3000

### 4. Usage

1. Open your browser to `http://localhost:3000`.
2. Enter a task in the text area (e.g., "What is the future of quantum computing?").
3. Submit the task and watch the execution timeline stream in real time.

---

## Project Details

### Introduction

**Deep Agent with Automatic Context Management** is a full-stack, long-horizon AI agent application that can plan, use tools, manage its working context, and show its step-by-step execution in real time.

It pairs a **FastAPI + LangChain + LangGraph** backend (tool-using agent runtime) with a **React/TypeScript** dashboard (live execution timeline).

### Capabilities

- **Long-horizon task execution:** breaks down complex tasks (planning + step tracking) and iterates until completion.
- **Automatic context management:** prevents “context rot” using context offloading (store large results in files and keep the active context small).
- **Persistent memory:** stores durable facts, constraints, and decisions and can recall them later to maintain continuity.
- **Virtual filesystem workspace:** creates and manages artifacts (notes, drafts, code, summaries) inside an agent-accessible filesystem that persists per conversation.
- **Multi-threaded conversations:** supports multiple independent threads with their own message history + filesystem, enabling save/switch/resume workflows.
- **Sub-agent task delegation:** delegates complex subtasks to sub-agents to isolate context and reduce reasoning interference.
- **Tool-augmented autonomy:** integrates todo management, filesystem ops, memory, web search, and sandboxed code execution into a single agent loop.
- **Real-time observability:** streams model tokens, reasoning blocks, tool calls, and tool results via **Server-Sent Events (SSE)** into an interactive timeline UI.

### Tools (by Category)

The agent is “grounded” by tools defined in `tools.py`. Below is what each tool category does and why it matters for long-horizon reliability.

#### 1) Planning & Progress Tracking (Todo Tools)

- `todo_write(todos)`
  - Purpose: initialize the full todo list for a complex task.
  - Why it helps: forces decomposition into verifiable steps.
- `todo_next(completed_subtask, intial_todo=False)`
  - Purpose: mark progress and return the next todo item.
  - Why it helps: keeps execution focused and prevents drifting.

#### 2) Virtual Filesystem (Agent Workspace)

These tools operate on an in-memory dictionary that behaves like a filesystem; its contents are persisted per-thread into `data/conversations.json`.

- `file_write(path, content)`
  - Purpose: write artifacts (notes, drafts, summaries, code) into the agent workspace.
- `file_read(path)`
  - Purpose: retrieve previously written artifacts.
- `list_files(directory_path)`
  - Purpose: enumerate files/directories in the virtual filesystem.
- `glob_info(pattern, path)`
  - Purpose: find files matching a pattern.
- `grep(pattern, path="/", glob=None)`
  - Purpose: search file contents to locate specific information.

#### 3) Persistent Memory (Cross-step / Cross-turn Recall)

Memory is stored inside the virtual filesystem at `/memory/memory.txt`.

- `memorization(incident, details)`
  - Purpose: store durable facts like preferences, decisions, constraints, and references.
- `memory_recollection()`
  - Purpose: retrieve stored memory to re-align the agent before continuing.

#### 4) Automatic Context Management (Offloading)

- `context_offload(path, name, runtime, summary)`
  - Purpose: store large tool results into a file and return a small pointer/summary.
  - Why it helps: reduces active context size by trimming recent tool-result messages, preventing context rot while keeping information retrievable.

#### 5) Web Research

- `web_search(query)`
  - Purpose: perform DuckDuckGo search, extract readable text, and return results.
  - Note: if results are large, the tool includes instructions recommending offloading.

#### 6) Safe Code Execution

- `code_execution(path_to_module)`
  - Purpose: execute Python code from the virtual filesystem inside a Pyodide sandbox.
  - Why it helps: lets the agent test small scripts and validate logic without modifying the host environment.

#### 7) Sub-Agent Delegation (Context Isolation)

- `task(description)`
  - Purpose: spawn a sub-agent to solve a complex subtask with its own tool-enabled reasoning.
  - Why it helps: isolates subtask context so the main agent stays focused and avoids reasoning interference.

### Why “Automatic Context Management”?

Long-horizon work tends to degrade when the agent’s working context fills up with stale or irrelevant details (“context rot”). This project is grounded in practical countermeasures:

- **Offload large tool outputs** into files (keeps active context small).
- **Store durable decisions/preferences** in a memory file.
- **Keep per-thread state isolated** so different tasks don’t contaminate each other.
- **Delegate subtasks to sub-agents** to prevent reasoning interference.

---

## Architecture

### Backend (FastAPI + LangChain + LangGraph)

The backend is responsible for:

- Creating a LangChain agent via `create_agent(...)` with a tool suite.
- Maintaining per-thread agent state using `langgraph.checkpoint.memory.InMemorySaver`.
- Persisting threads (messages + virtual filesystem) to disk in `data/conversations.json`.
- Streaming agent execution to the UI as SSE chunks.
- Exposing REST endpoints for threads and model selection.

Key files:

- `server.py` — FastAPI app, streaming endpoint, threads + model APIs.
- `tools.py` — tool implementations (todo, filesystem, memory, web, context offload, code exec, sub-agent).
- `conversation_manager.py` — loads/saves threads to `data/conversations.json`.
- `prompts.py` — system prompt that enforces planning, tool use discipline, and context management.

### Frontend (React + TypeScript + Vite)

The frontend provides:

- A real-time timeline of steps (`user`, `model`, `tools`, `complete`, `error`).
- Thread creation/switching (loads historical steps from the backend).
- A virtual filesystem viewer with file preview.
- Tool-call observability (tool name + args) and tool results.
- Optional model + reasoning selection (via `/api/models` endpoints).

Key files:

- `ui/src/components/AgentDashboard.tsx` — main UI, thread management, streaming timeline.
- `ui/src/api.ts` — SSE client and thread/model APIs.
- `ui/src/components/FileSystemViewer.tsx` and `FilePreviewModal.tsx` — filesystem UI.

### Project Structure

```
.
├── server.py                 # FastAPI server and SSE streaming
├── tools.py                  # Agent tools (filesystem/memory/offload/sub-agent)
├── conversation_manager.py   # Thread persistence to data/conversations.json
├── prompts.py                # System prompt for agent behavior
├── naming.py                 # Generates thread titles from first user task
├── schemas.py                # Dataclasses for tool outputs and thread structure
├── data/
│   └── conversations.json    # Persisted threads (messages + virtual filesystem)
└── ui/
    ├── src/
    │   ├── api.ts            # SSE client + REST calls
    │   ├── components/       # Dashboard, step cards, filesystem viewer, preview modal
    │   └── types.ts          # UI types
    └── vite.config.ts        # Proxies /api -> backend:8000
```

---

## Working of the Project

This section describes the “real” execution path and where automatic context management happens.

### 1) Plan → Action → Gather → Think (PAGT Loop)

The agent executes every long-horizon task using a structured loop:

1. **Plan:** Before taking any action, the agent analyzes the user's request and recalls any stored memory (using `memory_recollection`) to ground decisions in past context. It then breaks down the task into subtasks using `todo_write`, creating a numbered list with specific completion criteria.

2. **Action:** The agent works through the todo list sequentially using `todo_next(initial_todo=True)` to start, then for each subtask:

   - Selects and executes the appropriate tool (filesystem operations, web search, code execution, sub-agent delegation).
   - For complex subtasks, delegates to a sub-agent using the `task` tool, which isolates reasoning and prevents interference with the main thread.
   - Reads and follows instructions embedded in tool results (e.g., context_offload recommendations for large content).

3. **Gather & Context Management:** After each tool completes:

   - The agent stores results in the virtual filesystem using `file_write`.
   - If tool output is large (>3000 tokens), it uses `context_offload` to write content to a file, trims the runtime message history (removes last 2 messages), and returns a summarized pointer—keeping active context lean.
   - The agent records critical facts (file paths of offloaded content, decisions, constraints) using `memorization` so they persist across subsequent iterations.

4. **Think:** After gathering results, the agent:
   - Reflects on what was completed.
   - Marks the current subtask as done using `todo_next(completed_subtask=...)` and retrieves the next pending todo.
   - If a decision or important information was discovered, stores it in memory for future recall.
   - Repeats from **Plan** with the next subtask.

This cycle continues until all todos are marked complete. The key insight is that **context management is baked in**: large results are offloaded, memory is explicitly used to bridge iterations, and each subtask execution is isolated. This prevents "context rot" where accumulated details derail reasoning in long-horizon work.

### 2) Thread lifecycle and persistence

- Threads are stored in `data/conversations.json`.
- Creating a new thread (`POST /api/threads/new`) will:
  - Save the previous active thread (messages + virtual filesystem)
  - Create a new `ConversationThread`
  - Reset the backend’s active virtual filesystem to the new thread’s filesystem

Switching threads (`POST /api/threads/change`) will:

- Save the current thread
- Load the new thread’s persisted state
- Mark it `inactive` so that on next execution the backend reloads its messages into the agent state

### 2) Streaming execution (SSE)

When you submit a task, the backend runs `agent.stream(...)` and sends incremental events to the UI.

The UI treats each incoming SSE event as a timeline step:

- `step: "model"` — model tokens, reasoning tokens, and tool-call metadata.
- `step: "tools"` — tool results.
- `step: "complete"` — end-of-stream sentinel.
- `step: "error"` — terminal error.

The frontend reads the raw `text/event-stream` response body and parses lines beginning with `data: `.

### 3) Virtual filesystem (agent “workspace”)

The agent does **not** operate directly on your OS filesystem by default; it uses an in-memory **virtual filesystem** (a dictionary) exposed through tools:

- `file_write(path, content)` writes a file to the virtual filesystem.
- `file_read(path)` reads it.
- `list_files(directory_path)` enumerates.
- `grep(pattern, path, glob)` searches file contents.
- `glob_info(pattern, path)` matches by filename patterns.

This virtual filesystem is persisted per-thread into `data/conversations.json`, so you can reload a thread and still see its files.

### 4) Memory (persistent facts and decisions)

The `memorization` and `memory_recollection` tools write/read a dedicated memory file in the virtual filesystem:

- Memory path: `/memory/memory.txt`

Use this to store stable preferences, constraints, decisions, and references to offloaded content.

### 5) Context offloading (preventing “context rot”)

The `context_offload` tool exists specifically to reduce active context when tool results are large:

- It writes large tool output into a file under an offload directory (example: `/context_offload/...`).
- It trims the runtime message history (drops the last two messages related to the tool call/result).
- It returns a summarized pointer telling the agent where to retrieve the full content later.

This is the core mechanism that keeps long sessions usable.

### 6) Sub-agent delegation (`task` tool)

For complex subtasks, the agent can call `task(description)`:

- A sub-agent is created with its own model + tool access.
- The sub-agent executes the subtask in isolation.
- The main agent receives the sub-agent’s final result content.

This “context isolation” prevents the main conversation from being polluted by deep sub-problems.

### 7) Safe code execution (Sandboxed Python)

For tasks requiring computation, validation, or scripting, the agent can execute Python code using `code_execution`:

- Code is stored in the virtual filesystem (typically at a path like `/scripts/script.py`).
- The code executes inside a **Pyodide sandbox**—a safe, isolated JavaScript-based Python environment.
- The sandbox cannot modify the host OS filesystem or access the network directly, preventing accidental data loss or security breaches.
- The agent can write small Python scripts to test ideas, process data, generate artifacts, or validate logic before storing results.
- Tool results include stdout, stderr, and return values.

This allows the agent to be computational without running untrusted code on the host machine.

### 8) Todo-driven long-horizon behavior

The system prompt encourages structured execution:

- `todo_write([...])` at the start of complex tasks.
- `todo_next(...)` to mark progress.

The UI extracts todos from tool calls and renders them as a live checklist.

---

## UI of the Project

### Dashboard walkthrough

The UI is built around observability:

- **Timeline view** shows the full execution trace in order.
- **Step cards** differentiate:
  - user inputs
  - model tokens / reasoning tokens
  - tool calls (name + args)
  - tool outputs
- **Threads sidebar** lets you create/switch conversations.
- **Filesystem viewer** shows the thread’s virtual filesystem; click files to preview.

### Model + reasoning controls

The UI can query and change the active model/reasoning setting:

- `GET /api/models` returns available models and current selection.
- `POST /api/models/change` switches model and persists the current thread before switching.

---

## API Reference

### Agent execution

**POST `/api/agent/execute`**

Request:

```json
{
  "task": "Your task here",
  "thread_id": "1",
  "reasoning": false
}
```

Response: SSE stream. Each `data:` line contains JSON shaped like:

```json
{
  "step": "user" | "model" | "tools" | "complete" | "error",
  "content": [
    {
      "type": "text" | "reasoning" | "tool_call" | "tool_call_chunk",
      "text": "...",
      "name": "tool_name",
      "args": {}
    }
  ]
}
```

### Threads

- `GET /api/threads` — list threads.
- `POST /api/threads/new` — create thread (auto-saves current).
- `POST /api/threads/change` — switch active thread.
- `GET /api/threads/{thread_id}/messages` — get timeline steps for rendering.
- `GET /api/threads/{thread_id}/filesystem` — get thread virtual filesystem.
- `GET /api/threads/active/name` — get active thread metadata.
- `POST /api/threads/save` — persist active thread.

### Models

- `GET /api/models` — list available models + current selection.
- `POST /api/models/change` — change model and/or reasoning.

### Health

- `GET /api/health` — health check.

---

## Customization

### Add/modify tools

- Edit `tools.py` to add new tool functions.
- Register tools in `server.py` inside `intialize_agent(...)`.

### Change default model

- Update the initial `current_model` and `models` list in `server.py`.
- Or change it at runtime through the UI via `/api/models/change`.

### UI styling

- Edit CSS files under `ui/src/components/*.css`.

---

## Technologies Used

- **Backend:** FastAPI, LangChain, LangGraph, SSE streaming
- **Frontend:** React 18, TypeScript, Vite
