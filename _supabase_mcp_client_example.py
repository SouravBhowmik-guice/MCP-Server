import asyncio
from contextlib import AsyncExitStack
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

# The URL for your Supabase project's MCP server.
# You can find this in your Supabase project's AI & Tools settings.
# It will look something like: "https://mcp.supabase.com/mcp?features=..."
SUPABASE_MCP_URL = "https://mcp.supabase.com/mcp"

async def main():
    """
    A simple Python client to connect to the Supabase MCP server,
    authenticate, and list available tools.
    """
    print(f"Connecting to Supabase MCP server at: {SUPABASE_MCP_URL}")

    async with AsyncExitStack() as stack:
        try:
            # Establish a connection to the remote server
            read, write = await stack.enter_async_context(
                streamable_http_client(SUPABASE_MCP_URL)
            )

            # Create a client session over the connection
            session = await stack.enter_async_context(ClientSession(read, write))
            await session.initialize()

            print("Successfully connected and initialized session.")

            # Authentication might be required for most operations.
            # The Supabase MCP server uses an OAuth flow. For a programmatic client,
            # this would involve a more complex setup to handle the browser-based login.
            # For simplicity, this example focuses on listing publicly available info.
            # In a real application, you would handle the auth flow as described
            # in the Supabase docs.

            # List all available tools from the Supabase server
            tools = (await session.list_tools()).tools
            print("\n--- Available Supabase Tools ---")
            if tools:
                for tool in tools:
                    print(f"- {tool.name}: {tool.description}")
            else:
                print("No tools found or authentication required.")

        except Exception as e:
            print(f"An error occurred: {e}")

if __name__ == "__main__":
    asyncio.run(main())
