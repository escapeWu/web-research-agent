import { useState, useCallback, KeyboardEvent, useEffect, useRef } from 'react';
import { Send, Loader2 } from 'lucide-react';
import { CommandSelector } from '../Command/CommandSelector';
import { getCommands, CommandInfo } from '../../services/api';

interface InputAreaProps {
  onSend: (message: string) => void;
  isProcessing: boolean;
}

export function InputArea({ onSend, isProcessing }: InputAreaProps) {
  const [input, setInput] = useState('');
  const [showCommands, setShowCommands] = useState(false);
  const [commands, setCommands] = useState<CommandInfo[]>([]);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  // Load commands on mount
  useEffect(() => {
    getCommands().then(setCommands).catch(console.error);
  }, []);

  // Show command selector when typing /
  useEffect(() => {
    if (input === '/') {
      setShowCommands(true);
    } else if (!input.startsWith('/')) {
      setShowCommands(false);
    }
  }, [input]);

  const handleSubmit = useCallback(() => {
    if (!input.trim() || isProcessing) return;
    onSend(input.trim());
    setInput('');
    setShowCommands(false);
  }, [input, isProcessing, onSend]);

  const handleKeyDown = useCallback(
    (e: KeyboardEvent<HTMLTextAreaElement>) => {
      if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        handleSubmit();
      } else if (e.key === 'Escape') {
        setShowCommands(false);
      }
    },
    [handleSubmit]
  );

  const handleCommandSelect = useCallback((command: CommandInfo) => {
    setInput(`/${command.name} `);
    setShowCommands(false);
    textareaRef.current?.focus();
  }, []);

  // Auto-resize textarea
  useEffect(() => {
    const textarea = textareaRef.current;
    if (textarea) {
      textarea.style.height = 'auto';
      textarea.style.height = `${Math.min(textarea.scrollHeight, 200)}px`;
    }
  }, [input]);

  return (
    <div className="relative">
      {/* Command selector dropdown */}
      {showCommands && commands.length > 0 && (
        <CommandSelector
          commands={commands}
          onSelect={handleCommandSelect}
          onClose={() => setShowCommands(false)}
        />
      )}

      <div className="flex items-end gap-2">
        <div className="flex-1 relative">
          <textarea
            ref={textareaRef}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Ask me to research any topic... (Press Enter to send)"
            disabled={isProcessing}
            rows={1}
            className="w-full resize-none bg-dark-surface border border-dark-border rounded-xl px-4 py-3 text-dark-text placeholder-dark-muted focus:outline-none focus:border-primary-500 transition-colors disabled:opacity-50"
          />
        </div>

        <button
          onClick={handleSubmit}
          disabled={!input.trim() || isProcessing}
          className="flex-shrink-0 w-12 h-12 rounded-xl bg-primary-600 hover:bg-primary-500 disabled:bg-dark-surface disabled:text-dark-muted text-white flex items-center justify-center transition-colors"
        >
          {isProcessing ? (
            <Loader2 size={20} className="animate-spin" />
          ) : (
            <Send size={20} />
          )}
        </button>
      </div>

      <p className="text-xs text-dark-muted mt-2 text-center">
        Type <code className="bg-dark-surface px-1 rounded">/</code> for commands • Shift+Enter for new line
      </p>
    </div>
  );
}
