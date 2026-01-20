import { useCallback, useRef, useEffect } from 'react';
import { useChatStore } from '../stores/chatStore';
import { useAgentStore, Artifact } from '../stores/agentStore';

interface WSEvent {
  event_type: string;
  timestamp: string;
  session_id: string;
  [key: string]: unknown;
}

const WS_BASE = import.meta.env.DEV
  ? 'ws://localhost:8000/api'
  : `ws://${window.location.host}/api`;

export function useWebSocket() {
  const wsRef = useRef<WebSocket | null>(null);
  const messageIdRef = useRef<string | null>(null);
  const sessionIdRef = useRef<string | null>(null);
  const reconnectTimeoutRef = useRef<NodeJS.Timeout | null>(null);

  const { appendToMessage, setMessageStreaming, setProcessing, setError, setSessionId } = useChatStore();
  const { addSubagent, completeSubagent, setCurrentTool, setStatus, addThinkingStep, addDispatchAction, setArtifacts } = useAgentStore();

  const handleMessage = useCallback((event: MessageEvent) => {
    try {
      const data: WSEvent = JSON.parse(event.data);
      console.log('[WS] Received:', data.event_type, data);

      switch (data.event_type) {
        case 'message_received':
          // Acknowledgment that message was received
          setStatus('processing');
          break;

        case 'text_delta':
          if (messageIdRef.current) {
            // Handle both direct text and nested data.text formats
            const text = (data.data as { text?: string })?.text || (data.text as string) || '';
            if (text) {
              appendToMessage(messageIdRef.current, text);
            }
          }
          break;

        case 'thinking':
          // Agent's thinking/reasoning process
          addThinkingStep({
            content: data.content as string,
            phase: data.phase as string,
            agent_id: data.agent_id as string || 'MAIN_AGENT',
            timestamp: data.timestamp,
          });
          console.log('[WS] Thinking:', data.phase, data.content);
          break;

        case 'dispatch':
          // Agent dispatch/scheduling event
          addDispatchAction({
            action: data.action as string,
            target_agent: data.target_agent as string,
            task_summary: data.task_summary as string,
            reason: data.reason as string | undefined,
            timestamp: data.timestamp,
          });
          console.log('[WS] Dispatch:', data.action, '->', data.target_agent);
          break;

        case 'subagent_spawn':
          addSubagent({
            subagent_id: data.subagent_id as string,
            subagent_type: data.subagent_type as string,
            description: data.description as string,
            is_active: true,
          });
          break;

        case 'subagent_complete':
          completeSubagent(data.subagent_id as string);
          break;

        case 'tool_start':
          setCurrentTool({
            tool_name: data.tool_name as string,
            tool_use_id: data.tool_use_id as string,
            agent_id: data.agent_id as string,
            timestamp: data.timestamp,
          });
          break;

        case 'tool_complete':
          setCurrentTool(null);
          break;

        case 'artifacts_ready':
          // Artifacts are ready for download
          setArtifacts({
            artifacts: data.artifacts as Artifact[],
            total_count: data.total_count as number,
            primary_report: data.primary_report as Artifact | null,
          });
          console.log('[WS] Artifacts ready:', data.total_count, 'files');
          break;

        case 'message_complete':
        case 'completed':
          if (messageIdRef.current) {
            setMessageStreaming(messageIdRef.current, false);
          }
          setProcessing(false);
          setStatus('completed');
          break;

        case 'error':
          setError(data.message as string || 'An error occurred');
          setProcessing(false);
          setStatus('error');
          if (messageIdRef.current) {
            setMessageStreaming(messageIdRef.current, false);
          }
          break;

        case 'pong':
          // Keepalive response
          break;

        case 'cancelled':
          setProcessing(false);
          setStatus('idle');
          if (messageIdRef.current) {
            setMessageStreaming(messageIdRef.current, false);
          }
          break;
      }
    } catch (err) {
      console.error('[WS] Error parsing message:', err);
    }
  }, [appendToMessage, setMessageStreaming, setProcessing, setError, addSubagent, completeSubagent, setCurrentTool, setStatus, addThinkingStep, addDispatchAction, setArtifacts]);

  const connect = useCallback((sessionId: string, assistantMessageId: string) => {
    // Close existing connection if different session
    if (wsRef.current && sessionIdRef.current !== sessionId) {
      wsRef.current.close();
      wsRef.current = null;
    }

    messageIdRef.current = assistantMessageId;
    sessionIdRef.current = sessionId;
    setSessionId(sessionId);

    // Create new WebSocket connection if needed
    if (!wsRef.current || wsRef.current.readyState === WebSocket.CLOSED) {
      const url = `${WS_BASE}/ws/${sessionId}`;
      console.log('[WS] Connecting to:', url);

      const ws = new WebSocket(url);
      wsRef.current = ws;

      ws.onopen = () => {
        console.log('[WS] Connected to session:', sessionId);
        setStatus('connected');
      };

      ws.onmessage = handleMessage;

      ws.onerror = (error) => {
        console.error('[WS] Error:', error);
        setError('WebSocket connection error');
      };

      ws.onclose = (event) => {
        console.log('[WS] Disconnected:', event.code, event.reason);
        if (event.code !== 1000) {
          // Abnormal close, try to reconnect
          setStatus('disconnected');
        }
      };
    }

    return wsRef.current;
  }, [handleMessage, setSessionId, setStatus, setError]);

  const sendMessage = useCallback((message: string) => {
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({
        type: 'message',
        message: message
      }));
      return true;
    }
    return false;
  }, []);

  const cancelTask = useCallback(() => {
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({
        type: 'cancel'
      }));
    }
  }, []);

  const disconnect = useCallback(() => {
    if (reconnectTimeoutRef.current) {
      clearTimeout(reconnectTimeoutRef.current);
      reconnectTimeoutRef.current = null;
    }
    if (wsRef.current) {
      wsRef.current.close(1000, 'User disconnect');
      wsRef.current = null;
    }
    sessionIdRef.current = null;
    messageIdRef.current = null;
  }, []);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      disconnect();
    };
  }, [disconnect]);

  return {
    connect,
    disconnect,
    sendMessage,
    cancelTask,
    isConnected: wsRef.current?.readyState === WebSocket.OPEN
  };
}
