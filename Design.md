# System Design

## System Concept
*   The architecture functions as a direct data pipe connecting internal CRM or Notion databases to AI agents while maintaining strict permission boundaries[cite: 1].

## Interception Design
*   The server categorizes incoming AI tool calls to manage the execution flow[cite: 1]. 
*   Read requests fetch data instantly, while write or delete requests pause the execution state and return a prompt requiring human verification[cite: 1].

## Validation Design
*   Safety mechanisms are quantitatively proven by running test suites through Promptfoo[cite: 1]. 
*   This guarantees that destructive edge cases are successfully caught before reaching the real data source[cite: 1].