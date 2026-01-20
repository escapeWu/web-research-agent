import { useAgentStore, Subagent } from '../../stores/agentStore';
import { Search, BarChart3, FileText, CheckCircle, Loader2, Bot, Terminal, Compass, Brain } from 'lucide-react';

// Support more subagent types with proper icons
const SUBAGENT_ICONS: Record<string, React.ReactNode> = {
  'researcher': <Search size={16} />,
  'data-analyst': <BarChart3 size={16} />,
  'report-writer': <FileText size={16} />,
  'general-purpose': <Compass size={16} />,
  'bash': <Terminal size={16} />,
  'plan': <Brain size={16} />,
  'explorer': <Compass size={16} />,
};

// Colors for different agent types
const SUBAGENT_COLORS: Record<string, string> = {
  'researcher': 'bg-blue-500/20 border-blue-500/50 text-blue-400',
  'data-analyst': 'bg-purple-500/20 border-purple-500/50 text-purple-400',
  'report-writer': 'bg-green-500/20 border-green-500/50 text-green-400',
  'general-purpose': 'bg-amber-500/20 border-amber-500/50 text-amber-400',
  'bash': 'bg-gray-500/20 border-gray-500/50 text-gray-400',
  'plan': 'bg-cyan-500/20 border-cyan-500/50 text-cyan-400',
  'explorer': 'bg-orange-500/20 border-orange-500/50 text-orange-400',
};

interface SubagentCardProps {
  subagent: Subagent;
}

function SubagentCard({ subagent }: SubagentCardProps) {
  // Normalize the type for lookup
  const normalizedType = subagent.subagent_type.toLowerCase();

  const icon = SUBAGENT_ICONS[normalizedType] || <Bot size={16} />;
  const colorClass = SUBAGENT_COLORS[normalizedType] || 'bg-dark-surface border-dark-border text-dark-text';

  return (
    <div
      className={`p-3 rounded-lg border ${colorClass} animate-fade-in`}
    >
      <div className="flex items-center justify-between mb-1">
        <div className="flex items-center gap-2">
          {icon}
          <span className="font-mono text-sm font-medium">
            {subagent.subagent_id}
          </span>
        </div>
        {subagent.is_active ? (
          <Loader2 size={14} className="animate-spin opacity-70" />
        ) : (
          <CheckCircle size={14} className="text-green-400" />
        )}
      </div>
      <p className="text-xs opacity-80 line-clamp-2">{subagent.description}</p>
    </div>
  );
}

export function SubagentPanel() {
  const { activeSubagents, currentTool } = useAgentStore();

  if (activeSubagents.length === 0) {
    return null;
  }

  const activeCount = activeSubagents.filter((s) => s.is_active).length;
  const completedCount = activeSubagents.filter((s) => !s.is_active).length;

  return (
    <div className="w-72 border-l border-dark-border bg-dark-bg/50 p-4 overflow-y-auto">
      <div className="mb-4">
        <h3 className="text-sm font-semibold text-dark-text mb-1">Subagents</h3>
        <p className="text-xs text-dark-muted">
          {activeCount} active, {completedCount} completed
        </p>
      </div>

      {/* Current tool */}
      {currentTool && (
        <div className="mb-4 p-3 bg-primary-600/10 border border-primary-600/30 rounded-lg">
          <div className="flex items-center gap-2 text-primary-400 text-sm">
            <Loader2 size={14} className="animate-spin" />
            <span className="font-mono">{currentTool.tool_name}</span>
          </div>
          <p className="text-xs text-dark-muted mt-1">
            {currentTool.agent_id}
          </p>
        </div>
      )}

      {/* Subagent cards */}
      <div className="space-y-2">
        {activeSubagents.map((subagent) => (
          <SubagentCard key={subagent.subagent_id} subagent={subagent} />
        ))}
      </div>
    </div>
  );
}
