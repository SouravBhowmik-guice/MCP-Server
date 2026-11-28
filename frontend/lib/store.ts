/**
 * In-memory fallback repository for dev mode when Supabase is not configured yet.
 * Automatically synchronizes with Supabase when environment variables are supplied.
 */

export interface MemoryContext {
  id: string;
  name: string;
  description?: string;
  owner_id: string;
  created_at: string;
  updated_at: string;
}

export interface MemoryDocument {
  id: string;
  context_id: string;
  content: string;
  source?: string;
  chunk_index: number;
  embedding?: number[];
  created_at: string;
}

export interface MemoryInteraction {
  id: string;
  context_id?: string | null;
  user_id: string;
  user_email?: string | null;
  query: string;
  retrieved_context?: string | null;
  model: string;
  model_response: string;
  status: "completed" | "pending_review" | "approved" | "rejected" | "edited" | "error";
  confidence?: number | null;
  flagged_reasons?: string[] | null;
  created_at: string;
}

export interface MemoryReview {
  id: string;
  interaction_id: string;
  reviewed_by?: string | null;
  decision?: "approve" | "reject" | "edit" | null;
  edited_response?: string | null;
  notes?: string | null;
  reviewed_at?: string | null;
  escalated: boolean;
  escalated_at?: string | null;
  escalated_to?: string | null;
  escalation_note?: string | null;
  created_at: string;
}

// Global in-memory storage for hot-reload persistence in Node
const globalStore = global as unknown as {
  __mcp_contexts?: MemoryContext[];
  __mcp_docs?: MemoryDocument[];
  __mcp_interactions?: MemoryInteraction[];
  __mcp_reviews?: MemoryReview[];
};

if (!globalStore.__mcp_contexts) {
  globalStore.__mcp_contexts = [
    {
      id: "ctx-default-01",
      name: "Personal Assistant Knowledge",
      description: "Default knowledge base containing personal guidelines, project specs, and references.",
      owner_id: "dev-user-001",
      created_at: new Date(Date.now() - 86400000).toISOString(),
      updated_at: new Date(Date.now() - 86400000).toISOString(),
    },
  ];
}

if (!globalStore.__mcp_docs) {
  globalStore.__mcp_docs = [
    {
      id: "doc-01",
      context_id: "ctx-default-01",
      content: "MCP Server is a dynamic context injection layer and model proxy. It connects AI models like Gemini 4 Hydrogen to your personal knowledge bases.",
      source: "welcome.md",
      chunk_index: 0,
      created_at: new Date(Date.now() - 86400000).toISOString(),
    },
    {
      id: "doc-02",
      context_id: "ctx-default-01",
      content: "Safety Rules: The Human-in-the-Loop (HITL) module flags suspicious queries, low-confidence answers, or sensitive operations for manual approval before release.",
      source: "welcome.md",
      chunk_index: 1,
      created_at: new Date(Date.now() - 86400000).toISOString(),
    },
  ];
}

if (!globalStore.__mcp_interactions) {
  globalStore.__mcp_interactions = [];
}

if (!globalStore.__mcp_reviews) {
  globalStore.__mcp_reviews = [];
}

export const memoryStore = {
  contexts: globalStore.__mcp_contexts,
  documents: globalStore.__mcp_docs,
  interactions: globalStore.__mcp_interactions,
  reviews: globalStore.__mcp_reviews,
};
