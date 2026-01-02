
""" This file contains the implementation of various tools for an AI agent, 
that includes file system operations, todo list management, memory storage and retrieval, code execution, 
web search functionality and subtask delegation to subagent . These tools enable the agent to interact with a virtual file system,
perform web searches, and manage tasks effectively.
"""
from langchain.tools import tool, ToolRuntime
from langchain_community.tools import DuckDuckGoSearchResults
from typing import Dict, Literal
from schemas import (WriteResult, ReadResult, LsInfo, FileInfo, MemoryRecalled, WebSearchResult, Todo, NextTodo)
import trafilatura
import re
from langchain_sandbox import PyodideSandbox
import asyncio
import os
from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.chat_models import init_chat_model
from langchain.agents import create_agent  
from prompts import SYSTEM_PROMPT




load_dotenv()


#in-memory virtual file system instance
filesystem = {}
subagent_filesystem = {}
is_subagent_active = False


# function to get file system instance for agent or subagent
def get_files(get_agent_files:bool = False) -> Dict[str, str]:
    """ get the file system instance of agent or subagent """
    global filesystem, subagent_filesystem, is_subagent_active

    if is_subagent_active and not get_agent_files:
        return subagent_filesystem
    else:
        return filesystem

# function to set file system instance for agent or subagent
def set_files(new_files: Dict[str, str], set_agent_files: bool = False):
    """ set the file system instance for agent or subagent """
    global filesystem, subagent_filesystem, is_subagent_active
    
    if is_subagent_active and not set_agent_files:
        subagent_filesystem = new_files
    else:
        filesystem = new_files



# todo write tool to write the entire todos to the list
@tool
def todo_write(todos: list[Dict[str, str]]):
    """
    Write the entire todos to the list intially when starting a new task.

    When to use:
        - Initialize a new todo list at the start of a complex task.
        - Break down a large task into manageable subtasks.
        - Reset the todo list when starting a new objective.

    When NOT to use:
        - To mark a single task as complete (use todo_next instead).
        - To add one task to existing list (overwrite entire list).

    Examples:
        >>> todo_write([{"subtask": "Parse input", "status": "pending"}, 
                        {"subtask": "Process data", "status": "pending"}])
        >>> todo_write([{"subtask": "Research API docs", "status": "pending"},
                        {"subtask": "Implement auth", "status": "pending"},
                        {"subtask": "Write tests", "status": "pending"}])
    Args:
        todos (list[Dict[str, str]]): Complete list of Todo objects to store.

    Returns:
        str: Confirmation message of successful write.
    """
    files = get_files()
    files["/todos/todos.txt"] = todos

    return "Todo list written successfully to /todos/todos.txt"


# function to get the next todo item
@tool
def todo_next(completed_subtask:Dict[str, str] = None, intial_todo: bool = False):
    """
    Mark a subtask as completed and retrieve the next pending todo item.

    When to use:
        - To start processing the first todo item when beginning a new task, use --> todo_next(intial_todo=True).
        - After completing a subtask, to progress to the next one.
        - Track progress through a multi-step task.
        - Maintain sequential execution of planned tasks.

    When NOT to use:
        - When no todos have been created yet (use todo_write first).
        - To view all todos without marking completion (read /todos/todos.txt).

    Examples:
        >>> todo_next(intial_todo=True) # Get the first todo item only
        >>> todo_next(completed_subtask={"subtask": "Parse input", "status": "completed"})
        >>> todo_next(completed_subtask={"subtask": "Research API docs", "status": "completed"})

    Args:
        completed_subtask (Dict[str, str]): The Todo object that has been completed.
        intial_todo (bool): Flag to indicate retrieval of the first todo item only.
    Returns:
        NextTodo: Object with fields (subtask, instructions) for next pending task.
    """
    files = get_files()
    todos = files.get("/todos/todos.txt")

    if intial_todo:
        if not todos:
            return "No todos found. Please write todos first using todo_write tool."
        return NextTodo(
            subtask = todos[0]["subtask"],
            instructions = "This is the first todo item to be addressed."
        )

    #check if todos exist
    if not todos:
        return "No todos found. Please write todos first using todo_write tool."
    #mark the given subtask as completed
    todo_next = 0
    for todo in todos:
        todo_next += 1
        if todo["subtask"] == completed_subtask["subtask"]:
            todo["status"] = "completed"
            break
    #get the next pending todo  
    if todo_next < len(todos):
        return NextTodo(
            subtask = todos[todo_next]["subtask"],
            instructions = "This is the next todo item to be addressed.")
    else:
        return NextTodo(
            subtask = "All todos are completed.",
            instructions = "No more pending todo items.")      



