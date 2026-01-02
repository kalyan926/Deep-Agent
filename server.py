import re
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
#from numpy import save
from pydantic import BaseModel
from typing import Union
import json
import os
from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.chat_models import init_chat_model
from tools import (todo_write, todo_next, memorization, memory_recollection,
    file_read, file_write, list_files, glob_info, grep,
    context_offload, web_search,
    code_execution, task)   
from prompts import SYSTEM_PROMPT
from langgraph.checkpoint.memory import InMemorySaver  
from dataclasses import dataclass
from typing import Literal, List, Tuple
from langchain.tools import ToolRuntime
import asyncio
from tools import set_files, get_files
from naming import generate_conversation_title
from schemas import ConversationThread
from conversation_manager import (
    read_json_file, write_json_file,
    save_conversation_thread, create_new_thread, change_thread,
    list_threads, steps_of_thread ) 


# Load environment variables from a .env file
load_dotenv()

# Initialize FastAPI app
app = FastAPI()


# Enable CORS for frontend communication
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify exact origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)



# thread block
active_thread: ConversationThread | None = None

agent: any = None

models = ["gpt-oss:20b", "minimax-m2.1", "gemma3:4b", "gemma3:12b", "gemma3:27b", "gemini-3-pro-preview", "gemini-3-flash-preview","kimi-k2-thinking", "glm-4.7", "nemotron-3-nano:30b", "ministral-3:3b", "ministral-3:8b", "ministral-3:14b"]

# Track current model and reasoning level
current_model = models[0]
current_reasoning = False


# Initialize the agent with the given model and reasoning level
def intialize_agent(model_name, reasoning_level: Union[bool, str] = False):
    """Initialize the agent with the given model and reasoning level."""

    global agent, current_model, current_reasoning

    # Initialize the model
    model = init_chat_model(
        model=model_name,
        model_provider="ollama",
        base_url="https://ollama.com",
        api_key=os.getenv('OLLAMA_API_KEY'),
        temperature=0,
        reasoning=reasoning_level,
    )
    current_model = model_name
    current_reasoning = reasoning_level

    # Setup tools
    tools = [
        todo_write, todo_next,
        memorization, memory_recollection, file_read, file_write,
        list_files, glob_info, grep, web_search, context_offload,code_execution, task]
    
    agent = create_agent(
        model,
        system_prompt=SYSTEM_PROMPT,
        tools=tools,
        checkpointer=InMemorySaver() # Automatically saves conversation history in InMemorySaver
        )
    
    
# Initialize agent with default model
intialize_agent(model_name=current_model)


# conversation path is current working directory + /data/conversation.json
conversation_file_path = os.path.join(os.getcwd(), 'data', 'conversations.json')

# Set the active conversation thread by thread
def set_active_thread(thread : ConversationThread):
    """Set the active conversation thread by thread."""

    global active_thread

    thread.state = 'inactive'
    active_thread = thread
    # set the filesystem from the thread
    set_files(thread.file_system,set_agent_files=True)

# schema for agent execution request
class TaskRequest(BaseModel):
    task: str
    thread_id: str = "1"  # Default thread, can be changed for multiple conversations
    reasoning: Union[bool, str] = False  # Reasoning mode: False, True, 'low', 'medium', 'high'


