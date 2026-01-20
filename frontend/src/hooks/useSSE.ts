import { useCallback, useRef } from 'react';
import { getStreamUrl } from '../services/api';
import { useChatStore } from '../stores/chatStore';
import { useAgentStore } from '../stores/agentStore';

interface SSEEvent {
  event_type: string;
  timestamp: string;
  session_id: string;
  [key: string]: unknown;
}

export function useSSE() {
  const eventSourceRef = useRef<EventSource | null>(null);
  const messageIdRef = useRef<string | null>(null);

  const { appendToMessage, setMessageStreaming, setProcessing, setError } = useChatStore();
  const { addSubagent, completeSubagent, setCurrentTool, setStatus } = useAgentStore();

  const connect = useCallback((sessionId: string, assistantMessageId: string) => {
    // Close existing connection
    if (eventSourceRef.current) {
      eventSourceRef.current.close();
    }

    messageIdRef.current = assistantMessageId;
    const url = getStreamUrl(sessionId);
    const eventSource = new EventSource(url);
    eventSourceRef.current = eventSource;

    setStatus('processing');

    // Handle different event types
    eventSource.addEventListener('text_delta', (e) => {
      const data: SSEEvent = JSON.parse(e.data);
      if (messageIdRef.current) {
        appendToMessage(messageIdRef.current, data.text as string);
      }
    });

    eventSource.addEventListener('subagent_spawn', (e) => {
      const data: SSEEvent = JSON.parse(e.data);
      addSubagent({
        subagent_id: data.subagent_id as string,
        subagent_type: data.subagent_type as string,
        description: data.description as string,
        is_active: true,
      });
    });

    eventSource.addEventListener('subagent_complete', (e) => {
      const data: SSEEvent = JSON.parse(e.data);
      completeSubagent(data.subagent_id as string);
    });

    eventSource.addEventListener('tool_start', (e) => {
      const data: SSEEvent = JSON.parse(e.data);
      setCurrentTool({
        tool_name: data.tool_name as string,
        tool_use_id: data.tool_use_id as string,
        agent_id: data.agent_id as string,
        timestamp: data.timestamp,
      });
    });

    eventSource.addEventListener('tool_complete', () => {
      setCurrentTool(null);
    });

    eventSource.addEventListener('message_complete', () => {
      if (messageIdRef.current) {
        setMessageStreaming(messageIdRef.current, false);
      }
      setProcessing(false);
      setStatus('completed');
      eventSource.close();
    });

    eventSource.addEventListener('error', (e) => {
      const data: SSEEvent = JSON.parse((e as MessageEvent).data || '{}');
      setError(data.message as string || 'An error occurred');
      setProcessing(false);
      setStatus('error');
      if (messageIdRef.current) {
        setMessageStreaming(messageIdRef.current, false);
      }
      eventSource.close();
    });

    eventSource.onerror = () => {
      // Connection error
      if (eventSource.readyState === EventSource.CLOSED) {
        setProcessing(false);
        if (messageIdRef.current) {
          setMessageStreaming(messageIdRef.current, false);
        }
      }
    };

    return () => {
      eventSource.close();
    };
  }, [appendToMessage, setMessageStreaming, setProcessing, setError, addSubagent, completeSubagent, setCurrentTool, setStatus]);

  const disconnect = useCallback(() => {
    if (eventSourceRef.current) {
      eventSourceRef.current.close();
      eventSourceRef.current = null;
    }
  }, []);

  return { connect, disconnect };
}
