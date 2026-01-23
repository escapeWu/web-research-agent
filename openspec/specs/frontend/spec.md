# Frontend Specification

## Domain: React Web Application

### Overview
React/Vite frontend providing real-time chat interface for multi-agent research system.

---

## Module: State Management

### Requirement: Agent State Store
The application SHALL maintain global agent state using Zustand.

#### Scenario: WebSocket Message Handling
GIVEN a WebSocket event is received
WHEN the event contains agent state updates
THEN the store SHALL update the relevant state slices

#### Scenario: Subagent Tracking
GIVEN subagents are spawned during processing
WHEN spawn events are received
THEN the store SHALL track active subagents and their status

---

## Module: WebSocket Connection

### Requirement: Persistent Connection
The application SHALL maintain a persistent WebSocket connection per session.

#### Scenario: Connection Establishment
GIVEN the user opens the application
WHEN a session is created
THEN a WebSocket connection SHALL be established to `/api/ws/{session_id}`

#### Scenario: Reconnection Handling
GIVEN the WebSocket connection is lost
WHEN the application detects disconnection
THEN it SHALL attempt to reconnect with exponential backoff

---

## Module: Chat Interface

### Requirement: Real-time Message Display
The chat interface SHALL display messages and agent events in real-time.

#### Scenario: User Message
GIVEN the user enters a message
WHEN the send button is clicked
THEN the message SHALL be displayed and sent via WebSocket

#### Scenario: Agent Response Streaming
GIVEN an agent is generating a response
WHEN text_delta events are received
THEN the response SHALL be streamed character by character

#### Scenario: Subagent Activity Panel
GIVEN subagents are active
WHEN processing is ongoing
THEN a sidebar panel SHALL display active subagent status and tool calls