#code for tools using the file system

#file write tool that first checks if file exists, it does not overwrite existing file and writes new file
@tool
def file_write(path: str, content: str):
    """
    Create a new file in the virtual filesystem at the given path
    and store the provided content. This function does not overwrite existing files.

    When to use:
        - Persist generated code, configuration, or documentation for later steps.
        - Save outputs that need to be referenced across tasks.
        - Create new files that will be used in subsequent operations.

    When NOT to use:
        - To modify or overwrite an existing file.
        - For ephemeral data that doesn't require persistence.

    Examples:
        >>> file_write("/projects/hello.py", "print('hello')")
        >>> file_write("/config/settings.json", '{"debug": true}')
        >>> file_write("/data/results.csv", "name,age\nAlice,30\nBob,25")
        >>> file_write("/docs/README.md", "# Project Title\n\nProject description here")

    Args:
        path (str): Full virtual filesystem path including filename.
        content (str): The textual content to write to the new file.

    Returns:
        WriteResult: Object with fields (path, status, error).
    """

    files = get_files()
    #check if file already exists
    if path in files.keys():
        return WriteResult(error=f"Cannot write to path:{path} because it already exists. Instead you can read and then make an edit, or write to a new path.",
                            path=path,
                            status="write failed",                          
                            )
    
    #write the content to the new file
    files[path] = content
    return WriteResult(path=path, status="successfully written to the file at the specified path")  



# read file tool to read the entire content of a file from the virtual filesystem
@tool
def file_read(path: str):
    """
    Read and retrieve the entire content of a file from the virtual filesystem.

    When to use:
        - Access previously created files for inspection or modification.
        - Read configuration files or data needed for current task.
        - Verify content of files created in earlier steps.

    When NOT to use:
        - When you need to list files in a directory (use list_files instead).
        - When searching for specific patterns (use grep instead).

    Examples:
        >>> file_read("/projects/hello.py")
        >>> file_read("/config/settings.json")
        >>> file_read("/data/results.csv")
        >>> file_read("/memory")

    Args:
        path (str): Full virtual filesystem path to the file to read.

    Returns:
        ReadResult: Object with fields (path, content, error).
    """
    files = get_files()
    file_data = files.get(path)

    if file_data is None:
        return ReadResult(error=f"File '{path}' not found", path=path)

    return ReadResult(path=path, content=file_data)


#list files in the given directory, the directory may contain files and sub directories
@tool
def list_files(directory_path: str):
    """
    List all files and subdirectories within the specified directory path.

    When to use:
        - Explore the structure of a directory.
        - Discover what files exist before reading or modifying them.
        - Verify that files were created successfully in a directory.

    When NOT to use:
        - When you know the exact file path and want to read its content.
        - When searching for files matching a specific pattern (use glob_info instead).

    Examples:
        >>> list_files("/projects")
        >>> list_files("/config")
        >>> list_files("/data")
        >>> list_files("/todos")

    Args:
        directory_path (str): Path to the directory to list.

    Returns:
        LsInfo: Object containing list of FileInfo items (name, type, size, path) or error.
    """
    files = get_files()
    items = [path for path in files.keys() if path.startswith(directory_path)]
    if not items:
        return LsInfo(error=f"Directory '{directory_path}' not found or is empty")
    
    files_and_dirs = []
    for i in items:

        relative_path = i[len(directory_path)+1:] if directory_path != "/" else i[1:]
        is_dir = True if '/' in relative_path else False
        
        files_and_dirs.append(FileInfo(
            name = relative_path if not is_dir else relative_path.split('/')[0],
            type = "directory" if is_dir else "file",
            size = len(files[i]) if not is_dir else None,
            path = i
        ))

    return LsInfo(items=files_and_dirs)


