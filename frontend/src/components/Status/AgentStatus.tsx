import { useAgentStore } from '../../stores/agentStore';
import { Activity, CheckCircle, Circle, Loader2 } from 'lucide-react';

export function AgentStatus() {
  const { status, currentTool, activeSubagents } = useAgentStore();

  const activeCount = activeSubagents.filter((s) => s.is_active).length;

  if (status === 'idle' && activeSubagents.length === 0) {
    return (
      <div className="flex items-center gap-2 text-dark-muted text-sm">
        <Circle size={8} className="fill-current" />
        <span>Ready</span>
      </div>
    );
  }

  return (
    <div className="flex items-center gap-4">
      {/* Current tool indicator */}
      {currentTool && (
        <div className="flex items-center gap-2 text-primary-400 text-sm animate-pulse">
          <Activity size={16} />
          <span className="font-mono">{currentTool.tool_name}</span>
          <span className="text-dark-muted text-xs">({currentTool.agent_id})</span>
        </div>
      )}

      {/* Active subagents count */}
      {activeCount > 0 && (
        <div className="flex items-center gap-2 text-sm">
          <Loader2 size={16} className="text-primary-400 animate-spin" />
          <span className="text-dark-muted">
            {activeCount} agent{activeCount !== 1 ? 's' : ''} active
          </span>
        </div>
      )}

      {/* Completed status */}
      {status === 'completed' && activeCount === 0 && (
        <div className="flex items-center gap-2 text-green-400 text-sm">
          <CheckCircle size={16} />
          <span>Complete</span>
        </div>
      )}
    </div>
  );
}
