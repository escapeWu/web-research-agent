import React from 'react';
import { useWorkflowStore } from '../../stores/workflowStore';
import { WorkflowSelector } from './WorkflowSelector';

interface WorkflowHeaderProps {
  onSwitchWorkflow?: () => void;
}

export const WorkflowHeader: React.FC<WorkflowHeaderProps> = ({ onSwitchWorkflow }) => {
  const { workflowName, isExecuting, workflowId } = useWorkflowStore();

  return (
    <div className="bg-slate-900 border-b border-slate-700 px-6 py-4 flex items-center justify-between">
      <div className="flex flex-col">
        <h2 className="text-xl font-semibold text-white">
          {workflowName || 'Research Agent'}
        </h2>
        <div className="flex items-center space-x-2 mt-1">
          <span className={`w-2 h-2 rounded-full ${isExecuting ? 'bg-green-500 animate-pulse' : 'bg-slate-500'}`} />
          <span className="text-xs text-slate-400">
            {isExecuting ? 'Workflow Active' : 'Ready'}
          </span>
          {workflowId && (
            <span className="text-xs text-slate-600">
              ({workflowId})
            </span>
          )}
        </div>
      </div>

      <div className="flex items-center gap-4">
        <WorkflowSelector disabled={isExecuting} />

        {isExecuting && onSwitchWorkflow && (
          <button
            onClick={onSwitchWorkflow}
            className="flex items-center gap-1.5 px-3 py-1.5 text-sm text-slate-400
                     hover:text-white hover:bg-slate-700 rounded-lg transition-colors"
          >
            <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
                d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
            </svg>
            Switch
          </button>
        )}
      </div>
    </div>
  );
};

export default WorkflowHeader;
