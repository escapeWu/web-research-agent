import { useRef, useEffect } from 'react';
import { useChat } from '../../hooks/useChat';
import { MessageList } from './MessageList';
import { InputArea } from './InputArea';
import { SubagentPanel } from '../Status/SubagentCard';
import { ArtifactsPanel } from '../Status/ArtifactsPanel';

export function ChatContainer() {
  const { messages, isProcessing, error, send } = useChat();
  const messagesEndRef = useRef<HTMLDivElement>(null);

  // Auto-scroll to bottom when new messages arrive
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  return (
    <div className="h-full flex">
      {/* Main chat area */}
      <div className="flex-1 flex flex-col max-w-4xl mx-auto w-full">
        {/* Messages */}
        <div className="flex-1 overflow-y-auto px-4 py-6">
          {messages.length === 0 ? (
            <div className="h-full flex items-center justify-center">
              <div className="text-center max-w-md">
                <div className="text-6xl mb-4">🔬</div>
                <h2 className="text-2xl font-bold text-dark-text mb-2">
                  Research Agent
                </h2>
                <p className="text-dark-muted mb-6">
                  Ask me to research any topic. I'll spawn multiple specialized agents
                  to gather information, analyze data, and create a comprehensive PDF report.
                </p>
                <div className="text-sm text-dark-muted">
                  <p className="mb-2">Try asking:</p>
                  <ul className="space-y-1 text-primary-400">
                    <li>"Research the latest developments in quantum computing"</li>
                    <li>"Research electric vehicle market trends in 2024"</li>
                    <li>"Research the impact of AI on healthcare"</li>
                  </ul>
                </div>
              </div>
            </div>
          ) : (
            <>
              <MessageList messages={messages} />
              <div ref={messagesEndRef} />
            </>
          )}
        </div>

        {/* Artifacts panel - shows after research completes */}
        <ArtifactsPanel />

        {/* Error display */}
        {error && (
          <div className="mx-4 mb-4 p-3 bg-red-900/30 border border-red-700 rounded-lg text-red-300">
            {error}
          </div>
        )}

        {/* Input area */}
        <div className="border-t border-dark-border p-4">
          <InputArea onSend={send} isProcessing={isProcessing} />
        </div>
      </div>

      {/* Subagent panel (right sidebar) */}
      <SubagentPanel />
    </div>
  );
}
