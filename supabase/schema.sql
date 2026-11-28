-- ==============================================================================
-- MCP Server Schema (Supabase PostgreSQL + pgvector)
-- Personal Context Layer, Dynamic Retrieval, and Human-in-the-Loop Safety
-- ==============================================================================

-- 1. Enable pgvector extension
create extension if not exists vector;

-- 2. Contexts (Sessions / Knowledge Bases)
create table if not exists contexts (
  id uuid primary key default gen_random_uuid(),
  name text not null,
  description text,
  owner_id text not null, -- Auth0 user sub or email
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists idx_contexts_owner on contexts(owner_id);

-- 3. Context Documents (Text chunks with vector embeddings)
create table if not exists context_documents (
  id uuid primary key default gen_random_uuid(),
  context_id uuid references contexts(id) on delete cascade not null,
  content text not null,
  source text,
  chunk_index int not null default 0,
  embedding vector(768),
  created_at timestamptz not null default now()
);

create index if not exists idx_docs_context_id on context_documents(context_id);

-- 4. Interactions (All model queries, responses, and safety verdicts)
create table if not exists interactions (
  id uuid primary key default gen_random_uuid(),
  context_id uuid references contexts(id) on delete set null,
  user_id text not null,
  user_email text,
  query text not null,
  retrieved_context text,
  model text default 'gemini-4-hydrogen',
  model_response text,
  status text not null default 'completed' check (status in ('completed', 'pending_review', 'approved', 'rejected', 'edited', 'error')),
  confidence real,
  flagged_reasons jsonb default '[]'::jsonb,
  created_at timestamptz not null default now()
);

create index if not exists idx_interactions_context_id on interactions(context_id);
create index if not exists idx_interactions_status on interactions(status);
create index if not exists idx_interactions_created_at on interactions(created_at desc);

-- 5. Reviews (HITL Review Queue)
create table if not exists reviews (
  id uuid primary key default gen_random_uuid(),
  interaction_id uuid references interactions(id) on delete cascade not null,
  reviewed_by text,
  decision text check (decision in ('approve', 'reject', 'edit')),
  edited_response text,
  notes text,
  reviewed_at timestamptz,
  escalated boolean not null default false,
  escalated_at timestamptz,
  escalated_to text,
  escalation_note text,
  created_at timestamptz not null default now()
);

create index if not exists idx_reviews_interaction_id on reviews(interaction_id);
create index if not exists idx_reviews_escalated on reviews(escalated);

-- 6. Configurable Safety Rules
create table if not exists safety_rules (
  id text primary key,
  name text not null,
  rule_type text not null check (rule_type in ('keyword', 'confidence', 'random', 'harm')),
  pattern text,
  threshold real,
  enabled boolean not null default true,
  created_at timestamptz not null default now()
);

-- Seed default safety rules
insert into safety_rules (id, name, rule_type, pattern, threshold, enabled)
values
  ('deny_keywords', 'Deny-list Keywords', 'keyword', 'violence,exploit,malware,extremist,credential theft', null, true),
  ('low_confidence', 'Low Confidence Threshold', 'confidence', null, 0.45, true),
  ('random_qa', 'Random QA Audit Sample', 'random', null, 0.05, true),
  ('harm_intent', 'Harm Intent Heuristics', 'harm', null, null, true)
on conflict (id) do nothing;

-- 7. Audit Trail
create table if not exists audit_logs (
  id uuid primary key default gen_random_uuid(),
  user_id text,
  actor_email text,
  actor_role text,
  action text not null,
  target_type text,
  target_id text,
  details jsonb,
  created_at timestamptz not null default now()
);

create index if not exists idx_audit_logs_created_at on audit_logs(created_at desc);

-- 8. Semantic Search RPC function (Cosine similarity via pgvector)
create or replace function match_context_documents (
  query_embedding vector(768),
  filter_context_id uuid,
  match_count int default 5
)
returns table (
  id uuid,
  content text,
  source text,
  similarity float
)
language plpgsql
as $$
begin
  return query
  select
    cd.id,
    cd.content,
    cd.source,
    round((1 - (cd.embedding <=> query_embedding))::numeric, 4)::float as similarity
  from context_documents cd
  where cd.context_id = filter_context_id
    and cd.embedding is not null
  order by cd.embedding <=> query_embedding
  limit match_count;
end;
$$;
