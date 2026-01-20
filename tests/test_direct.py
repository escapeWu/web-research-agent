"""Direct test of Claude Agent SDK without uvicorn."""

import asyncio
import sys
import os

# Fix Windows asyncio subprocess support - MUST be before any async code
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

# Set environment variables
os.environ["ANTHROPIC_AUTH_TOKEN"] = "sk-7f828e66a72740e8bc8c09ce523ef105"
os.environ["ANTHROPIC_BASE_URL"] = "https://aipool.imwsc.cn:8443"
os.environ["ANTHROPIC_API_KEY"] = "sk-7f828e66a72740e8bc8c09ce523ef105"

from claude_agent_sdk import ClaudeSDKClient, ClaudeAgentOptions


async def test_research():
    """Test Claude Agent SDK directly."""
    print("=" * 50)
    print("Direct Claude Agent SDK Test")
    print("=" * 50)

    options = ClaudeAgentOptions(
        permission_mode="bypassPermissions",
        model="haiku",
    )

    try:
        print("\nConnecting to Claude...")
        async with ClaudeSDKClient(options=options) as client:
            print("Connected!")

            # Send query
            query = "简要介绍一下沪深300指数"
            print(f"\nSending: {query}")
            print("-" * 50)

            await client.query(prompt=query)

            # Stream response
            async for msg in client.receive_response():
                msg_type = type(msg).__name__
                if msg_type == 'AssistantMessage':
                    for block in msg.content:
                        if type(block).__name__ == 'TextBlock':
                            print(block.text, end="", flush=True)

            print("\n" + "=" * 50)
            print("✅ Test completed!")

    except Exception as e:
        print(f"\n❌ Error: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(test_research())
