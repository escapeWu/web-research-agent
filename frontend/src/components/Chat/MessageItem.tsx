import { Message } from '../../stores/chatStore';
import { MarkdownRenderer } from './MarkdownRenderer';
import { User, Bot } from 'lucide-react';

interface MessageItemProps {
  message: Message;
}

export function MessageItem({ message }: MessageItemProps) {
  const isUser = message.role === 'user';

  return (
    <div className={`flex gap-3 animate-fade-in ${isUser ? 'justify-end' : 'justify-start'}`}>
      {!isUser && (
        <div className="flex-shrink-0 w-8 h-8 rounded-full bg-primary-600 flex items-center justify-center">
          <Bot size={18} />
        </div>
      )}

      <div
        className={`max-w-[80%] rounded-2xl px-4 py-3 ${
          isUser
            ? 'bg-primary-600 text-white'
            : 'bg-dark-surface border border-dark-border'
        }`}
      >
        {isUser ? (
          <p className="whitespace-pre-wrap">{message.content}</p>
        ) : (
          <div className={message.isStreaming ? 'cursor-blink' : ''}>
            {message.content ? (
              <MarkdownRenderer content={message.content} />
            ) : (
              <span className="text-dark-muted italic">Thinking...</span>
            )}
          </div>
        )}
      </div>

      {isUser && (
        <div className="flex-shrink-0 w-8 h-8 rounded-full bg-dark-surface border border-dark-border flex items-center justify-center">
          <User size={18} />
        </div>
      )}
    </div>
  );
}
