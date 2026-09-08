# Architecture Document
## Model Context Protocol (MCP) Server

---

### 1. Overview

The MCP Server is designed as a microservices-oriented architecture to ensure scalability, maintainability, and flexibility. It sits between the client application and the AI model, enriching requests with context and enforcing safety rules on responses.

![High-Level Architecture Diagram](https://i.imgur.com/3gY4f7a.png)
*(A conceptual diagram showing Client -> MCP Server (API, Context Engine, HITL) -> AI Model, with data stores connected)*

### 2. Core Technology Stack

*   **Programming Language:** Python 3.10+
*   **Web Framework:** FastAPI (for its high performance, asynchronous support, and automatic OpenAPI documentation)
*   **Data Stores:**
    *   **Vector Database:** Pinecone, Weaviate, or a similar service (for semantic context search).
    *   **Relational Database:** PostgreSQL (for storing structured data like user information, logs, and HITL review metadata).
    *   **Cache:** Redis (for session management and caching frequent requests).
*   **Messaging Queue:** RabbitMQ or Kafka (for decoupling long-running tasks like data ingestion and HITL notifications).
*   **Containerization:** Docker
*   **Orchestration:** Kubernetes

### 3. System Components

#### 3.1. API Server (FastAPI)
*   **Purpose:** The main entry point for all external communications.
*   **Responsibilities:**
    *   Exposes RESTful endpoints for context management and model interaction.
    *   Handles authentication and authorization.
    *   Validates incoming data using Pydantic models.
    *   Orchestrates calls to other internal services.

#### 3.2. Context Engine
*   **Purpose:** The core logic for managing and retrieving context.
*   **Responsibilities:**
    *   Interfaces with the Vector Database to perform semantic searches.
    *   Constructs the context prompt to be injected into the model request.
    *   Manages the lifecycle of context sessions.

#### 3.3. Data Ingestion Service
*   **Purpose:** A worker service that processes and indexes data into the context store.
*   **Responsibilities:**
    *   Consumes data from the Messaging Queue.
    *   Processes various data formats (e.g., text, PDF, HTML).
    *   Generates embeddings using a sentence-transformer model.
    *   Writes the data and embeddings to the Vector Database.

#### 3.4. Human-in-the-Loop (HITL) Module
*   **Purpose:** Manages the safety review workflow.
*   **Components:**
    *   **Rule Engine:** Evaluates model responses against a set of configurable rules. If a rule is triggered, it flags the interaction.
    *   **HITL API:** An internal API to manage the state of reviews (e.g., create review ticket, update status).
    *   **HITL Frontend:** A web application (e.g., built with React or Vue) that provides the user interface for human reviewers.

#### 3.5. Logging and Monitoring
*   **Purpose:** To provide observability into the system's health and performance.
*   **Tools:**
    *   **Logging:** Structured logging (e.g., JSON format) pushed to a central logging service (e.g., ELK Stack, Datadog).
    *   **Metrics:** Prometheus for collecting metrics from all services.
    *   **Dashboards:** Grafana for visualizing metrics and creating alerts.

### 4. Data Flow: A Typical Model Interaction

1.  **Request:** A client application sends a `POST` request to `/api/v1/interact` with a user query and a session ID.
2.  **Context Retrieval:** The API Server calls the Context Engine, which uses the session ID and query to retrieve relevant documents from the Vector Database.
3.  **Prompt Construction:** The Context Engine constructs an augmented prompt containing the retrieved context and the original user query.
4.  **Model Call:** The API Server sends the augmented prompt to the configured AI Model.
5.  **Response Evaluation:** The AI Model's response is received by the API Server. The response is passed to the HITL Rule Engine for evaluation.
6.  **Safety Check:**
    *   **If Safe:** The response is immediately returned to the client application.
    *   **If Flagged:** The interaction is saved to the database with a `pending_review` status. A message is sent via the Messaging Queue to notify the HITL system. The client application receives a message indicating the response is under review.
7.  **Human Review:** A reviewer uses the HITL Frontend to approve, reject, or edit the response.
8.  **Final Response:** Once a decision is made, the final response is sent to the end-user (e.g., via a webhook or a polling mechanism).

