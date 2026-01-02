
from dataclasses import dataclass
from typing import Any, Literal, NotRequired, TypeAlias
from typing_extensions import TypedDict, Annotated

#schemas for all datastructures used in the Agent


# schema for todo item
@dataclass
class Todo:
    """Structure for a single todo item."""

    #subtask description
    subtask: str

    #status of the todo item
    status: Literal["pending", "in_progress", "completed"]


# schema for next todo item
@dataclass
class NextTodo:
    """Schema for the next todo item to be addressed."""

    # The next todo item
    subtask: str

    instructions: str = None  # Optional instructions for the todo item


# schemas for file system

# schema for write result
@dataclass
class WriteResult:
    """Result of a write operation."""
    
    # Optional error message if write failed
    error: str | None = None

    # Path of the written file
    path: str | None = None

    # Status of the write operation
    status: str | None = None


# schema for read result
@dataclass
class ReadResult:
    """Result of a read operation."""
    
    # Optional error message if read failed
    error: str | None = None

    # Content of the read file
    content: str | None = None

    # Path of the read file
    path: str | None = None


# schema for file info
@dataclass
class FileInfo:   
    """Information about a file or directory."""

    name: str | None = None

    # Type of the file
    type: str | None = None  

    # Size of the file
    size: int | None = None

    #path of the file
    path: str | None = None


# schema for ls info
@dataclass
class LsInfo:
    """Result of a list directory operation."""
    
    # List of files and directories
    items: list[FileInfo] | None = None

    # Optional error message if listing failed
    error: str | None = None



#schemas for memory tool

# schema for memory recalled
@dataclass
class MemoryRecalled:
    """Result of memory recollection."""
    
    # Retrieved memory information
    memory: str | None = None




#schema for web search tool result
@dataclass
class WebSearchResult:    
    """Result of web search operation."""   
    content:str
    size: str #no of tokens in the content
    state_of_content: Literal["actual", "summarized"] = "actual" #whether the content is actual or summarized
    file_name: str | None = None #if summarized then file name where content is stored
    instructions: str | None = None #instructions to see the fullcontent
    reference: str | None = None #reference path for the content in the file system


# schema for conversation thread
@dataclass
class ConversationThread:
    """Structure for a conversation thread."""
    name: str
    thread_id: str
    file_system: dict
    messages: list
    state: Literal["active", "inactive"]

