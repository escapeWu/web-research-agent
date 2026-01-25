import React, { useEffect } from 'react';
import { useWorkflowStore } from '../../stores/workflowStore';

interface WorkflowSelectorProps {
  disabled?: boolean;
  onChange?: (workflowId: string) => void;
}

export const WorkflowSelector: React.FC<WorkflowSelectorProps> = ({
  disabled = false,
  onChange
}) => {
  const { workflowId, definitions, isLoading, setDefinitions, setLoading, setError } = useWorkflowStore();

  // Fetch available workflows on mount
  useEffect(() => {
    const fetchWorkflows = async () => {
      setLoading(true);
      try {
        const response = await fetch('/api/workflows');
        if (response.ok) {
          const data = await response.json();
          setDefinitions(data);
        } else {
          // Use default workflow if API fails
          setDefinitions([{
            id: 'research_v1',
            name: 'Research Workflow',
            description: 'Multi-stage research workflow',
            version: '1.0.0',
            stage_count: 3,
            agent_types: ['researcher', 'data-analyst', 'report-writer']
          }]);
        }
      } catch (err) {
        console.error('Failed to fetch workflows:', err);
        setError('Failed to load workflows');
        // Use default
        setDefinitions([{
          id: 'research_v1',
          name: 'Research Workflow',
          description: 'Multi-stage research workflow',
          version: '1.0.0',
          stage_count: 3,
          agent_types: ['researcher', 'data-analyst', 'report-writer']
        }]);
      } finally {
        setLoading(false);
      }
    };

    if (Object.keys(definitions).length === 0) {
      fetchWorkflows();
    }
  }, [definitions, setDefinitions, setLoading, setError]);

  const handleChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
    const newWorkflowId = e.target.value;
    if (onChange) {
      onChange(newWorkflowId);
    }
  };

  const workflowList = Object.values(definitions);

  return (
    <div className="flex items-center space-x-2">
      <label className="text-sm text-slate-400">Workflow:</label>
      <select
        value={workflowId || ''}
        disabled={disabled || isLoading}
        onChange={handleChange}
        className="bg-slate-800 border border-slate-700 rounded px-3 py-1.5 text-sm text-white
                   focus:ring-2 focus:ring-blue-500 focus:border-transparent
                   disabled:opacity-50 disabled:cursor-not-allowed
                   min-w-[180px]"
      >
        {!workflowId && (
          <option value="" disabled>Select Workflow...</option>
        )}
        {workflowList.map(workflow => (
          <option key={workflow.id} value={workflow.id}>
            {workflow.name}
          </option>
        ))}
      </select>
      {isLoading && (
        <svg className="animate-spin h-4 w-4 text-slate-400" fill="none" viewBox="0 0 24 24">
          <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
          <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
        </svg>
      )}
    </div>
  );
};

export default WorkflowSelector;
