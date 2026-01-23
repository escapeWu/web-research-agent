import React, { useState, useEffect } from 'react';
import { AgentConfig, AgentConfigCreate, AgentConfigUpdate } from '../../stores/configStore';
import { useAgentMutation } from '../../hooks/useConfig';

const AVAILABLE_TOOLS = ['WebSearch', 'Write', 'Read', 'Glob', 'Bash', 'Skill', 'Task'];
const AVAILABLE_MODELS = ['haiku', 'sonnet', 'opus'] as const;

interface AgentFormProps {
  agent?: AgentConfig | null;
  onSave: () => void;
  onCancel: () => void;
}

export const AgentForm: React.FC<AgentFormProps> = ({ agent, onSave, onCancel }) => {
  const { create, update, isLoading } = useAgentMutation();
  const isEdit = !!agent;

  const [formData, setFormData] = useState<AgentConfigCreate>({
    name: '',
    description: '',
    tools: [],
    model: 'haiku',
  });

  const [errors, setErrors] = useState<Record<string, string>>({});

  useEffect(() => {
    if (agent) {
      setFormData({
        name: agent.name,
        description: agent.description,
        tools: agent.tools,
        model: agent.model,
        prompt_template_id: agent.prompt_template_id,
      });
    }
  }, [agent]);

  const validate = (): boolean => {
    const newErrors: Record<string, string> = {};

    if (!formData.name || formData.name.length < 3) {
      newErrors.name = 'Name must be at least 3 characters';
    } else if (!/^[a-zA-Z0-9-]+$/.test(formData.name)) {
      newErrors.name = 'Name can only contain alphanumeric characters and hyphens';
    }

    if (!formData.description || formData.description.length < 10) {
      newErrors.description = 'Description must be at least 10 characters';
    }

    if (formData.tools.length === 0) {
      newErrors.tools = 'At least one tool must be selected';
    }

    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!validate()) return;

    let success = false;
    if (isEdit && agent) {
      const updateData: AgentConfigUpdate = {
        name: formData.name,
        description: formData.description,
        tools: formData.tools,
        model: formData.model,
      };
      const result = await update(agent.id, updateData);
      success = !!result;
    } else {
      const result = await create(formData);
      success = !!result;
    }

    if (success) {
      onSave();
    }
  };

  const handleToolToggle = (tool: string) => {
    setFormData((prev) => ({
      ...prev,
      tools: prev.tools.includes(tool)
        ? prev.tools.filter((t) => t !== tool)
        : [...prev.tools, tool],
    }));
  };

  return (
    <form onSubmit={handleSubmit} className="p-6 space-y-6">
      <h2 className="text-xl font-semibold">
        {isEdit ? 'Edit Agent' : 'Create Agent'}
      </h2>

      <div>
        <label className="block text-sm font-medium text-gray-700 mb-1">
          Name *
        </label>
        <input
          type="text"
          value={formData.name}
          onChange={(e) => setFormData((prev) => ({ ...prev, name: e.target.value }))}
          disabled={isEdit}
          className={`w-full px-3 py-2 border rounded-md ${
            errors.name ? 'border-red-500' : 'border-gray-300'
          } ${isEdit ? 'bg-gray-100' : ''}`}
          placeholder="e.g., researcher, data-analyst"
        />
        {errors.name && <p className="mt-1 text-sm text-red-500">{errors.name}</p>}
      </div>

      <div>
        <label className="block text-sm font-medium text-gray-700 mb-1">
          Description *
        </label>
        <textarea
          value={formData.description}
          onChange={(e) => setFormData((prev) => ({ ...prev, description: e.target.value }))}
          rows={3}
          className={`w-full px-3 py-2 border rounded-md ${
            errors.description ? 'border-red-500' : 'border-gray-300'
          }`}
          placeholder="Describe what this agent does..."
        />
        {errors.description && <p className="mt-1 text-sm text-red-500">{errors.description}</p>}
      </div>

      <div>
        <label className="block text-sm font-medium text-gray-700 mb-1">
          Model *
        </label>
        <select
          value={formData.model}
          onChange={(e) => setFormData((prev) => ({ ...prev, model: e.target.value as typeof AVAILABLE_MODELS[number] }))}
          className="w-full px-3 py-2 border border-gray-300 rounded-md"
        >
          {AVAILABLE_MODELS.map((model) => (
            <option key={model} value={model}>
              {model.charAt(0).toUpperCase() + model.slice(1)}
            </option>
          ))}
        </select>
      </div>

      <div>
        <label className="block text-sm font-medium text-gray-700 mb-2">
          Tools *
        </label>
        <div className="flex flex-wrap gap-2">
          {AVAILABLE_TOOLS.map((tool) => (
            <button
              key={tool}
              type="button"
              onClick={() => handleToolToggle(tool)}
              className={`px-3 py-1 text-sm rounded-full border transition-colors ${
                formData.tools.includes(tool)
                  ? 'bg-blue-500 text-white border-blue-500'
                  : 'bg-white text-gray-700 border-gray-300 hover:border-blue-300'
              }`}
            >
              {tool}
            </button>
          ))}
        </div>
        {errors.tools && <p className="mt-1 text-sm text-red-500">{errors.tools}</p>}
      </div>

      <div className="flex gap-3 pt-4 border-t">
        <button
          type="button"
          onClick={onCancel}
          className="flex-1 px-4 py-2 border border-gray-300 rounded-md hover:bg-gray-50"
        >
          Cancel
        </button>
        <button
          type="submit"
          disabled={isLoading}
          className="flex-1 px-4 py-2 bg-blue-500 text-white rounded-md hover:bg-blue-600 disabled:opacity-50"
        >
          {isLoading ? 'Saving...' : isEdit ? 'Update' : 'Create'}
        </button>
      </div>
    </form>
  );
};

export default AgentForm;
