import json
import os
from tools import set_files, get_files
from dataclasses import dataclass
from typing import Literal, List, Tuple, Any, Dict
from schemas import ConversationThread
from langchain.messages import HumanMessage, AIMessage, SystemMessage, ToolMessage


# conversation path is current working directory + /data/conversation.json
conversation_file_path = os.path.join(os.getcwd(), 'data', 'conversations.json')


# convert langchain messages to dicts
def langchain_messages_to_dicts(messages: List) -> List[Dict[str, Any]]:
    
    msg_dicts: List[Dict[str, Any]] = []

    for msg in messages:

        if isinstance(msg, AIMessage): msg_dicts.append(msg.model_dump())
        elif isinstance(msg, HumanMessage): msg_dicts.append(msg.model_dump())
        elif isinstance(msg, ToolMessage): msg_dicts.append(msg.model_dump())
        elif isinstance(msg, SystemMessage): msg_dicts.append(msg.model_dump())
        else: raise ValueError(f"Unknown message type: {type(msg)}")
    
    return msg_dicts


# convert dict messages to langchain messages
def dict_msgs_to_langchain_messages(dict_msgs: List[Dict[str, Any]]) -> List:

    messages: List = []

    for msg in dict_msgs:
        msg_type = msg.get("type")

        if msg_type == "ai": messages.append(AIMessage(**msg))
        elif msg_type == "human": messages.append(HumanMessage(**msg))
        elif msg_type == "tool": messages.append(ToolMessage(**msg))
        elif msg_type == "system": messages.append(SystemMessage(**msg))
        else: raise ValueError(f"Unknown message type: {msg_type}")
    
    return messages


# read the json file from the given path
def read_json_file(file_path: str) -> dict:
    """Read a JSON file and return its content as a dictionary."""
    try:
        with open(file_path, 'r', encoding='utf-8') as file:
            return json.load(file)  
    except Exception as e:
        print(f"Error reading JSON file {file_path}: {e}")
        return {}   


#write to the json file 
def write_json_file(file_path: str, data: dict):
    """Write a dictionary to a JSON file."""
    try:
        with open(file_path, 'w', encoding='utf-8') as file:
            json.dump(data, file, indent=4)
    except Exception as e:
        print(f"Error writing JSON file {file_path}: {e}") 


# Initialize conversations.json if it doesn't exist or is empty
if not os.path.exists(conversation_file_path):
    os.makedirs(os.path.dirname(conversation_file_path), exist_ok=True)
    write_json_file(conversation_file_path, {"conversations": []})
else:
    # Check if file is empty or malformed
    data = read_json_file(conversation_file_path)
    if not data or 'conversations' not in data:
        write_json_file(conversation_file_path, {"conversations": []})


# save the current conversation thread to the JSON file
def save_conversation_thread(thread: ConversationThread, agent_state:Any):
    """Save the current conversation thread to the JSON file."""
    
    if thread:

        messages = []        
        if agent_state and agent_state.values:
            messages = agent_state.values['messages']
        
        conversation_data = read_json_file(conversation_file_path)

        old_thread = conversation_data['conversations'][int(thread.thread_id)-1]

        if messages:
            old_thread['messages'] = langchain_messages_to_dicts(messages)
        old_thread['file_system'] = get_files(get_agent_files=True)
        old_thread['state'] = 'inactive'
        old_thread['name'] = thread.name
        
        conversation_data['conversations'][int(old_thread['thread_id'])-1] = old_thread
        write_json_file(conversation_file_path, conversation_data)


# create a new conversation thread
def create_new_thread() -> ConversationThread:
    """Create a new conversation thread."""

    conversation_data = read_json_file(conversation_file_path)  

    new_thread_id = len(conversation_data['conversations']) + 1

    new_thread = ConversationThread(
        name= f"thread_{new_thread_id}",
        thread_id= new_thread_id,
        file_system={},
        messages=[],
        state='inactive'
    )

    #new_thread to dictionary and append to conversation_data
    conversation_data['conversations'].append(new_thread.__dict__)  

    write_json_file(conversation_file_path, conversation_data)  

    return new_thread


# change to a different conversation thread
def change_thread(new_thread_id:int, active_thread:ConversationThread, agent_state:any) -> ConversationThread:
    """Change to a different conversation thread."""

    conversation_data = read_json_file(conversation_file_path)
    thread_dict = conversation_data['conversations'][new_thread_id-1]

    # Save the current active thread before switching
    save_conversation_thread(active_thread, agent_state)

    new_thread = ConversationThread(**thread_dict)

    return new_thread

# list all conversation threads as tuples of (name, thread_id)
def list_threads()->List[Tuple]:

    conversation_data = read_json_file(conversation_file_path)
    threads = conversation_data['conversations']

    threads_tuple = []

    for thread in threads:
        threads_tuple.append((thread['name'], thread['thread_id']))

    return threads_tuple


# get the steps of a conversation thread
def steps_of_thread(thread: ConversationThread) -> list[dict]:
    """Get the steps of a conversation thread."""

    parsed = []
    msgs = dict_msgs_to_langchain_messages(thread.messages)
    for msg in msgs:
        step = ''
        role = msg.type
        if role == "tool":
            step = "tools"
        elif role == "ai":
            step = "model"
        elif role == "human":
            step = "user"

        # Some message types may not have content_blocks, fallback to content
        content_blocks = getattr(msg, "content_blocks", getattr(msg, "content", ""))             
        parsed.append({"step": step, "content": content_blocks})

    return parsed



