# Backend Specification

## Domain: Backend API & Agent System

### Overview
FastAPI backend providing REST/WebSocket APIs and Claude Agent SDK integration for multi-agent research coordination.

---

## Module: API Layer

### Requirement: WebSocket Real-time Streaming
The system SHALL provide WebSocket endpoints for real-time bidirectional communication.

#### Scenario: Client Connection
GIVEN a client connects to `/api/ws/{session_id}`
WHEN the connection is established
THEN the server SHALL accept the connection and register it for the session

#### Scenario: Message Processing
GIVEN a connected client sends a message
WHEN the message type is "message"
THEN the server SHALL process the message via AgentManager and stream events back

---

## Module: Agent System

### Requirement: Lead Agent Coordination
The Lead Agent SHALL coordinate research tasks by spawning specialized subagents.

#### Scenario: Research Task Delegation
GIVEN a user requests research on a topic
WHEN the Lead Agent processes the request
THEN it SHALL break the request into subtopics and spawn Researcher subagents

### Requirement: Subagent Definitions
The system SHALL define three specialized subagents with appropriate tool access.

#### Scenario: Researcher Agent
GIVEN a research subtopic is delegated
WHEN the Researcher agent is spawned
THEN it SHALL have access to WebSearch and Write tools

#### Scenario: Data Analyst Agent
GIVEN research notes are available
WHEN the Data Analyst is spawned
THEN it SHALL have access to Glob, Read, Bash, and Write tools

#### Scenario: Report Writer Agent
GIVEN research and analysis are complete
WHEN the Report Writer is spawned
THEN it SHALL have access to Skill, Write, Glob, Read, and Bash tools

---

## Module: Hook System

### Requirement: Tool Call Tracking
The system SHALL track all tool calls with parent identification for subagent attribution.

#### Scenario: Pre-Tool Hook
GIVEN a subagent is about to execute a tool
WHEN the PreToolUse hook fires
THEN it SHALL record the tool call with parent_tool_use_id

#### Scenario: Post-Tool Hook
GIVEN a tool execution completes
WHEN the PostToolUse hook fires
THEN it SHALL emit completion events via WebSocket
