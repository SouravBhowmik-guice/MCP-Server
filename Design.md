# Design Document
## Model Context Protocol (MCP) Server

---

### 1. API Design Principles

*   **RESTful:** The API will adhere to REST principles, using standard HTTP verbs (`GET`, `POST`, `PUT`, `DELETE`), status codes, and resource-based URLs.
*   **Predictable & Consistent:** URL structure and JSON payloads will be consistent across the API. For example, all list endpoints will use a common pagination structure.
*   **Stateless:** Each API request will contain all the information necessary for the server to process it. Server-side sessions will be managed via tokens or session IDs passed in headers.
*   **Versioning:** The API will be versioned in the URL (e.g., `/api/v1/...`) to allow for future non-breaking changes.

### 2. API Endpoints (High-Level)

#### Context Management
*   `POST /api/v1/contexts`: Create a new context session.
*   `GET /api/v1/contexts/{context_id}`: Retrieve metadata for a context session.
*   `POST /api/v1/contexts/{context_id}/data`: Add data (e.g., a document) to a context session.
*   `DELETE /api/v1/contexts/{context_id}`: Delete a context session.

#### Model Interaction
*   `POST /api/v1/interact`: Send a query to the model within a specific context. This is the primary interaction endpoint.

#### Human-in-the-Loop (HITL)
*   `GET /api/v1/reviews`: Get a list of interactions pending review.
*   `POST /api/v1/reviews/{review_id}`: Submit a decision for a review (approve, reject, edit).

### 3. Data Models (Pydantic Schemas)

```python
# Example Pydantic models for API validation

from pydantic import BaseModel, Field
from typing import List, Dict, Any
from uuid import UUID

class Context(BaseModel):
    id: UUID
    name: str
    created_at: datetime
    metadata: Dict[str, Any]

class InteractionRequest(BaseModel):
    context_id: UUID
    query: str
    user_id: str

class InteractionResponse(BaseModel):
    response_text: str
    status: str # e.g., "completed", "pending_review"
    interaction_id: UUID

class SafetyReview(BaseModel):
    id: UUID
    interaction: InteractionResponse
    status: str # "pending", "approved", "rejected"
    reviewer_notes: str | None = None
