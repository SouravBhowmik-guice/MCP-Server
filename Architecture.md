# System Architecture

## Protocol & Language
*   Implement the core server protocol using either Python or TypeScript alongside the official MCP SDK[cite: 1].

## Client Interface
*   Utilize Claude Desktop or Cursor to serve as the front-end AI agent connecting to the server[cite: 1].

## Data Source Provider
*   Connect the server to a Supabase database or the Notion API free tier[cite: 1]. 
*   If production data is unavailable, integrate personal data like emails, calendars, or to-do lists pushed into a database[cite: 1].

## Evaluation Framework
*   Integrate Promptfoo to test the agent's behavior, run assertions, and ensure safety compliance[cite: 1].