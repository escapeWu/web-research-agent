import React from 'react';
import { useWorkflowStore, WorkflowStage } from '../../stores/workflowStore';

interface StageIconProps {
  status: WorkflowStage['status'];
}

const StageIcon: React.FC<StageIconProps> = ({ status }) => {
  switch (status) {
    case 'completed':
      return (
        <div className="w-6 h-6 rounded-full bg-emerald-500 flex items-center justify-center">
          <svg className="w-4 h-4 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
          </svg>
        </div>
      );
    case 'active':
      return (
        <span className="relative flex h-6 w-6">
          <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-blue-400 opacity-75"></span>
          <span className="relative inline-flex rounded-full h-6 w-6 bg-blue-500"></span>
        </span>
      );
    case 'error':
      return (
        <div className="w-6 h-6 rounded-full bg-rose-500 flex items-center justify-center">
          <svg className="w-4 h-4 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
          </svg>
        </div>
      );
    case 'skipped':
      return (
        <div className="w-6 h-6 rounded-full bg-slate-500 flex items-center justify-center">
          <svg className="w-4 h-4 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 5l7 7-7 7M5 5l7 7-7 7" />
          </svg>
        </div>
      );
    default:
      return <div className="w-6 h-6 rounded-full border-2 border-slate-600 bg-slate-800" />;
  }
};

export const StageStepper: React.FC = () => {
  const { stages } = useWorkflowStore();

  if (stages.length === 0) return null;

  return (
    <div className="w-full py-4 bg-slate-900 border-b border-slate-700">
      <div className="max-w-4xl mx-auto px-4">
        <div className="flex items-center justify-between relative">
          {/* Progress Bar Background */}
          <div className="absolute left-0 top-1/2 -translate-y-1/2 w-full h-1 bg-slate-800 -z-10" />

          {/* Progress Bar Fill */}
          {stages.length > 1 && (
            <div
              className="absolute left-0 top-1/2 -translate-y-1/2 h-1 bg-emerald-500 -z-10 transition-all duration-500"
              style={{
                width: `${(stages.filter(s => s.status === 'completed').length / (stages.length - 1)) * 100}%`
              }}
            />
          )}

          {stages.map((stage) => (
            <div key={stage.id} className="flex flex-col items-center bg-slate-900 px-2 z-10">
              <StageIcon status={stage.status} />
              <span className={`text-xs mt-2 font-medium whitespace-nowrap ${
                stage.status === 'active' ? 'text-blue-400' :
                stage.status === 'completed' ? 'text-emerald-400' :
                stage.status === 'error' ? 'text-rose-400' :
                'text-slate-500'
              }`}>
                {stage.name}
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};

export default StageStepper;
