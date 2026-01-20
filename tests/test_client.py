"""Simple WebSocket client for testing the Research Agent backend."""

import asyncio
import json
import uuid
import websockets


async def test_research_agent():
    """Connect to backend and send a research request."""
    session_id = str(uuid.uuid4())
    uri = f"ws://localhost:8000/api/ws/{session_id}"

    print(f"Connecting to {uri}...")
    print(f"Session ID: {session_id}")
    print("-" * 50)

    async with websockets.connect(uri) as websocket:
        print("Connected!")

        # Send research request
        message = {
            "type": "message",
            "message": "/research 沪深300"
        }

        print(f"\nSending: {message['message']}")
        print("-" * 50)

        await websocket.send(json.dumps(message))

        # Listen for responses
        try:
            while True:
                response = await asyncio.wait_for(
                    websocket.recv(),
                    timeout=120  # 2 minutes timeout
                )
                data = json.loads(response)
                event_type = data.get("event_type", "unknown")

                # Format output based on event type
                if event_type == "message_received":
                    print(f"\n✓ Message received, processing...")

                elif event_type == "text_delta":
                    # Stream text output
                    text = data.get("data", {}).get("text", "")
                    print(text, end="", flush=True)

                elif event_type == "agent_spawned":
                    agent_data = data.get("data", {})
                    print(f"\n\n🤖 Agent spawned: {agent_data.get('subagent_type', 'unknown')} - {agent_data.get('description', '')}")

                elif event_type == "agent_completed":
                    agent_data = data.get("data", {})
                    print(f"\n✅ Agent completed: {agent_data.get('subagent_type', 'unknown')}")

                elif event_type == "tool_start":
                    tool_data = data.get("data", {})
                    print(f"\n🔧 Tool: {tool_data.get('tool_name', 'unknown')}")

                elif event_type == "tool_end":
                    pass  # Silent

                elif event_type == "completed":
                    print("\n\n" + "=" * 50)
                    print("✅ Research completed!")
                    break

                elif event_type == "error":
                    error_data = data.get("data", {})
                    error = error_data.get("message") or error_data.get("error") or "Unknown error"
                    error_type = error_data.get("error_type", "unknown")
                    print(f"\n\n❌ Error [{error_type}]: {error}")
                    print(f"Full error data: {json.dumps(data, ensure_ascii=False, indent=2)}")
                    break

                elif event_type == "pong":
                    pass  # Keepalive response

                else:
                    # Debug: show unknown events
                    print(f"\n[{event_type}] {json.dumps(data, ensure_ascii=False, indent=2)}")

        except asyncio.TimeoutError:
            print("\n\n⏱️ Timeout waiting for response")
        except websockets.exceptions.ConnectionClosed:
            print("\n\n🔌 Connection closed")


if __name__ == "__main__":
    print("=" * 50)
    print("Research Agent Test Client")
    print("=" * 50)

    try:
        asyncio.run(test_research_agent())
    except KeyboardInterrupt:
        print("\n\n👋 Interrupted by user")
