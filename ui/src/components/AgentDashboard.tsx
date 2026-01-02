import React, { useState, useRef, useEffect } from 'react';
import { streamAgentTask, getThreads, createNewThread, changeThread, getThreadMessages, getThreadFilesystem, getActiveThreadName, saveActiveThread, getModels, changeModel } from '../api';
import { Message, Thread, ModelInfo } from '../types';
import StepCard from './StepCard';
import FileSystemViewer from './FileSystemViewer';
import FilePreviewModal from './FilePreviewModal';
import './AgentDashboard.css';

interface Todo {
  subtask: string;
  status: 'pending' | 'in_progress' | 'completed';
}

const AgentDashboard: React.FC = () => {
  const [task, setTask] = useState('');
  const [currentTask, setCurrentTask] = useState<string | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [isProcessing, setIsProcessing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [isSidebarOpen, setIsSidebarOpen] = useState(true);
  const [threadId, setThreadId] = useState<number | null>(null);
  const [threads, setThreads] = useState<Thread[]>([]);
  const [todos, setTodos] = useState<Todo[]>([]);
  const [isTodoCollapsed, setIsTodoCollapsed] = useState(false);
  const [isLoadingThreads, setIsLoadingThreads] = useState(true);
  const [isFilesystemOpen, setIsFilesystemOpen] = useState(false);
  const [filesystem, setFilesystem] = useState<Record<string, string>>({});
  const [previewFile, setPreviewFile] = useState<{ path: string; content: string } | null>(null);
  const [reasoning, setReasoning] = useState<boolean | string>(false);
  const [model, setModel] = useState<string>('');
  const [models, setModels] = useState<string[]>([]);
  const [isBrainDropdownOpen, setIsBrainDropdownOpen] = useState(false);
  const [isModelDropdownOpen, setIsModelDropdownOpen] = useState(false);
  const [isReasoningDropdownOpen, setIsReasoningDropdownOpen] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const hasInitialized = useRef(false);
  const brainDropdownRef = useRef<HTMLDivElement>(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  // Close brain/model/reasoning dropdowns when clicking outside
  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (brainDropdownRef.current && !brainDropdownRef.current.contains(event.target as Node)) {
        setIsBrainDropdownOpen(false);
        setIsModelDropdownOpen(false);
        setIsReasoningDropdownOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
    };
  }, []);

  // Load threads and models on component mount
  useEffect(() => {
    if (!hasInitialized.current) {
      hasInitialized.current = true;
      loadThreads();
      loadModels();
    }
  }, []);

  const loadModels = async () => {
    try {
      const data: ModelInfo = await getModels();
      setModels(data.models);
      setModel(data.current_model);
      setReasoning(data.current_reasoning);
    } catch (e) {
      // fallback: just use default
      setModels(['gpt-oss:20b']);
      setModel('gpt-oss:20b');
      setReasoning(false);
    }
  };
  // Handle model or reasoning change
  const handleModelReasoningChange = async (newModel: string, newReasoning: boolean | string) => {
    try {
      setModel(newModel);
      setReasoning(newReasoning);
      await changeModel(newModel, newReasoning);
    } catch (e) {
      // Optionally show error
    }
  };

  const loadThreads = async () => {
    setIsLoadingThreads(true);
    try {
      const threadList = await getThreads();
      console.log('Loaded threads:', threadList);
      setThreads(threadList);
      
      if (threadList.length === 0) {
        // No threads exist, create a new one
        await handleCreateNewThread();
      } else {
        // Open the last thread (most recent)
        const lastThread = threadList[threadList.length - 1];
        await loadThread(lastThread.thread_id);
      }
    } catch (error) {
      console.error('Error loading threads:', error);
      // If there's an error, create a new thread
      await handleCreateNewThread();
    } finally {
      setIsLoadingThreads(false);
    }
  };

  const loadThread = async (tid: number) => {
    try {
      setThreadId(tid);
      
      // Change thread on backend first
      await changeThread(tid);
      
      // Then get messages
      const data = await getThreadMessages(tid);
      
      // Convert thread messages to UI messages
      const loadedMessages: Message[] = data.messages.map((msg, idx) => ({
        id: `msg-${tid}-${idx}`,
        step: msg.step,
        content: msg.content,
        timestamp: new Date(),
      }));
      
      setMessages(loadedMessages);
      
      // Finally load filesystem for this thread
      const fsData = await getThreadFilesystem(tid);
      setFilesystem(fsData);
    } catch (error) {
      console.error('Error loading thread:', error);
      setError('Failed to load conversation');
    }
  };

  const handleCreateNewThread = async () => {
    try {
      setFilesystem({});
      const newThread = await createNewThread();
      setThreadId(newThread.thread_id);
      setMessages([]);
      setTodos([]);
      setError(null);
      
      // Refresh thread list
      const threadList = await getThreads();
      console.log('Refreshed threads after creation:', threadList);
      setThreads(threadList);
    } catch (error) {
      console.error('Error creating new thread:', error);
      setError('Failed to create new conversation');
    }
  };

  const handleThreadClick = async (tid: number) => {
    if (tid === threadId) return; // Already on this thread
    await loadThread(tid);
  };

  useEffect(() => {
    // Extract todos from tool calls
    const extractTodos = () => {
      let currentTodos: Todo[] = [];
      const completedSubtasks = new Set<string>();
      
      // Scan all messages from start to end
      for (const msg of messages) {
        if (msg.step === 'model') {
          for (const block of msg.content) {
            if (block.type === 'tool_call') {
              // Found todo_write - set the initial todos
              if (block.name === 'todo_write' && block.args?.todos) {
                currentTodos = [...block.args.todos];
              }
              // Found todo_next with completed subtask - mark it as completed
              else if (block.name === 'todo_next' && block.args?.completed_subtask) {
                completedSubtasks.add(block.args.completed_subtask.subtask);
              }
            }
          }
        }
      }
      
      // Apply completed status to todos
      if (currentTodos.length > 0) {
        const updatedTodos = currentTodos.map(t => ({
          ...t,
          status: completedSubtasks.has(t.subtask) ? 'completed' as const : t.status
        }));
        setTodos(updatedTodos);
      }
    };
    extractTodos();
  }, [messages]);

  // Save thread when window is closed
  useEffect(() => {
    const handleBeforeUnload = () => {
      // Use sendBeacon for reliable delivery during page unload
      if (threadId) {
        navigator.sendBeacon('/api/threads/save', JSON.stringify({ thread_id: threadId }));
      }
    };

    window.addEventListener('beforeunload', handleBeforeUnload);
    
    return () => {
      window.removeEventListener('beforeunload', handleBeforeUnload);
    };
  }, [threadId]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    
    if (!task.trim() || !threadId) return;

    setCurrentTask(task);
    // Don't clear messages - append to existing conversation
    setError(null);
    setIsProcessing(true);
    const currentTaskText = task;
    setTask('');

    // Check if this is the first message in the thread (before adding user message)
    const isFirstMessage = messages.length === 0;
    let hasUpdatedThreadName = false;
    let currentMessageId: string | null = null;
    let currentStep: string | null = null;

    // Add user message to timeline
    const userMessage: Message = {
      id: Math.random().toString(36).substr(2, 9),
      step: 'user',
      content: [{ type: 'text', text: currentTaskText }],
      timestamp: new Date(),
    };
    setMessages((prev) => [...prev, userMessage]);

    await streamAgentTask(
      currentTaskText,
      String(threadId),
      async (step) => {
        // Check if this is a new step or continuation of current step
        if (currentStep !== step.step || !currentMessageId) {
          // New step - create new message
          currentStep = step.step;
          currentMessageId = Math.random().toString(36).substr(2, 9);
          
          const message: Message = {
            id: currentMessageId,
            step: step.step,
            content: step.content,
            timestamp: new Date(),
          };
          setMessages((prev) => [...prev, message]);
        } else {
          // Same step - accumulate content into existing message
          setMessages((prev) => {
            const updatedMessages = [...prev];
            const lastMessageIndex = updatedMessages.findIndex(msg => msg.id === currentMessageId);
            
            if (lastMessageIndex >= 0) {
              const lastMessage = updatedMessages[lastMessageIndex];
              const newContent = [...lastMessage.content];
              
              for (const block of step.content) {
                if (block.type === 'text' && block.text) {
                  // Find last text block and append, or add new block
                  const lastTextBlockIndex = newContent.findLastIndex((b: any) => b.type === 'text');
                  if (lastTextBlockIndex >= 0) {
                    newContent[lastTextBlockIndex] = {
                      ...newContent[lastTextBlockIndex],
                      text: (newContent[lastTextBlockIndex] as any).text + block.text
                    };
                  } else {
                    newContent.push(block);
                  }
                } else if (block.type === 'reasoning' && block.text) {
                  // Find last reasoning block and append, or add new block
                  const lastReasoningBlockIndex = newContent.findLastIndex((b: any) => b.type === 'reasoning');
                  if (lastReasoningBlockIndex >= 0) {
                    newContent[lastReasoningBlockIndex] = {
                      ...newContent[lastReasoningBlockIndex],
                      text: (newContent[lastReasoningBlockIndex] as any).text + block.text,
                      isStreaming: true
                    };
                  } else {
                    newContent.push({ ...block, isStreaming: true });
                  }
                } else if (block.type !== 'text' && block.type !== 'reasoning') {
                  // For non-text/non-reasoning blocks (tool calls, etc.), just append
                  newContent.push(block);
                }
              }
              
              updatedMessages[lastMessageIndex] = {
                ...lastMessage,
                content: newContent
              };
            }
            
            return updatedMessages;
          });
        }
        
        // Update thread name only after first agent response (model or tools) in an empty chat
        if (isFirstMessage && !hasUpdatedThreadName && (step.step === 'model' || step.step === 'tools')) {
          hasUpdatedThreadName = true;
          try {
            const threadNameData = await getActiveThreadName();
            if (threadNameData.name) {
              setThreads((prevThreads) =>
                prevThreads.map((t) =>
                  t.thread_id === threadNameData.thread_id
                    ? { ...t, name: threadNameData.name }
                    : t
                )
              );
            }
          } catch (err) {
            console.error('Error updating thread name:', err);
          }
        }
      },
      (errorMsg) => {
        setError(errorMsg);
        setIsProcessing(false);
      },
      async () => {
        setIsProcessing(false);
        
        // Remove isStreaming flag from all reasoning blocks now that streaming is complete
        setMessages((prev) => {
          return prev.map(msg => ({
            ...msg,
            content: msg.content.map(block => {
              if (block.type === 'reasoning' && block.isStreaming) {
                const { isStreaming, ...rest } = block;
                return rest;
              }
              return block;
            })
          }));
        });
        
        // Refresh filesystem after task completion
        if (threadId) {
          try {
            const fsData = await getThreadFilesystem(threadId);
            setFilesystem(fsData);
            
            // Update thread name after completion if it was the first message and hasn't been updated yet
            if (isFirstMessage && !hasUpdatedThreadName) {
              try {
                const threadNameData = await getActiveThreadName();
                if (threadNameData.name) {
                  setThreads((prevThreads) =>
                    prevThreads.map((t) =>
                      t.thread_id === threadNameData.thread_id
                        ? { ...t, name: threadNameData.name }
                        : t
                    )
                  );
                }
              } catch (err) {
                console.error('Error updating thread name:', err);
              }
            }
          } catch (err) {
            console.error('Error refreshing filesystem:', err);
          }
        }
      },
      reasoning
    );
  };

  const handleReset = async () => {
    await handleCreateNewThread();
  };

  const handleFileClick = (path: string, content: string) => {
    setPreviewFile({ path, content });
  };

  const closePreview = () => {
    setPreviewFile(null);
  };

  return (
    <div className={`app-container ${isSidebarOpen ? 'sidebar-open' : 'sidebar-closed'} ${isFilesystemOpen ? 'filesystem-open' : ''}`}>
      {/* Sidebar */}
      <div className={`sidebar ${isSidebarOpen ? 'open' : 'closed'}`}>
        <div className="sidebar-content">
          <div className="sidebar-header">
            <button className="sidebar-logo">
              ✨
            </button>
          </div>

          <button
            onClick={handleReset}
            className="sidebar-new-chat"
            disabled={isProcessing}
          >
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none">
              <path d="M12 5v14M5 12h14" stroke="currentColor" strokeWidth="2" strokeLinecap="round"/>
            </svg>
            <span>New chat</span>
          </button>

          {/* Thread List */}
          <div className="thread-list">
            {isLoadingThreads ? (
              <div className="thread-loading">Loading...</div>
            ) : threads.length === 0 ? (
              <div className="thread-loading">No conversations yet</div>
            ) : (
              threads.slice().reverse().map((thread) => (
                <button
                  key={thread.thread_id}
                  className={`thread-item ${thread.thread_id === threadId ? 'active' : ''}`}
                  onClick={() => handleThreadClick(thread.thread_id)}
                  disabled={isProcessing}
                >
                  <span className="thread-name">{thread.name}</span>
                </button>
              ))
            )}
          </div>
        </div>
      </div>

      <button 
        className="sidebar-toggle"
        onClick={() => setIsSidebarOpen(!isSidebarOpen)}
        title={isSidebarOpen ? 'Close sidebar' : 'Open sidebar'}
      >
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none">
          <path d="M3 12h18M3 6h18M3 18h18" stroke="currentColor" strokeWidth="2" strokeLinecap="round"/>
        </svg>
      </button>

      {/* Filesystem Toggle Button */}
      <button 
        className="filesystem-toggle"
        onClick={() => setIsFilesystemOpen(!isFilesystemOpen)}
        title={isFilesystemOpen ? 'Close filesystem' : 'Open filesystem'}
      >
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"></path>
        </svg>
      </button>

      {/* Main Chat Area */}
      <div className="main-content">
        {messages.length === 0 ? (
          <div className="empty-state">
            <h1 className="empty-state-title">What's on your mind today?</h1>
          </div>
        ) : (
          <div className="chat-timeline">
            {messages.map((message, index) => (
              <StepCard
                key={message.id}
                step={message.step}
                content={message.content}
                index={index}
              />
            ))}

            {isProcessing && (
              <div className="timeline-item processing">
                <div className="processing-text">Thinking...</div>
              </div>
            )}

            {error && (
              <div className="timeline-item error">
                <div className="error-text">⚠️ {error}</div>
              </div>
            )}

            <div ref={messagesEndRef} />
          </div>
        )}

        {/* Todo List Widget */}
        {todos.length > 0 && !todos.every(t => t.status === 'completed') && (
          <div className="todo-widget">
            <div 
              className="todo-widget-header"
              onClick={() => setIsTodoCollapsed(!isTodoCollapsed)}
            >
              <svg 
                className={`todo-collapse-arrow ${isTodoCollapsed ? 'collapsed' : ''}`}
                width="16" 
                height="16" 
                viewBox="0 0 24 24" 
                fill="none" 
                stroke="currentColor" 
                strokeWidth="2"
              >
                <polyline points="6 9 12 15 18 9"></polyline>
              </svg>
              <span>Task Progress ({todos.filter(t => t.status === 'completed').length}/{todos.length})</span>
            </div>
            {!isTodoCollapsed && (
              <ul className="todo-widget-list">
                {todos.map((todo, idx) => (
                  <li 
                    key={idx} 
                    className={`todo-widget-item ${todo.status === 'completed' ? 'completed' : ''}`}
                  >
                    <span className="todo-checkbox">
                      {todo.status === 'completed' ? '✓' : ''}
                    </span>
                    <span className="todo-text">{todo.subtask}</span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}

        {/* Input Area */}
        <div className="input-area">

      {/* Filesystem Sidebar */}
      <div className={`filesystem-sidebar ${isFilesystemOpen ? 'open' : 'closed'}`}>
        <div className="filesystem-header">
          <h3>File System</h3>
          <button 
            className="filesystem-close"
            onClick={() => setIsFilesystemOpen(false)}
            title="Close filesystem"
          >
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <line x1="18" y1="6" x2="6" y2="18"></line>
              <line x1="6" y1="6" x2="18" y2="18"></line>
            </svg>
          </button>
        </div>
        <div className="filesystem-content">
          <FileSystemViewer filesystem={filesystem} onFileClick={handleFileClick} />
        </div>
      </div>

      {/* File Preview Modal */}
      {previewFile && (
        <FilePreviewModal
          isOpen={!!previewFile}
          filePath={previewFile.path}
          content={previewFile.content}
          onClose={closePreview}
        />
      )}
          <form onSubmit={handleSubmit} className="input-form">
            <div className="input-wrapper">
              <div className="reasoning-button-container" ref={brainDropdownRef}>
                <button
                  type="button"
                  className="reasoning-btn"
                  onClick={() => setIsBrainDropdownOpen(!isBrainDropdownOpen)}
                  title={`Model: ${model}, Reasoning: ${reasoning}`}
                >
                  🧠
                </button>
                {isBrainDropdownOpen && (
                  <div className="reasoning-dropdown" style={{ minWidth: 120 }}>
                    <button
                      type="button"
                      className="reasoning-option"
                      onClick={() => {
                        setIsModelDropdownOpen(!isModelDropdownOpen);
                        setIsReasoningDropdownOpen(false);
                      }}
                    >
                      Model: <b>{model}</b>
                    </button>
                    <button
                      type="button"
                      className="reasoning-option"
                      onClick={() => {
                        setIsReasoningDropdownOpen(!isReasoningDropdownOpen);
                        setIsModelDropdownOpen(false);
                      }}
                    >
                      Reasoning: <b>{String(reasoning)}</b>
                    </button>
                  </div>
                )}
                {isModelDropdownOpen && (
                  <div className="reasoning-dropdown" style={{ minWidth: 120, left: '110%' }}>
                    {models.map((m) => (
                      <button
                        key={m}
                        type="button"
                        className={`reasoning-option ${model === m ? 'active' : ''}`}
                        onClick={() => {
                          handleModelReasoningChange(m, reasoning);
                          setIsModelDropdownOpen(false);
                          setIsBrainDropdownOpen(false);
                        }}
                      >
                        {m}
                      </button>
                    ))}
                  </div>
                )}
                {isReasoningDropdownOpen && (
                  <div className="reasoning-dropdown" style={{ minWidth: 120, left: '110%' }}>
                    {[
                      { value: false, label: 'False' },
                      { value: true, label: 'True' },
                      { value: 'low', label: 'low' },
                      { value: 'medium', label: 'medium' },
                      { value: 'high', label: 'high' }
                    ].map((option) => (
                      <button
                        key={String(option.value)}
                        type="button"
                        className={`reasoning-option ${reasoning === option.value ? 'active' : ''}`}
                        onClick={() => {
                          handleModelReasoningChange(model, option.value);
                          setIsReasoningDropdownOpen(false);
                          setIsBrainDropdownOpen(false);
                        }}
                      >
                        {option.label}
                      </button>
                    ))}
                  </div>
                )}
              </div>
              <textarea
                value={task}
                onChange={(e) => setTask(e.target.value)}
                placeholder="Ask anything"
                className="input-field"
                rows={1}
                disabled={isProcessing}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault();
                    handleSubmit(e);
                  }
                }}
              />
              <div className="input-actions">
                <button
                  type="submit"
                  disabled={isProcessing || !task.trim()}
                  className="send-btn"
                  title="Send"
                >
                  <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                    <line x1="5" y1="12" x2="19" y2="12"></line>
                    <polyline points="12 5 19 12 12 19"></polyline>
                  </svg>
                </button>
              </div>
            </div>
          </form>
        </div>
      </div>
    </div>
  );
};

export default AgentDashboard;
