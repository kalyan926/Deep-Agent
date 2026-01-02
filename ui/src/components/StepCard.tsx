import React, { useState, useEffect } from 'react';
import { createPortal } from 'react-dom';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { ContentBlock } from '../types';
import './StepCard.css';

interface StepCardProps {
  step: string;
  content: ContentBlock[];
  index: number;
}

const StepCard: React.FC<StepCardProps> = ({ step, content, index }) => {
  const [hoveredTool, setHoveredTool] = useState<string | null>(null);
  const [tooltipPosition, setTooltipPosition] = useState<{ top: number; left: number } | null>(null);
  const [expandedReasoning, setExpandedReasoning] = useState<Set<number>>(new Set());
  const [thinkingDots, setThinkingDots] = useState<number>(0);
  const [copiedMessageId, setCopiedMessageId] = useState<string | null>(null);
  const isModelStep = step === 'model';
  const isToolStep = step === 'tools';
  const isUserStep = step === 'user';

  // Animate thinking dots from 0 to 6
  useEffect(() => {
    const interval = setInterval(() => {
      setThinkingDots(prev => (prev + 1) % 7);
    }, 300);
    return () => clearInterval(interval);
  }, []);

  const copyToClipboard = async (text: string, messageId: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedMessageId(messageId);
      setTimeout(() => setCopiedMessageId(null), 2000);
    } catch (err) {
      console.error('Failed to copy text:', err);
    }
  };

  const toggleReasoning = (idx: number) => {
    setExpandedReasoning(prev => {
      const newSet = new Set(prev);
      if (newSet.has(idx)) {
        newSet.delete(idx);
      } else {
        newSet.add(idx);
      }
      return newSet;
    });
  };

  const handleMouseEnter = (e: React.MouseEvent, toolId: string) => {
    const rect = (e.currentTarget as HTMLElement).getBoundingClientRect();
    setTooltipPosition({
      top: rect.bottom + 8,
      left: rect.left
    });
    setHoveredTool(toolId);
  };

  const handleMouseLeave = () => {
    setHoveredTool(null);
    setTooltipPosition(null);
  };

  // Generate descriptive title based on tool name and args
  const getToolTitle = (toolName: string, args: any): string => {
    if (!args) return toolName;
    
    // Ensure args is an object
    let argsObj = args;
    if (typeof args === 'string') {
      try {
        argsObj = JSON.parse(args);
      } catch {
        return toolName;
      }
    }

    switch (toolName) {
      case 'file_write':
        const createPath = argsObj.path || argsObj.filePath || argsObj.file_path || 'file';
        return `Created \`${createPath}\``;
      case 'file_read':
        const readPath = argsObj.path || argsObj.filePath || argsObj.file_path || 'file';
        return `Read \`${readPath}\``;
      case 'replace_string_in_file':
        const editPath = argsObj.filePath || argsObj.file_path || argsObj.path || 'file';
        return `Edited \`${editPath.split('/').pop() || editPath.split('\\').pop() || editPath}\``;
      case 'list_files':
        const listPath = argsObj.directory_path || argsObj.path || 'directory';
        return `Listing Files \`${listPath}\``;
      case 'glob_info':
        const globPath = argsObj.path || 'path';
        const globPattern = argsObj.pattern || '*';
        return `Glob Info \`${globPattern}\` in \`${globPath}\``;
      case 'web_search':
        return `Web search \`${argsObj.query || argsObj.search_query || 'query'}\``;
      case 'grep':
        return `Searched for \`${argsObj.pattern || argsObj.query || 'pattern'}\``;
      case 'run_in_terminal':
        const cmd = argsObj.command || argsObj.cmd || '';
        return `Ran \`${cmd.length > 40 ? cmd.substring(0, 40) + '...' : cmd}\``;
      case 'todo_write':
        return 'Created Todos';
      case 'todo_next':
        if (argsObj.intial_todo === true) {
          return 'Starting First Todo';
        }
        if (argsObj.completed_subtask && argsObj.completed_subtask.subtask) {
          return `Getting Next Todo Completed: \`${argsObj.completed_subtask.subtask}\``;
        }
        return 'Getting Next Todo';
      case 'memorization':
        return `Memorizing \`${argsObj.incident || argsObj.content || argsObj.text || 'information'}\``;
      case 'memory_recollection':
        return 'Recalling Memory';
      case 'code_execution':
        const codePath = argsObj.path_to_module || argsObj.filePath || argsObj.file_path || argsObj.path || argsObj.module_name || argsObj.module || 'code';
        return `Executing \`${codePath}\``;
      case 'context_offload':
        // Prefer path name if available, fallback to summary/content
        return `Offloading Context \`${argsObj.path || argsObj.summary || argsObj.content || 'context'}\``;
      case 'task':
        return `Delegating Task \`${argsObj.description || 'subtask'}\``;
      default:
        // Extract first meaningful arg value
        const firstArg = Object.values(argsObj)[0];
        if (typeof firstArg === 'string' && firstArg.length < 50) {
          return `${toolName} \`${firstArg}\``;
        }
        return toolName;
    }
  };

  // For user messages
  if (isUserStep) {
    const userText = content.find(block => block.type === 'text' && block.text)?.text || '';
    const messageId = `user-${index}`;
    return (
      <div className="timeline-item user-message" style={{ animationDelay: `${index * 0.05}s` }}>
        <div className="user-message-content">
          {content.map((block, idx) => (
            block.type === 'text' && block.text && (
              <div key={idx} className="user-text">
                <div className="user-label">You</div>
                <div className="user-message-text">{block.text}</div>
              </div>
            )
          ))}
          {userText && (
            <button
              className="copy-btn"
              onClick={() => copyToClipboard(userText, messageId)}
              title="Copy message"
            >
              {copiedMessageId === messageId ? (
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <polyline points="20 6 9 17 4 12"></polyline>
                </svg>
              ) : (
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <rect x="9" y="9" width="13" height="13" rx="2" ry="2"></rect>
                  <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"></path>
                </svg>
              )}
            </button>
          )}
        </div>
      </div>
    );
  }

  // For model responses with tool calls
  if (isModelStep) {
    return (
      <>
        {content.map((block, idx) => {
          if (block.type === 'tool_call') {
            const toolId = block.id || `tool-${idx}`;
            const isHovered = hoveredTool === toolId;
            
            return (
              <React.Fragment key={idx}>
                <div 
                  className="timeline-wrapper"
                  style={{ animationDelay: `${index * 0.05}s` }}
                >
                  <div 
                    className="timeline-event"
                    onMouseEnter={(e) => handleMouseEnter(e, toolId)}
                    onMouseLeave={handleMouseLeave}
                  >
                    <div className="timeline-line-container">
                      <div className="timeline-dot tool-call"></div>
                      <div className="timeline-line"></div>
                    </div>
                    <div className="event-content">
                      <div className="event-title">
                        <ReactMarkdown remarkPlugins={[remarkGfm]}>
                          {getToolTitle(block.name || '', block.args)}
                        </ReactMarkdown>
                      </div>
                    </div>
                  </div>
                </div>
                {isHovered && tooltipPosition && createPortal(
                  <div 
                    className="event-tooltip"
                    style={{
                      top: `${tooltipPosition.top}px`,
                      left: `${tooltipPosition.left}px`
                    }}
                  >
                    <div className="tooltip-section">
                      <div className="tooltip-label">Tool: {block.name}</div>
                    </div>
                    {block.args && (
                      <div className="tooltip-section">
                        <div className="tooltip-label">Arguments:</div>
                        <pre className="tooltip-code">
                          {typeof block.args === 'string' 
                            ? block.args 
                            : JSON.stringify(block.args, null, 2)}
                        </pre>
                      </div>
                    )}
                  </div>,
                  document.body
                )}
              </React.Fragment>
            );
          } else if (block.type === 'text' && block.text) {
            const messageId = `agent-${index}-${idx}`;
            return (
              <div key={idx} className="timeline-item agent-response" style={{ animationDelay: `${index * 0.05}s` }}>
                <div className="response-content">
                  <div className="agent-label">Agent</div>
                  <div className="markdown-response">
                    <ReactMarkdown remarkPlugins={[remarkGfm]}>
                      {block.text}
                    </ReactMarkdown>
                  </div>
                  <button
                    className="copy-btn"
                    onClick={() => copyToClipboard(block.text || '', messageId)}
                    title="Copy message"
                  >
                    {copiedMessageId === messageId ? (
                      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                        <polyline points="20 6 9 17 4 12"></polyline>
                      </svg>
                    ) : (
                      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                        <rect x="9" y="9" width="13" height="13" rx="2" ry="2"></rect>
                        <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"></path>
                      </svg>
                    )}
                  </button>
                </div>
              </div>
            );
          } else if (block.type === 'reasoning' && (block.text || (block as any).reasoning)) {
            const isExpanded = expandedReasoning.has(idx);
            const reasoningText = block.text || (block as any).reasoning;
            const isStreamingReasoning = block.isStreaming;
            return (
              <div key={idx} className="timeline-item reasoning-block" style={{ animationDelay: `${index * 0.05}s` }}>
                <div className="reasoning-content">
                  <div 
                    className="reasoning-header"
                    onClick={() => toggleReasoning(idx)}
                  >
                    <div className="reasoning-label">
                      <svg 
                        className={`reasoning-arrow ${isExpanded ? 'expanded' : ''}`}
                        width="12" 
                        height="12" 
                        viewBox="0 0 24 24" 
                        fill="none" 
                        stroke="currentColor"
                      >
                        <path d="M9 18l6-6-6-6" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/>
                      </svg>
                      <span>💭 {isStreamingReasoning ? 'Thinking'+'.'.repeat(thinkingDots) : 'Thought....'}</span>
                    </div>
                  </div>
                  {isExpanded && (
                    <div className="reasoning-text">
                      <ReactMarkdown remarkPlugins={[remarkGfm]}>
                        {reasoningText}
                      </ReactMarkdown>
                    </div>
                  )}
                </div>
              </div>
            );
          }
          return null;
        })}
      </>
    );
  }

  // For tool results
  if (isToolStep) {
    return (
      <>
        {content.map((block, idx) => {
          if (block.type === 'text' && block.text) {
            const toolId = `result-${idx}`;
            const isHovered = hoveredTool === toolId;
            
            return (
              <React.Fragment key={idx}>
                <div 
                  className="timeline-wrapper"
                  style={{ animationDelay: `${index * 0.05}s` }}
                >
                  <div 
                    className="timeline-event"
                    onMouseEnter={(e) => handleMouseEnter(e, toolId)}
                    onMouseLeave={handleMouseLeave}
                  >
                    <div className="timeline-line-container">
                      <div className="timeline-dot tool-result"></div>
                      <div className="timeline-line"></div>
                    </div>
                    <div className="event-content">
                      <div className="event-title">
                        ✓ Result
                      </div>
                    </div>
                  </div>
                </div>
                {isHovered && tooltipPosition && block.text && createPortal(
                  <div 
                    className="event-tooltip result-tooltip"
                    style={{
                      top: `${tooltipPosition.top}px`,
                      left: `${tooltipPosition.left}px`
                    }}
                  >
                    <div className="tooltip-section">
                      <div className="tooltip-label">Output:</div>
                      <div className="tooltip-text">
                        <ReactMarkdown remarkPlugins={[remarkGfm]}>
                          {block.text}
                        </ReactMarkdown>
                      </div>
                    </div>
                  </div>,
                  document.body
                )}
              </React.Fragment>
            );
          }
          return null;
        })}
      </>
    );
  }

  return null;
};

export default StepCard;
