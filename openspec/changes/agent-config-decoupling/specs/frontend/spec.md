# Frontend Delta Specification

## ADDED Requirements

### Requirement: Configuration State Management
The application SHALL maintain global configuration state using Zustand.

#### Scenario: Config Store Initialization
GIVEN the application loads
WHEN the config store initializes
THEN it SHALL fetch agent configurations from /api/config/agents

#### Scenario: Agent Config State
GIVEN agent configurations are fetched
WHEN the store updates
THEN it SHALL store agents array, loading state, and error state

#### Scenario: Config Mutation Actions
GIVEN the store is initialized
WHEN mutation actions are available
THEN it SHALL provide createAgent, updateAgent, deleteAgent, refreshConfigs actions

---

### Requirement: Configuration API Hooks
The application SHALL provide React hooks for configuration API operations.

#### Scenario: useAgents Hook
GIVEN a component needs agent list
WHEN useAgents() is called
THEN it SHALL return { agents, isLoading, error, refetch }

#### Scenario: useAgentMutation Hook
GIVEN a component needs to mutate agents
WHEN useAgentMutation() is called
THEN it SHALL return { create, update, remove, isLoading }

---

### Requirement: Agent List Component
The application SHALL display a list of configured agents.

#### Scenario: Agent List Display
GIVEN agent configurations exist
WHEN the AgentList component renders
THEN it SHALL display each agent with name, description, model, and tool count

#### Scenario: Agent Actions
GIVEN an agent is displayed
WHEN action buttons are available
THEN it SHALL show Edit and Delete buttons for each agent

#### Scenario: Add Agent Button
GIVEN the agent list is displayed
WHEN the Add button is clicked
THEN it SHALL open the AgentForm in create mode

---

### Requirement: Agent Form Component
The application SHALL provide a form for creating/editing agents.

#### Scenario: Form Fields
GIVEN the AgentForm is rendered
WHEN in create or edit mode
THEN it SHALL display fields: name, description, model (select), tools (multi-select), prompt (textarea)

#### Scenario: Tool Selection
GIVEN the tools field is focused
WHEN options are displayed
THEN it SHALL show available tools: WebSearch, Write, Read, Glob, Bash, Skill, Task

#### Scenario: Model Selection
GIVEN the model field is focused
WHEN options are displayed
THEN it SHALL show available models: haiku, sonnet, opus

#### Scenario: Form Validation
GIVEN required fields are empty
WHEN submit is attempted
THEN it SHALL display validation errors and prevent submission

#### Scenario: Form Submission
GIVEN valid data is entered
WHEN the form is submitted
THEN it SHALL call the appropriate API (create or update) and refresh the list

---

### Requirement: Prompt Editor Component
The application SHALL provide a rich text editor for prompt templates.

#### Scenario: Prompt Editor Display
GIVEN the PromptEditor is rendered
WHEN an agent is selected
THEN it SHALL display the agent's prompt content in an editable textarea

#### Scenario: Prompt Variables
GIVEN the prompt editor is active
WHEN variable insertion is available
THEN it SHALL provide buttons to insert common variables: {topic}, {output_dir}, {agent_name}

#### Scenario: Prompt Save
GIVEN the prompt is modified
WHEN Save is clicked
THEN it SHALL update the prompt via API and show success notification

---

### Requirement: Configuration Page
The application SHALL provide a dedicated configuration page.

#### Scenario: Page Navigation
GIVEN the application header
WHEN a Settings/Config link is available
THEN it SHALL navigate to the configuration page

#### Scenario: Page Layout
GIVEN the configuration page is displayed
WHEN the layout renders
THEN it SHALL show AgentList on the left and selected agent details/form on the right

#### Scenario: Refresh Button
GIVEN the configuration page is displayed
WHEN the Refresh button is clicked
THEN it SHALL call /api/config/refresh and reload the agent list