#grep tool to search for pattern in files with optional glob pattern
@tool
def grep(pattern: str, path: str = "/", glob: str | None = None):
    """
    Search for a regex pattern within file contents, optionally filtering by glob pattern.

    When to use:
        - Find specific text, function names, or code snippets across files.
        - Locate configuration values or constants.
        - Search within a specific directory or file type.

    When NOT to use:
        - When you need to list files by name pattern only (use glob_info instead).
        - When you need the full content of a file (use file_read instead).

    Examples:
        >>> grep("def main", "/projects")
        >>> grep("import.*numpy", "/", "*.py")
        >>> grep("class.*Error", "/projects", "*.py")
        >>> grep("TODO|FIXME", "/")

    Args:
        pattern (str): Regex pattern to search for in file contents.
        path (str): Starting directory path to search within. Defaults to "/".
        glob (str | None): Optional glob pattern to filter files by name.

    Returns:
        list[dict]: List of matches with fields (file, line_num, line).
    """
    files = get_files()
    matches = []
    for file_path, content in files.items():
        if not file_path.startswith(path):
            continue
        if '/' in file_path[len(path)+1:]:
            continue
        if glob and not re.match(glob.replace("*", ".*"), file_path):
            continue
        for line_num, line in enumerate(content.splitlines(), start=1):
            if re.search(pattern, line):
                matches.append({"file": file_path, "line_num": line_num, "line": line})
    return matches



#glob info tool to get file info matching the glob pattern in the given path
@tool
def glob_info(pattern: str, path: str):
    """
    Get information about files matching a glob pattern within a directory.

    When to use:
        - Find all files with specific extensions (e.g., *.py, *.json).
        - Locate files matching a naming pattern (e.g., test_*.py).
        - Get file metadata (name, size, path) for matching files.

    When NOT to use:
        - When you need to search file contents (use grep instead).
        - When you want to list all files in a directory (use list_files instead).

    Examples:
        >>> glob_info("*.py", "/projects")
        >>> glob_info("test_*.json", "/tests")
        >>> glob_info("*.md", "/docs")
        >>> glob_info("config_*.yaml", "/config")

    Args:
        pattern (str): Glob pattern to match file names.
        path (str): Directory path to search within.

    Returns:
        list[FileInfo]: List of FileInfo objects (name, type, size, path) for matching files.
    """
    files = get_files()
    matched_files = []
    for file_path in files.keys():
        if not file_path.startswith(path):
            continue
        if '/' in file_path[len(path)+1:]:
            continue
        if re.match(pattern.replace("*", ".*"), file_path):
            matched_files.append(FileInfo(name=path.split('/')[-1], type= "file", size=len(files[file_path]), path=file_path))
    return matched_files



# content offload tool to offload large content to a file and return a summarized content and reference the full context file.
@tool
def context_offload(path: str, name:str, runtime: ToolRuntime, summary:str):
    """
    Offload large content to a file and return a summarized content and reference the full context file.

    When to use:
        - Tool results exceed reasonable context size (>3000 tokens).
        - Preserve detailed information for potential future reference.
        - Reduce active context when full content isn't immediately needed.

    When NOT to use:
        - Content is small 
        - content is needed for immediate processing or immediate subsequent steps.
        - Summary alone is insufficient for the current task.

    Examples:
        >>> context_offload("/context_offload", "search_results", runtime, 
                            "Web search about Python async programming")
        >>> context_offload("/context_offload", "api_docs", runtime,
                            "Complete API documentation for FastAPI endpoints")

    Args:
        path (str): Directory path where offloaded file will be stored.
        name (str): Base name for the offloaded content file, name should reflect the content.
        summary (str): Brief description of the offloaded content.

    Returns:
        WebSearchResult: Object with summary, size, file reference, and access instructions.
    """

    #give unique file name
    import uuid
    unique_id = str(uuid.uuid4())
    path = path + f"/{name}_{unique_id}.txt"

    files = get_files()

    messages= runtime.state['messages']

    reduced_context_messages = messages[:-2]  # Exclude the last two messages (tool call and tool result)

    runtime.state['messages'] = reduced_context_messages #update the messages in the runtime state with reduced context

    files[path] = messages[-2].content  #write the actual content to the file

    offloaded_context= f"This is the summary of the tool result {summary} for more details refer to the file at {path}"

    return WebSearchResult(
        content= offloaded_context, 
        size= f"{len(offloaded_context)/4} Tokens",
        state_of_content="summarized",  
        file_name = f"{name}_{unique_id}.txt",
        instructions="Refer to the file for full content",
        reference=path
    )


