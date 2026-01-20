import { useState, useCallback, KeyboardEvent, useEffect } from 'react';
import { CommandInfo } from '../../services/api';
import { Search, Terminal } from 'lucide-react';

interface CommandSelectorProps {
  commands: CommandInfo[];
  onSelect: (command: CommandInfo) => void;
  onClose: () => void;
}

export function CommandSelector({ commands, onSelect, onClose }: CommandSelectorProps) {
  const [selectedIndex, setSelectedIndex] = useState(0);
  const [filter, setFilter] = useState('');

  const filteredCommands = commands.filter((cmd) =>
    cmd.name.toLowerCase().includes(filter.toLowerCase()) ||
    cmd.description.toLowerCase().includes(filter.toLowerCase())
  );

  // Reset selection when filter changes
  useEffect(() => {
    setSelectedIndex(0);
  }, [filter]);

  const handleKeyDown = useCallback(
    (e: KeyboardEvent) => {
      switch (e.key) {
        case 'ArrowDown':
          e.preventDefault();
          setSelectedIndex((i) => Math.min(i + 1, filteredCommands.length - 1));
          break;
        case 'ArrowUp':
          e.preventDefault();
          setSelectedIndex((i) => Math.max(i - 1, 0));
          break;
        case 'Enter':
          e.preventDefault();
          if (filteredCommands[selectedIndex]) {
            onSelect(filteredCommands[selectedIndex]);
          }
          break;
        case 'Escape':
          e.preventDefault();
          onClose();
          break;
      }
    },
    [filteredCommands, selectedIndex, onSelect, onClose]
  );

  return (
    <div
      className="absolute bottom-full left-0 right-0 mb-2 bg-dark-surface border border-dark-border rounded-xl shadow-xl overflow-hidden z-10"
      onKeyDown={handleKeyDown}
    >
      {/* Search header */}
      <div className="flex items-center gap-2 px-3 py-2 border-b border-dark-border">
        <Search size={16} className="text-dark-muted" />
        <input
          type="text"
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
          placeholder="Search commands..."
          autoFocus
          className="flex-1 bg-transparent text-dark-text placeholder-dark-muted focus:outline-none text-sm"
        />
      </div>

      {/* Command list */}
      <div className="max-h-64 overflow-y-auto">
        {filteredCommands.length === 0 ? (
          <div className="px-4 py-3 text-dark-muted text-sm">
            No commands found
          </div>
        ) : (
          filteredCommands.map((command, index) => (
            <button
              key={command.name}
              onClick={() => onSelect(command)}
              className={`w-full text-left px-4 py-3 flex items-start gap-3 transition-colors ${
                index === selectedIndex
                  ? 'bg-primary-600/20'
                  : 'hover:bg-dark-border/30'
              }`}
            >
              <Terminal size={18} className="text-primary-400 mt-0.5 flex-shrink-0" />
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-mono text-primary-400">/{command.name}</span>
                </div>
                <p className="text-sm text-dark-muted mt-0.5">{command.description}</p>
                <p className="text-xs text-dark-muted/70 mt-1 font-mono">
                  {command.usage}
                </p>
              </div>
            </button>
          ))
        )}
      </div>

      {/* Footer hint */}
      <div className="px-3 py-2 border-t border-dark-border text-xs text-dark-muted flex items-center gap-4">
        <span>↑↓ Navigate</span>
        <span>Enter Select</span>
        <span>Esc Close</span>
      </div>
    </div>
  );
}
