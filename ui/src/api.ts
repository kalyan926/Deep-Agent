// --- Model APIs ---
export interface ModelInfo {
  models: string[];
  current_model: string;
  current_reasoning: boolean | string;
}

export const getModels = async (): Promise<ModelInfo> => {
  const response = await fetch('/api/models');
  if (!response.ok) throw new Error('Failed to fetch models');
  return await response.json();
};

export const changeModel = async (model_name: string, reasoning: boolean | string): Promise<ModelInfo> => {
  const response = await fetch('/api/models/change', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ model_name, reasoning })
  });
  if (!response.ok) throw new Error('Failed to change model');
  return await response.json();
};
import { AgentStep, Thread, ThreadMessage } from './types';

export const streamAgentTask = async (
  task: string,
  threadId: string,
  onMessage: (step: AgentStep) => void,
  onError: (error: string) => void,
  onComplete: () => void,
  reasoning?: boolean | string
) => {
  let reader: ReadableStreamDefaultReader<Uint8Array> | null = null;
  
  try {
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 300000); // 5 minute timeout

    const response = await fetch('/api/agent/execute', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ task, thread_id: threadId, reasoning }),
      signal: controller.signal,
    });

    clearTimeout(timeoutId);

    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`);
    }

    if (!response.body) {
      throw new Error('Response body is not readable');
    }

    reader = response.body.getReader();
    const decoder = new TextDecoder();

    let buffer = '';

    while (true) {
      const { done, value } = await reader.read();
      
      if (done) {
        onComplete();
        break;
      }

      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split('\n');
      
      // Keep the last incomplete line in the buffer
      buffer = lines.pop() || '';

      for (const line of lines) {
        const trimmedLine = line.trim();
        
        // Skip heartbeat and empty lines
        if (!trimmedLine || trimmedLine.startsWith(':')) {
          continue;
        }
        
        if (trimmedLine.startsWith('data: ')) {
          const jsonStr = trimmedLine.slice(6).trim();
          if (jsonStr) {
            try {
              const data: AgentStep = JSON.parse(jsonStr);
              
              if (data.step === 'complete') {
                onComplete();
                return;
              }
              
              if (data.step === 'error') {
                onError(data.content[0]?.text || 'Unknown error');
                return;
              }
              
              onMessage(data);
            } catch (e) {
              console.error('Error parsing SSE data:', e, 'Line:', jsonStr);
            }
          }
        }
      }
    }
  } catch (error) {
    if (reader) {
      try {
        await reader.cancel();
      } catch (cancelError) {
        console.error('Error canceling reader:', cancelError);
      }
    }
    
    if (error instanceof Error) {
      if (error.name === 'AbortError') {
        onError('Request timeout. Please try again.');
      } else {
        onError(error.message);
      }
    } else {
      onError('An unknown error occurred');
    }
  }
};

export const getThreads = async (): Promise<Thread[]> => {
  const response = await fetch('/api/threads');
  const data = await response.json();
  return data.threads;
};

export const createNewThread = async (): Promise<{ thread_id: number; name: string }> => {
  const response = await fetch('/api/threads/new', {
    method: 'POST',
  });
  return await response.json();
};

export const changeThread = async (threadId: number): Promise<void> => {
  await fetch('/api/threads/change', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ thread_id: threadId }),
  });
};

export const getThreadMessages = async (threadId: number): Promise<{ messages: ThreadMessage[]; thread_id: number; name: string }> => {
  const response = await fetch(`/api/threads/${threadId}/messages`);
  return await response.json();
};

export const getThreadFilesystem = async (threadId: number): Promise<Record<string, string>> => {
  const response = await fetch(`/api/threads/${threadId}/filesystem`);
  const data = await response.json();
  return data.filesystem || {};
};

export const getActiveThreadName = async (): Promise<{ thread_id: number; name: string }> => {
  const response = await fetch('/api/threads/active/name');
  return await response.json();
};

export const saveActiveThread = async (): Promise<{ success: boolean }> => {
  const response = await fetch('/api/threads/save', {
    method: 'POST',
  });
  return await response.json();
};
