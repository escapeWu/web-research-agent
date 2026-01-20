import { useCallback } from 'react';
import { useChatStore } from '../stores/chatStore';
import { useAgentStore } from '../stores/agentStore';
import { useWebSocket } from './useWebSocket';

export function useChat() {
  const {
    messages,
    isProcessing,
    error,
    sessionId,
    addMessage,
    setProcessing,
    setError,
  } = useChatStore();

  const { reset: resetAgent } = useAgentStore();
  const { connect, sendMessage: wsSendMessage } = useWebSocket();

  const send = useCallback(async (message: string) => {
    if (!message.trim() || isProcessing) return;

    // Reset agent state for new conversation turn
    resetAgent();
    setError(null);

    // Add user message
    addMessage({
      role: 'user',
      content: message,
    });

    // Add placeholder for assistant response
    const assistantMessageId = addMessage({
      role: 'assistant',
      content: '',
      isStreaming: true,
    });

    setProcessing(true);

    try {
      // Generate session ID if not exists
      const currentSessionId = sessionId || crypto.randomUUID();

      // Connect to WebSocket (this also sets the session ID in store)
      const ws = connect(currentSessionId, assistantMessageId);

      // Wait for connection to open, then send message
      if (ws) {
        const waitForOpen = () => new Promise<void>((resolve, reject) => {
          if (ws.readyState === WebSocket.OPEN) {
            resolve();
            return;
          }

          const onOpen = () => {
            ws.removeEventListener('open', onOpen);
            ws.removeEventListener('error', onError);
            resolve();
          };

          const onError = () => {
            ws.removeEventListener('open', onOpen);
            ws.removeEventListener('error', onError);
            reject(new Error('Failed to connect'));
          };

          ws.addEventListener('open', onOpen);
          ws.addEventListener('error', onError);

          // Timeout after 10 seconds
          setTimeout(() => {
            ws.removeEventListener('open', onOpen);
            ws.removeEventListener('error', onError);
            reject(new Error('Connection timeout'));
          }, 10000);
        });

        await waitForOpen();

        // Send the message
        ws.send(JSON.stringify({
          type: 'message',
          message: message
        }));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to send message');
      setProcessing(false);
    }
  }, [isProcessing, sessionId, addMessage, setProcessing, setError, connect, resetAgent]);

  return {
    messages,
    isProcessing,
    error,
    send,
  };
}
