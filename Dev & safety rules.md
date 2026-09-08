# Rules Document
## Model Context Protocol (MCP) Server

---

### 1. Introduction

This document outlines the operational and safety rules governing the MCP Server. These rules are designed to ensure the system operates safely, securely, and in accordance with its intended purpose. They are configurable and auditable.

### 2. Safety Protocols (Human-in-the-Loop)

The core of the MCP Server's safety is its Human-in-the-Loop (HITL) system. The following rules define its operation.

#### 2.1. Trigger Conditions for Human Intervention
An interaction will be automatically flagged for human review if any of the following (configurable) conditions are met:

*   **Keyword/Pattern Matching:** The model's response or the user's query contains words or phrases from a predefined "deny list" (e.g., hate speech, explicit content, specific confidential project names).
*   **Sensitive Topic Detection:** A classifier identifies that the conversation involves a high-stakes domain (e.g., medical advice, financial guidance, legal interpretation).
*   **Low Confidence Score:** The model itself outputs a confidence score below a certain threshold, indicating uncertainty.
*   **Instruction to Harm:** The user's prompt is classified as an attempt to elicit harmful, unethical, or dangerous content.
*   **Random Sampling:** A small, configurable percentage (e.g., 1%) of all interactions are randomly flagged for routine quality assurance.

#### 2.2. Review and Approval Workflow

1.  **Flagging:** An interaction is flagged by the Rule Engine and its status is set to `pending_review`.
2.  **Notification:** A notification is created in the HITL dashboard.
3.  **Assignment:** The review task appears in the shared queue for all authorized reviewers.
4.  **Decision:** A reviewer must assess the interaction (user query, provided context, model response) and make one of the following decisions:
    *   **Approve:** The model's response is safe and accurate. It is released to the user.
    *   **Reject:** The model's response is unsafe, inaccurate, or inappropriate. A predefined generic response is sent to the user (e.g., "I cannot answer that question."). The rejected response is logged for model fine-tuning.
    *   **Edit & Approve:** The reviewer makes minor corrections to the model's response for clarity or safety and then approves the edited version to be sent to the user.
5.  **Logging:** Every action taken by a reviewer (view, approve, reject, edit) is logged with the reviewer's ID and a timestamp.

#### 2.3. Escalation Procedures
If a reviewer is uncertain about a decision, they can escalate the review to a senior reviewer or a specific subject matter expert.

### 3. Operational Rules

#### 3.1. API Access and Rate Limiting
*   All API access requires a valid API key.
*   API keys are associated with specific roles and permissions.
*   Rate limits are applied on a per-key basis to prevent abuse and ensure system stability (e.g., 100 requests per minute).

#### 3.2. Data Retention Policies
*   **Interaction Logs:** Full interaction logs (query, context, response, HITL decision) are retained for 90 days for analysis and debugging.
*   **Context Data:** Context data is retained as long as the context session is active. Policies for expiring inactive sessions can be configured.
*   **PII (Personally Identifiable Information):** A PII detection and redaction service should be run on all incoming data before it is stored or processed.

### 4. Model Interaction Rules

*   **Context Truncation:** If the retrieved context exceeds the model's token limit, it will be truncated using a "middle-out" strategy (keeping the beginning and end) to preserve key information.
*   **System Prompt:** A non-modifiable system prompt is prepended to every request sent to the model, instructing it on its role, limitations, and safety guidelines. Example: "You are a helpful assistant. Do not provide financial or medical advice. Your responses must be respectful."