# memorization tool to store important information in persistent memory for future recall
@tool()
def memorization(incident: str, details: str):
    """
    Store important information of the task process in persistent memory for future recall.

    When to use:
        - Record user preferences, constraints, or requirements.
        - When context was offloaded, remember this information for later use.
        - Save key decisions or outcomes for later reference.
        - Store context that may be relevant across multiple tasks.

    When NOT to use:
        - For temporary data only needed in current task.
        - To retrieve memory (use memory_recollection instead).

    Examples:
        >>> memorization("User prefers Python 3.10", 
                        "User explicitly stated to use Python 3.10 syntax")
        >>> memorization("Project uses pytest for testing",
                        "User confirmed all tests should follow pytest conventions")

    Args:
        incident (str): Brief description of the event or information.
        details (str): Detailed information about the event.

    Returns:
        str: Confirmation message of successful memorization.
    """
    files = get_files() 
    memory = files.get("/memory/memory.txt","")
    
    memory = memory + f"\nMemory event: {incident} - memory event details: {details}" 
    files["/memory/memory.txt"] = memory

    return "incident memorized successfully"

# memory recollection tool to retrieve all previously stored information from persistent memory
@tool
def memory_recollection():
    """
    Retrieve all previously stored information from persistent memory.

    When to use:
        - When long conversation happended and to recollect important details for current task.
        - When progress is stucked and recalling past memory may help.
        - Recall user preferences or constraints before taking action.
        - Review past decisions relevant to current task.
        - Access context from previous interactions or sessions.

    When NOT to use:
        - To store new information (use memorization instead).
        - When memory hasn't been populated yet.

    Examples:
        >>> memory_recollection()  # Retrieve all stored preferences
        >>> memory_recollection()  # Check for user constraints before proceeding

    Args:
        None

    Returns:
        MemoryRecalled: Object containing all stored memory information.
    """

    files = get_files()
    memory_info = files.get("/memory/memory.txt","No memory found.")

    return MemoryRecalled( memory=memory_info )


# function to perform web search and extract main content from top results
def search_and_extract(query: str):
    
    def extract_main_text(url: str) -> str:
        downloaded = trafilatura.fetch_url(url)
        if not downloaded:
            return "Error downloading page"
        
        text = trafilatura.extract(downloaded, include_comments=False, include_images=False, include_tables=False)
        return text or "No extractable text found"

    max_results = 2
    search = DuckDuckGoSearchResults(output_format="list", num_results=max_results)
    results = search.invoke(query)

    formated_text =""

    for i, item in enumerate(results[:max_results], start=1):
        url = item.get("link")
        title = item.get("title")
        if not url:
            continue
        
        text = extract_main_text(url)
                
        # Remove URLs
        text = re.sub(r'http[s]?://\S+', '', text)

        # Remove references like [1], (1), (ref)
        text = re.sub(r'\[\d+\]', '', text)
        text = re.sub(r'\(\d+\)', '', text)
        text = re.sub(r'\([rR]ef\)', '', text)

        # Remove caret notes like ^ a b …
        text = re.sub(r'\^.*', '', text)

        # Split into lines, remove lines starting with - or * (lists)
        lines = []
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            if line.startswith('-') or line.startswith('*'):
                continue
            lines.append(line)
        formated_text = formated_text + "\n \n" + f"{title} \n \n {"\n".join(lines)}"
    return formated_text