async def stream_agent_response(task: str, thread_id: str = "1", reasoning: Union[bool, str] = False):
    """Stream agent execution steps to the client"""
    
    global agent
    
    try:
        # Send initial heartbeat
        yield f": heartbeat\n\n"

        global active_thread

        # loads the messages from the saved old thread into the agent state when switching threads
        if active_thread.state == 'inactive':            
            agent.update_state(
                {"configurable": {"thread_id": str(active_thread.thread_id)}},
                values={'messages': active_thread.messages}
            )
            active_thread.state = 'active'

        state = agent.get_state(
            {"configurable": {"thread_id": str(active_thread.thread_id)}})
        
        # Generate conversation title if not already set and no messages exist, based on the initial task
        if not state.values.get('messages'):
            active_thread.name = generate_conversation_title(task)

        current_node = None
        current_message_content = []
        tool_call_chunks = {}  # Track tool call chunks by index
        
        for token, metadata in agent.stream(
            {"messages": [{"role": "user", "content": task}]},
            {"configurable": {"thread_id": str(active_thread.thread_id)}},
            stream_mode="messages",
        ):
            try:
                node = metadata.get("langgraph_node")
                
                # Determine step type based on node
                step = "model" if node == "model" else "tools" if node == "tools" else node
                
                # Check if we've switched to a new node
                if current_node != node:
                    # If we have accumulated tool call chunks, assemble and send them
                    if tool_call_chunks:
                        assembled_tool_calls = []
                        for idx, chunks in tool_call_chunks.items():
                            # Assemble all chunks for this tool call
                            tool_id = None
                            tool_name = None
                            tool_args = ""
                            
                            for chunk in chunks:
                                if chunk.get('id'):
                                    tool_id = chunk['id']
                                if chunk.get('name'):
                                    tool_name = chunk['name']
                                if chunk.get('args'):
                                    tool_args += chunk['args']
                            
                            if tool_id and tool_name:
                                # Parse args as JSON if possible
                                try:
                                    parsed_args = json.loads(tool_args) if tool_args else {}
                                except json.JSONDecodeError:
                                    parsed_args = tool_args
                                
                                assembled_tool_calls.append({
                                    "type": "tool_call",
                                    "id": tool_id,
                                    "name": tool_name,
                                    "args": parsed_args
                                })
                        
                        if assembled_tool_calls:
                            response = {
                                "step": "model",
                                "content": assembled_tool_calls
                            }
                            yield f"data: {json.dumps(response)}\n\n"
                            await asyncio.sleep(0.01)
                        
                        tool_call_chunks = {}
                    
                    # If we have other accumulated content from previous node, send it
                    if current_node is not None and current_message_content:
                        response = {
                            "step": "model" if current_node == "model" else "tools",
                            "content": current_message_content
                        }
                        yield f"data: {json.dumps(response)}\n\n"
                        await asyncio.sleep(0.01)
                    
                    # Reset for new node
                    current_node = node
                    current_message_content = []
                
                # Get content blocks from the token
                content_blocks = token.content_blocks if hasattr(token, 'content_blocks') else []

                
                if content_blocks:
                    # Accumulate or send content based on type
                    for block in content_blocks:
                        # Check if this is a reasoning block
                        # Reasoning blocks typically have type='reasoning' or are marked in metadata
                        block_type = block.get('type', '')
                        is_reasoning = (
                            block_type == 'reasoning' or 
                            block.get('reasoning') is not None or
                            (isinstance(block, dict) and 'reasoning' in str(block.keys()).lower())
                        )
                        
                        if is_reasoning:
                            # Stream reasoning tokens immediately
                            reasoning_text = block.get('text') or block.get('reasoning') or str(block.get('content', ''))
                            if reasoning_text:
                                response = {
                                    "step": step,
                                    "content": [{
                                        "type": "reasoning",
                                        "text": reasoning_text
                                    }]
                                }
                                yield f"data: {json.dumps(response)}\n\n"
                                await asyncio.sleep(0.002)
                        
                        elif block.get('type') == 'text' and block.get('text'):
                            # Stream text tokens immediately
                            response = {
                                "step": step,
                                "content": [block]
                            }
                            yield f"data: {json.dumps(response)}\n\n"
                            await asyncio.sleep(0.002)  # Very small delay for smooth streaming
                        
                        elif block.get('type') == 'tool_call_chunk':
                            # Accumulate tool call chunks by index
                            idx = block.get('index', 0)
                            if idx not in tool_call_chunks:
                                tool_call_chunks[idx] = []
                            tool_call_chunks[idx].append(block)
                        
                        elif block.get('type') == 'tool_call':
                            # Send complete tool calls immediately
                            response = {
                                "step": step,
                                "content": [block]
                            }
                            yield f"data: {json.dumps(response)}\n\n"
                            await asyncio.sleep(0.01)
                        
                        elif block.get('type') == 'text' and node == 'tools':
                            # Tool result - send immediately
                            response = {
                                "step": "tools",
                                "content": [block]
                            }
                            yield f"data: {json.dumps(response)}\n\n"
                            await asyncio.sleep(0.01)
                            
            except Exception as chunk_error:
                print(f"Error processing chunk: {chunk_error}")
                continue
        
        # Send any remaining accumulated tool call chunks
        if tool_call_chunks:
            assembled_tool_calls = []
            for idx, chunks in tool_call_chunks.items():
                tool_id = None
                tool_name = None
                tool_args = ""
                
                for chunk in chunks:
                    if chunk.get('id'):
                        tool_id = chunk['id']
                    if chunk.get('name'):
                        tool_name = chunk['name']
                    if chunk.get('args'):
                        tool_args += chunk['args']
                
                if tool_id and tool_name:
                    # Parse args as JSON if possible
                    try:
                        parsed_args = json.loads(tool_args) if tool_args else {}
                    except json.JSONDecodeError:
                        parsed_args = tool_args
                    
                    assembled_tool_calls.append({
                        "type": "tool_call",
                        "id": tool_id,
                        "name": tool_name,
                        "args": parsed_args
                    })
            
            if assembled_tool_calls:
                response = {
                    "step": "model",
                    "content": assembled_tool_calls
                }
                yield f"data: {json.dumps(response)}\n\n"
        
        # Send any remaining accumulated content
        if current_message_content:
            response = {
                "step": "model" if current_node == "model" else "tools",
                "content": current_message_content
            }
            yield f"data: {json.dumps(response)}\n\n"
        
        # Send completion signal
        yield f"data: {json.dumps({'step': 'complete', 'content': []})}\n\n"
        
    except GeneratorExit:
        # Client disconnected
        print("Client disconnected during streaming")
        return
    except Exception as e:
        print(f"Stream error: {e}")
        error_response = {
            "step": "error",
            "content": [{"type": "text", "text": str(e)}]
        }
        yield f"data: {json.dumps(error_response)}\n\n"



