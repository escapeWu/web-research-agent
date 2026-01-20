/**
 * API client for communicating with the backend.
 */

const API_BASE = '/api';

export interface ChatResponse {
  session_id: string;
  status: string;
}

export interface CommandInfo {
  name: string;
  description: string;
  usage: string;
}

export interface SessionStatus {
  session_id: string;
  status: string;
  active_subagents: Array<{
    subagent_id: string;
    subagent_type: string;
    description: string;
    is_active: boolean;
  }>;
  current_tool: string | null;
  current_tool_agent: string | null;
  message_count: number;
}

/**
 * Send a chat message and get a session ID for streaming.
 */
export async function sendMessage(message: string, sessionId?: string): Promise<ChatResponse> {
  const response = await fetch(`${API_BASE}/chat/send`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      message,
      session_id: sessionId,
    }),
  });

  if (!response.ok) {
    throw new Error(`Failed to send message: ${response.statusText}`);
  }

  return response.json();
}

/**
 * Get the SSE stream URL for a session.
 */
export function getStreamUrl(sessionId: string): string {
  return `${API_BASE}/chat/stream/${sessionId}`;
}

/**
 * Get session status.
 */
export async function getSessionStatus(sessionId: string): Promise<SessionStatus> {
  const response = await fetch(`${API_BASE}/chat/session/${sessionId}`);

  if (!response.ok) {
    throw new Error(`Failed to get session status: ${response.statusText}`);
  }

  return response.json();
}

/**
 * Cancel a running session.
 */
export async function cancelSession(sessionId: string): Promise<void> {
  const response = await fetch(`${API_BASE}/chat/session/${sessionId}/cancel`, {
    method: 'POST',
  });

  if (!response.ok) {
    throw new Error(`Failed to cancel session: ${response.statusText}`);
  }
}

/**
 * Get available commands.
 */
export async function getCommands(): Promise<CommandInfo[]> {
  const response = await fetch(`${API_BASE}/commands/list`);

  if (!response.ok) {
    throw new Error(`Failed to get commands: ${response.statusText}`);
  }

  const data = await response.json();
  return data.commands;
}
