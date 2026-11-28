# MCP Server — Personal Context & Safety Gateway

A full-stack, unified **Next.js** application that gives you a personal, secure context layer for AI models:
- **Dynamic Context Injection**: Semantic similarity search powered by Supabase `pgvector` and Gemini embeddings.
- **Model Inference**: Grounded, fast completions and real-time streaming with Google Gemini 4 (`gemini-4-hydrogen`).
- **Human-in-the-Loop (HITL) Safety**: Configurable safety triggers (deny-list keywords, confidence score monitoring, random audit sampling, harm-intent heuristics).
- **Triage & Review Queue**: One-click review dashboard to inspect, approve, reject, edit, or escalate flagged model responses.
- **Interactive Playground**: Real-time web studio to test queries against any context session, inspect retrieved chunks, and view live safety ratings.
- **Personal & Serverless**: Ready to deploy directly to Vercel with zero Docker or Redis management.

---

## Architecture

```
Client / Web UI / External API
             │
             ▼
   Next.js API Route (/api/interact)
             │
             ├──► Dynamic Retrieval (Supabase pgvector / Gemini embeddings)
             │
             ├──► Prompt Augmentation
             │
             ├──► Gemini 4 Hydrogen Inference (Streaming or Unary)
             │
             ▼
     HITL Rule Engine
      ┌──────┴──────┐
   [Safe]       [Flagged]
      │             │
      ▼             ▼
 Direct Output   Review Queue (/reviews)
                 (Approve / Edit / Reject / Escalate)
```

---

## Tech Stack

| Layer | Technology |
|---|---|
| **Framework** | Next.js 14 (App Router, TypeScript) |
| **Model & Embeddings** | Google Gemini (`gemini-4-hydrogen`, `text-embedding-004` via `@google/genai`) |
| **Database & Vectors** | Supabase (PostgreSQL with `pgvector` cosine similarity) |
| **Authentication** | Auth0 Universal Login (`@auth0/nextjs-auth0`) |
| **Styling & UI** | Tailwind CSS & Lucide Icons |
| **Deployment** | Vercel (Edge & Serverless Functions) |

---

## Quick Start (Local Development)

### 1. Install Dependencies
```bash
cd frontend
npm install
```

### 2. Configure Environment
Copy `.env.example` to `frontend/.env.local`:
```bash
cp .env.example frontend/.env.local
```

Fill in your credentials:
- `GEMINI_API_KEY`: Get a free key at [Google AI Studio](https://aistudio.google.com/apikey).
- `NEXT_PUBLIC_SUPABASE_URL` & `SUPABASE_SERVICE_ROLE_KEY`: From your Supabase project dashboard.
- `AUTH0_DOMAIN`, `AUTH0_CLIENT_ID`, `AUTH0_SECRET`: From your Auth0 application settings.

*(Note: If credentials are not yet set, the app starts in a local zero-config fallback mode with sample contexts so you can explore immediately).*

### 3. Setup Supabase Database
In your Supabase project:
1. Open the **SQL Editor**.
2. Copy the contents of [`supabase/schema.sql`](supabase/schema.sql).
3. Click **Run** to enable `pgvector` and create all tables.

### 4. Run the Dev Server
```bash
cd frontend
npm run dev
```

Open [http://localhost:3000](http://localhost:3000):
- **Overview Dashboard**: [http://localhost:3000](http://localhost:3000)
- **Interactive Playground**: [http://localhost:3000/playground](http://localhost:3000/playground)
- **Context Management**: [http://localhost:3000/contexts](http://localhost:3000/contexts)
- **Review Queue**: [http://localhost:3000/reviews](http://localhost:3000/reviews)
- **Audit Trail**: [http://localhost:3000/audit](http://localhost:3000/audit)

---

## Deploying to Vercel

### Option 1: Vercel Dashboard (Recommended)
1. Push this repository to GitHub or GitLab.
2. In the [Vercel Dashboard](https://vercel.com/new), import your repository.
3. In Project Settings:
   - **Root Directory**: Select `frontend`
   - **Framework Preset**: Next.js
4. Add your Environment Variables (`GEMINI_API_KEY`, Supabase keys, Auth0 keys).
5. Click **Deploy**.

### Option 2: Vercel CLI
```bash
cd frontend
npx vercel
```

---

## API Endpoints

All endpoints are hosted as serverless Next.js route handlers under `/api`:

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/health` | Health status and provider configuration check |
| `GET` | `/api/contexts` | List all context sessions |
| `POST` | `/api/contexts` | Create a new context session |
| `GET` | `/api/contexts/:id` | Get context metadata and documents |
| `DELETE` | `/api/contexts/:id` | Delete a context and its vector chunks |
| `POST` | `/api/contexts/:id/documents` | Ingest and embed a document chunk |
| `GET` | `/api/contexts/:id/search?q=...` | Test pgvector cosine similarity search |
| `POST` | `/api/interact` | Primary interaction: context retrieval + Gemini inference + HITL check |
| `POST` | `/api/interact/stream` | Server-Sent Events (SSE) real-time streaming interaction |
| `GET` | `/api/reviews` | List review tickets (filterable by status) |
| `GET` | `/api/reviews/:id` | Get single review ticket details |
| `POST` | `/api/reviews/:id` | Submit reviewer decision (`approve`, `reject`, `edit`) |
| `POST` | `/api/reviews/:id/escalate` | Escalate a review ticket to a senior reviewer |
| `GET` | `/api/interactions/:id/result` | Poll the final released outcome of an interaction |
| `GET` | `/api/admin/stats` | Aggregate metrics and flag breakdowns |
| `GET` | `/api/audit` | Chronological audit trail logs |

---

## Security & PII Redaction
- Ingested text is automatically scrubbed of sensitive PII (emails, US SSNs, phone numbers, and Luhn-validated payment card numbers).
- Rate-limited and protected behind Auth0 authentication.
- Model API keys are kept strictly server-side and never exposed to the client bundle.