# --- API: Execute agent with streaming response ---
@app.post("/api/agent/execute")
async def execute_agent(request: TaskRequest):
    """Execute agent with streaming response"""
    return StreamingResponse(
        stream_agent_response(request.task, request.thread_id, request.reasoning),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
            "Access-Control-Allow-Origin": "*",
        }
    )

# --- API: Health check ---
@app.get("/api/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy"}

# --- API: List available models ---
@app.get("/api/models")
async def list_models():
    """Return the list of available models and the current selection."""
    return {"models": models, "current_model": current_model, "current_reasoning": current_reasoning}

# --- API: Change model and/or reasoning level ---
class ChangeModelRequest(BaseModel):
    model_name: str
    reasoning: Union[bool, str] = False

# --- API: Change model and/or reasoning level ---
@app.post("/api/models/change")
async def change_model(request: ChangeModelRequest):
    """Change the current model and/or reasoning level."""
    global current_model, current_reasoning
    global agent, active_thread

    if active_thread:
        agent_state = agent.get_state( {"configurable": {"thread_id": str(active_thread.thread_id)}})        
        if agent_state.values:
            # Save the current active thread's state before changing the model
            save_conversation_thread(active_thread, agent_state)
            # Update the active thread's messages and mark it as inactive so that they can be reloaded later
            active_thread.messages = agent_state.values['messages']
            active_thread.state = 'inactive'

    if request.model_name not in models:
        return {"error": "Model not found."}, 400
    intialize_agent(model_name=request.model_name, reasoning_level=request.reasoning)
    return {"success": True, "current_model": current_model, "current_reasoning": current_reasoning}



# --- API: List all conversation threads ---
@app.get("/api/threads")
async def get_threads():
    """Get list of all conversation threads"""
    threads = list_threads()

    return {"threads": [{"name": name, "thread_id": tid} for name, tid in threads]}

# --- API: Create a new conversation thread ---
@app.post("/api/threads/new")
async def new_thread():
    """Create a new conversation thread"""
    global active_thread
    global agent


    if active_thread:
        agent_state = agent.get_state( {"configurable": {"thread_id": str(active_thread.thread_id)}})
        save_conversation_thread(active_thread, agent_state)
    
    thread = create_new_thread()
    set_active_thread(thread)

    return {
        "thread_id": thread.thread_id,
        "name": thread.name,
        "state": thread.state
    }


class ChangeThreadRequest(BaseModel):
    thread_id: int

# --- API: Change the active conversation thread ---
@app.post("/api/threads/change")
async def switch_thread(request: ChangeThreadRequest):
    """Change the active conversation thread"""
    global active_thread
    global agent
    
    agent_state = None
    if active_thread:
        agent_state = agent.get_state( {"configurable": {"thread_id": str(active_thread.thread_id)}})

    new_thread = change_thread(request.thread_id, active_thread, agent_state)
    set_active_thread(new_thread)
    return {"success": True, "active_thread_id": request.thread_id}


# --- API: Get messages for a specific thread to render in UI ---
@app.get("/api/threads/{thread_id}/messages")
async def get_thread_messages(thread_id: int):
    """Get messages for a specific thread"""
    conversation_data = read_json_file(conversation_file_path)
    if thread_id <= 0 or thread_id > len(conversation_data['conversations']):
        return {"error": "Thread not found"}, 404
    
    thread_data = conversation_data['conversations'][thread_id - 1]
    # Convert dict to ConversationThread object
    thread = ConversationThread(
        name=thread_data.get('name', f'thread_{thread_id}'),
        thread_id=thread_data.get('thread_id', thread_id),
        file_system=thread_data.get('file_system', {}),
        messages=thread_data.get('messages', []),
        state=thread_data.get('state', 'inactive')
    )
    steps = steps_of_thread(thread)
    return {"messages": steps, "thread_id": thread_id, "name": thread.name}


# --- API: Get filesystem for a specific thread ---
@app.get("/api/threads/{thread_id}/filesystem")
async def get_thread_filesystem(thread_id: int):
    """Get filesystem for a specific thread"""

    return {"filesystem": get_files(get_agent_files=True), "thread_id": thread_id}

# --- API: Get the active thread's name ---
@app.get("/api/threads/active/name")
async def get_active_thread_name():
    """Get the active thread's name"""
    global active_thread
    
    if not active_thread:
        return {"error": "No active thread"}, 404
    
    return {"thread_id": active_thread.thread_id, "name": active_thread.name}

# --- API: Save the current active thread when app is closed or refreshed ---
@app.post("/api/threads/save")
async def save_active_thread():
    """Save the current active thread"""
    global active_thread
    global agent
    
    if not active_thread:
        return {"error": "No active thread to save"}, 404
    
    try:
        agent_state = agent.get_state( {"configurable": {"thread_id": str(active_thread.thread_id)}})
        save_conversation_thread(active_thread, agent_state)
        return {"success": True, "thread_id": active_thread.thread_id}
    except Exception as e:
        return {"error": str(e)}, 500

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        app, 
        host="0.0.0.0", 
        port=8000, 
        log_level="info",
        timeout_keep_alive=75,
        access_log=True
    )
