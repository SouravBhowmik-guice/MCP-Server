# Implementation Phases

## Phase 1: Database Setup
*   Initialize a Supabase database or connect to a Notion workspace[cite: 1]. 
*   Populate the database with either real company data or personal information such as emails and to-do lists[cite: 1].

## Phase 2: Protocol Implementation
*   Write the core MCP server logic utilizing Python or TypeScript[cite: 1].

## Phase 3: Client Integration
*   Connect the local or hosted server to Claude Desktop or Cursor so the AI agent can access the data pipeline[cite: 1].

## Phase 4: Safety Gating
*   Program the server middleware to intercept any update and delete commands[cite: 1]. 
*   Require the human operator to grant explicit permission before the database query is executed[cite: 1].

## Phase 5: Automated Testing
*   Use Promptfoo to run 50 distinct test cases against the server[cite: 1]. 
*   Ensure the AI cannot bypass the safety gating, aiming for a 94% success rate[cite: 1].