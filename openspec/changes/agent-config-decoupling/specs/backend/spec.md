# Backend Delta Specification

## ADDED Requirements

### Requirement: Database Configuration
The system SHALL provide SQLite database support for persistent configuration storage.

#### Scenario: Database Initialization
GIVEN the application starts
WHEN the lifespan handler initializes
THEN the system SHALL create/connect to SQLite database with WAL mode enabled

#### Scenario: Database Connection Pool
GIVEN multiple concurrent requests
WHEN database operations are performed
THEN the system SHALL use async SQLAlchemy with aiosqlite driver

---

### Requirement: Agent Configuration Model
The system SHALL store Agent configurations in a database table.

#### Scenario: AgentConfig Schema
GIVEN an Agent configuration is stored
WHEN the record is created
THEN it SHALL contain: id, name (unique), description, tools (JSON array), model, prompt_template_id, is_active, created_at, updated_at

#### Scenario: Default Agent Seeding
GIVEN a fresh database is initialized
WHEN no Agent configurations exist
THEN the system SHALL seed default agents (researcher, data-analyst, report-writer)

---

### Requirement: Prompt Template Model
The system SHALL store Prompt templates in a database table.

#### Scenario: PromptTemplate Schema
GIVEN a Prompt template is stored
WHEN the record is created
THEN it SHALL contain: id, name (unique), content (text), agent_type, version, is_active, created_at, updated_at

#### Scenario: Default Prompt Seeding
GIVEN a fresh database is initialized
WHEN no Prompt templates exist
THEN the system SHALL seed prompts from existing .txt files in backend/agent/prompts/

---

### Requirement: Configuration Repository
The system SHALL provide a repository layer for configuration CRUD operations.

#### Scenario: Get All Agent Configs
GIVEN the repository is queried
WHEN get_all_agents() is called
THEN it SHALL return all active AgentConfig records

#### Scenario: Get Agent by Name
GIVEN an agent name is provided
WHEN get_agent_by_name(name) is called
THEN it SHALL return the matching AgentConfig or None

#### Scenario: Create Agent Config
GIVEN valid agent data is provided
WHEN create_agent(data) is called
THEN it SHALL insert a new AgentConfig and return the created record

#### Scenario: Update Agent Config
GIVEN an existing agent id and update data
WHEN update_agent(id, data) is called
THEN it SHALL update the record and return the updated AgentConfig

#### Scenario: Delete Agent Config
GIVEN an existing agent id
WHEN delete_agent(id) is called
THEN it SHALL soft-delete (is_active=False) the AgentConfig

---

### Requirement: Configuration API Endpoints
The system SHALL expose REST endpoints for Agent configuration management.

#### Scenario: List Agents Endpoint
GIVEN a GET request to /api/config/agents
WHEN the endpoint is called
THEN it SHALL return a JSON array of all agent configurations

#### Scenario: Get Agent Endpoint
GIVEN a GET request to /api/config/agents/{name}
WHEN the agent exists
THEN it SHALL return the agent configuration JSON

#### Scenario: Create Agent Endpoint
GIVEN a POST request to /api/config/agents with valid body
WHEN the request is processed
THEN it SHALL create the agent and return 201 with the created configuration

#### Scenario: Update Agent Endpoint
GIVEN a PUT request to /api/config/agents/{id} with valid body
WHEN the agent exists
THEN it SHALL update and return the updated configuration

#### Scenario: Delete Agent Endpoint
GIVEN a DELETE request to /api/config/agents/{id}
WHEN the agent exists
THEN it SHALL soft-delete and return 204

#### Scenario: Refresh Configuration Endpoint
GIVEN a POST request to /api/config/refresh
WHEN called
THEN it SHALL reload AgentManager configurations from database

---

## MODIFIED Requirements

### Requirement: AgentManager Configuration Loading
The AgentManager SHALL load Agent definitions from database instead of hardcoded values.

#### Scenario: Dynamic Agent Definition Loading
GIVEN the AgentManager initializes
WHEN _create_agent_definitions() is called
THEN it SHALL query the database for active AgentConfigs and build AgentDefinition objects

#### Scenario: Configuration Refresh
GIVEN the refresh endpoint is called
WHEN reload_configs() is invoked
THEN the AgentManager SHALL reload all agent definitions from database

#### Scenario: Fallback to Defaults
GIVEN the database query fails or returns empty
WHEN loading agent definitions
THEN the AgentManager SHALL use hardcoded default definitions as fallback

---

### Requirement: Prompt Loading
The AgentManager SHALL load prompts from database with file fallback.

#### Scenario: Database Prompt Loading
GIVEN an agent configuration references a prompt_template_id
WHEN the prompt is loaded
THEN it SHALL query the PromptTemplate table for the content

#### Scenario: File Fallback
GIVEN no database prompt exists for an agent
WHEN the prompt is loaded
THEN it SHALL fall back to loading from backend/agent/prompts/{agent_type}.txt
