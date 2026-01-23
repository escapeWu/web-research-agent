import React, { useState } from 'react';
import { AgentConfig } from '../../stores/configStore';
import { AgentList } from './AgentList';
import { AgentForm } from './AgentForm';

export const ConfigPage: React.FC = () => {
  const [selectedAgent, setSelectedAgent] = useState<AgentConfig | null>(null);
  const [isCreating, setIsCreating] = useState(false);

  const handleSelect = (agent: AgentConfig) => {
    setSelectedAgent(agent);
    setIsCreating(false);
  };

  const handleAdd = () => {
    setSelectedAgent(null);
    setIsCreating(true);
  };

  const handleSave = () => {
    setSelectedAgent(null);
    setIsCreating(false);
  };

  const handleCancel = () => {
    setSelectedAgent(null);
    setIsCreating(false);
  };

  return (
    <div className="flex h-full">
      {/* Left Panel - Agent List */}
      <div className="w-1/3 border-r bg-white">
        <AgentList
          onSelect={handleSelect}
          onAdd={handleAdd}
          selectedId={selectedAgent?.id}
        />
      </div>

      {/* Right Panel - Details/Form */}
      <div className="flex-1 bg-gray-50">
        {isCreating ? (
          <AgentForm onSave={handleSave} onCancel={handleCancel} />
        ) : selectedAgent ? (
          <AgentForm agent={selectedAgent} onSave={handleSave} onCancel={handleCancel} />
        ) : (
          <div className="flex items-center justify-center h-full text-gray-500">
            <div className="text-center">
              <svg
                className="mx-auto h-12 w-12 text-gray-400"
                fill="none"
                viewBox="0 0 24 24"
                stroke="currentColor"
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth={1}
                  d="M9.75 17L9 20l-1 1h8l-1-1-.75-3M3 13h18M5 17h14a2 2 0 002-2V5a2 2 0 00-2-2H5a2 2 0 00-2 2v10a2 2 0 002 2z"
                />
              </svg>
              <p className="mt-2">Select an agent to view details</p>
              <p className="text-sm">or click "Add" to create a new one</p>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

export default ConfigPage;