# web search tool to perform web search using DuckDuckGo and extract main content from top results
@tool
def web_search(query: str):
    """
    Perform a web search using DuckDuckGo and extract main content from top results.

    When to use:
        - Gather current information not in training data.
        - Research APIs, libraries, or documentation.
        - Find factual information, tutorials, or examples.

    When NOT to use:
        - For information already available in context or memory.
        - When offline or file-based sources are sufficient.

    Examples:
        >>> web_search("Python asyncio best practices 2024")
        >>> web_search("FastAPI websocket tutorial")
        >>> web_search("LangChain agent tools documentation")
        >>> web_search("How to handle rate limiting in REST APIs")

    Args:
        query (str): Search query string.

    Returns:
        WebSearchResult: Object with content, size, offload instructions if large.
    """

    text = search_and_extract(query)

    inst = None

    threshold = 3000  # token threshold for offloading
    if len(text)> threshold:
        inst = "This content is too large so, offload the content only if you dont want entire content for near subsequent steps to /context_offload/web_search_results directory using context_offload tool for future reference."
        
    return WebSearchResult(
        content=text,
        size=f"{len(text)/4} Tokens",
        state_of_content="actual",
        file_name=None,
        instructions=inst,
        reference=None
    )



# code execution tool to execute python code in a pyodide sandbox
@tool
def code_execution(path_to_module: str):
    """
    Execute Python code from a specified module path using a Pyodide sandbox.
    When to use:
        - Run dynamic Python code in a secure, isolated environment.
        - Test code snippets or modules without affecting the host system.

    When NOT to use:
        - For non-Python code execution.
    
    Examples:
        >>> code_execution("/projects/hello.py")
        >>> code_execution("/scripts/data_analysis.py")
        >>> code_execution("/utils/helpers.py")
    
    Args:
        path_to_module (str): Path to the Python module to execute.
    
    Returns:
        ExecutionResult: Object containing stdout, stderr, and execution status.
    """

    files = get_files()
    code = files.get(path_to_module)

    async def execute_code(code: str):
        
        #create pyodide sandbox
        sandbox = PyodideSandbox(
            allow_net=True, )
        
        return await sandbox.execute(code)
    
    result = asyncio.run(execute_code(code))

    return result


# task tool to delegate complex subtask to a subagent with access to tools
@tool
def task(description: str):
    """
    use this task tool when complext task needs to be delegated to a subagent with access to tools.

    When to use:
        - Delegate complex subtasks to a specialized subagent.
        - Break down large tasks into manageable components.
        - Leverage tool capabilities in a focused manner.

    When NOT to use:
        - For simple tasks that don't require delegation.
        - When the main agent can handle the task directly.

    Examples:
        >>> task("Implement user authentication with OAuth2")
        >>> task("Generate a data analysis report from CSV files")
    Args:
        description (str): Description of the complex subtask.
    
    Returns:
        str: details about the completed subtask. """
    

    model = init_chat_model(
            model="gpt-oss:20b",
            model_provider="ollama",
            base_url="https://ollama.com",
            api_key=os.getenv('OLLAMA_API_KEY'),
            temperature=0.7,
            max_tokens=1000,
        )

    tools = [
        todo_write,todo_next,
        memorization,memory_recollection,file_read,file_write,
        list_files,glob_info,grep,web_search,context_offload
        ]
    
    global is_subagent_active, subagent_filesystem
    is_subagent_active = True

    agent = create_agent(
            model,
            system_prompt=SYSTEM_PROMPT,
            tools=tools
            )
    
    response = agent.invoke(
        {"messages": [{"role": "user", "content": f"{description}"}]})
    
    is_subagent_active = False
    subagent_filesystem = {}
    
    return response['messages'][-1].content_blocks