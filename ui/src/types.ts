
export interface ModelInfo {
  models: string[];
  current_model: string;
  current_reasoning: boolean | string;
}
export interface ContentBlock {
  type: 'text' | 'tool_call' | 'reasoning';
  text?: string;
  name?: string;
  args?: Record<string, any>;
  id?: string;
  isStreaming?: boolean;
}

export interface AgentStep {
  step: 'model' | 'tools' | 'complete' | 'error';
  content: ContentBlock[];
}

export interface Message {
  id: string;
  step: string;
  content: ContentBlock[];
  timestamp: Date;
}

export interface TaskRequest {
  task: string;
  thread_id: string;
  reasoning?: boolean | string;
}

export interface Thread {
  name: string;
  thread_id: number;
}

export interface ThreadMessage {
  step: string;
  content: ContentBlock[];
}
