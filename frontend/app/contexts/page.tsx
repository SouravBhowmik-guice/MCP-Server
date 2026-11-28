"use client";

import { useEffect, useState } from "react";
import ProtectedLayout from "@/components/ProtectedLayout";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/utils";
import {
  FolderPlus,
  Trash2,
  Search,
  FilePlus,
  BookOpen,
  Layers,
  CheckCircle2,
  AlertCircle,
  FileText,
} from "lucide-react";

type ContextItem = {
  id: string;
  name: string;
  description?: string;
  document_count: number;
  chunk_count: number;
  created_at: string;
};

export default function ContextsPage() {
  const [contexts, setContexts] = useState<ContextItem[]>([]);
  const [loading, setLoading] = useState(true);

  // create modal
  const [showCreate, setShowCreate] = useState(false);
  const [newName, setNewName] = useState("");
  const [newDesc, setNewDesc] = useState("");

  // detail panel
  const [selected, setSelected] = useState<ContextItem | null>(null);
  const [docContent, setDocContent] = useState("");
  const [docSource, setDocSource] = useState("");
  const [searchQ, setSearchQ] = useState("");
  const [searchResults, setSearchResults] = useState<any[]>([]);
  const [message, setMessage] = useState("");
  const [indexing, setIndexing] = useState(false);

  async function load() {
    try {
      const data = await api<ContextItem[]>("/contexts?limit=100");
      setContexts(data);
      if (selected) {
        const updatedSelected = data.find((c) => c.id === selected.id);
        if (updatedSelected) setSelected(updatedSelected);
      }
    } catch (e) {
      console.error("Error loading contexts:", e);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function createContext(e: React.FormEvent) {
    e.preventDefault();
    if (!newName.trim()) return;
    try {
      await api("/contexts", { method: "POST", body: { name: newName, description: newDesc } });
      setNewName("");
      setNewDesc("");
      setShowCreate(false);
      await load();
    } catch (err: any) {
      alert(err.message || "Failed to create context");
    }
  }

  async function addDocument(e: React.FormEvent) {
    e.preventDefault();
    if (!selected || !docContent.trim() || indexing) return;
    setIndexing(true);
    try {
      await api(`/contexts/${selected.id}/documents`, {
        method: "POST",
        body: { content: docContent, source: docSource || "manual" },
      });
      setDocContent("");
      setDocSource("");
      setMessage("Document chunked, embedded, and indexed successfully!");
      setTimeout(() => setMessage(""), 4000);
      await load();
    } catch (err: any) {
      alert(err.message || "Failed to index document");
    } finally {
      setIndexing(false);
    }
  }

  async function deleteContext(id: string) {
    if (!confirm("Are you sure you want to delete this context and all its indexed vector chunks?")) {
      return;
    }
    try {
      await api(`/contexts/${id}`, { method: "DELETE" });
      setSelected(null);
      await load();
    } catch (err: any) {
      alert(err.message || "Failed to delete context");
    }
  }

  async function runSearch(e: React.FormEvent) {
    e.preventDefault();
    if (!selected || !searchQ.trim()) return;
    try {
      const results = await api<any[]>(`/contexts/${selected.id}/search`, {
        params: { q: searchQ, top_k: 5 },
      });
      setSearchResults(results);
    } catch (err: any) {
      console.error("Search failed:", err);
    }
  }

  return (
    <ProtectedLayout>
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-6">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Context Knowledge Bases
          </h1>
          <p className="text-slate-500 text-sm mt-1">
            Manage vectorized documents and session contexts for dynamic injection
          </p>
        </div>
        <button
          className="btn-primary flex items-center gap-2 self-start"
          onClick={() => setShowCreate(true)}
        >
          <FolderPlus className="w-4 h-4" />
          <span>New Context</span>
        </button>
      </div>

      {message && (
        <div className="mb-6 flex items-center gap-2 text-sm text-emerald-800 bg-emerald-50 border border-emerald-200 rounded-xl p-4 shadow-xs">
          <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
          <span>{message}</span>
        </div>
      )}

      <div className="grid lg:grid-cols-3 gap-6">
        {/* Context List */}
        <div className="space-y-3">
          <div className="text-xs font-semibold text-slate-400 uppercase tracking-wider mb-2">
            Context Sessions ({contexts.length})
          </div>

          {loading ? (
            <div className="card p-8 text-center text-slate-400 text-sm">
              Loading contexts...
            </div>
          ) : contexts.length === 0 ? (
            <div className="card p-8 text-center text-slate-400 text-sm shadow-sm">
              No contexts yet. Create one to begin indexing documents.
            </div>
          ) : (
            contexts.map((ctx) => (
              <button
                key={ctx.id}
                onClick={() => {
                  setSelected(ctx);
                  setSearchResults([]);
                }}
                className={`card w-full text-left p-4.5 transition-all shadow-xs ${
                  selected?.id === ctx.id
                    ? "ring-2 ring-indigo-600 bg-indigo-50/20"
                    : "hover:border-slate-300 hover:bg-slate-50/50"
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="font-semibold text-slate-900 text-sm">{ctx.name}</div>
                  <span className="text-[11px] font-medium bg-slate-100 text-slate-600 px-2 py-0.5 rounded-full">
                    {ctx.chunk_count} chunks
                  </span>
                </div>
                {ctx.description && (
                  <p className="text-xs text-slate-500 mt-1.5 line-clamp-2 leading-relaxed">
                    {ctx.description}
                  </p>
                )}
                <div className="mt-3 text-[11px] text-slate-400">
                  Created {formatDate(ctx.created_at)}
                </div>
              </button>
            ))
          )}
        </div>

        {/* Selected Context Detail & Operations */}
        <div className="lg:col-span-2">
          {!selected ? (
            <div className="card p-16 text-center text-slate-400 shadow-sm flex flex-col items-center justify-center">
              <BookOpen className="w-12 h-12 text-slate-300 mb-3" />
              <h3 className="font-semibold text-slate-700 text-base mb-1">
                Select a Context
              </h3>
              <p className="text-xs text-slate-400 max-w-sm">
                Choose a context on the left to add documents, run semantic searches, or inspect chunks.
              </p>
            </div>
          ) : (
            <div className="space-y-6">
              {/* Context Header */}
              <div className="card p-6 shadow-sm">
                <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-4">
                  <div>
                    <h2 className="text-xl font-bold text-slate-900">{selected.name}</h2>
                    <p className="text-sm text-slate-500 mt-1">
                      {selected.description || "No description provided."}
                    </p>
                    <div className="flex items-center gap-3 mt-3 text-xs text-slate-400">
                      <span>{selected.chunk_count} indexed chunks</span>
                      <span>&bull;</span>
                      <span>Created {formatDate(selected.created_at)}</span>
                    </div>
                  </div>
                  <button
                    className="inline-flex items-center gap-1.5 text-xs font-semibold text-rose-600 hover:text-rose-800 border border-rose-200 hover:bg-rose-50 px-3 py-1.5 rounded-lg transition-colors self-start"
                    onClick={() => deleteContext(selected.id)}
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                    <span>Delete Context</span>
                  </button>
                </div>
              </div>

              {/* Ingest Document */}
              <form className="card p-6 shadow-sm" onSubmit={addDocument}>
                <div className="flex items-center gap-2 border-b border-slate-100 pb-3 mb-4">
                  <FilePlus className="w-4 h-4 text-indigo-600" />
                  <h3 className="font-semibold text-slate-900 text-sm">Ingest Document</h3>
                </div>

                <div className="space-y-4">
                  <div>
                    <label className="label text-xs font-medium">Source Tag (Optional)</label>
                    <input
                      className="input text-xs"
                      value={docSource}
                      onChange={(e) => setDocSource(e.target.value)}
                      placeholder="e.g. system-architecture.md, product-notes.txt"
                    />
                  </div>

                  <div>
                    <label className="label text-xs font-medium">Document Content</label>
                    <textarea
                      className="input min-h-[140px] text-xs font-mono resize-y"
                      value={docContent}
                      onChange={(e) => setDocContent(e.target.value)}
                      placeholder="Paste raw text, documentation, or knowledge here..."
                      required
                    />
                    <p className="text-[11px] text-slate-400 mt-1.5">
                      Automatically strips PII (emails, cards, phones), generates overlapping chunks, and embeds with Gemini.
                    </p>
                  </div>

                  <div className="flex justify-end">
                    <button
                      type="submit"
                      className="btn-primary"
                      disabled={indexing || !docContent.trim()}
                    >
                      {indexing ? "Embedding Chunks..." : "Index Document"}
                    </button>
                  </div>
                </div>
              </form>

              {/* Semantic Search Sandbox */}
              <form className="card p-6 shadow-sm" onSubmit={runSearch}>
                <div className="flex items-center gap-2 border-b border-slate-100 pb-3 mb-4">
                  <Search className="w-4 h-4 text-indigo-600" />
                  <h3 className="font-semibold text-slate-900 text-sm">
                    Semantic Vector Search Test
                  </h3>
                </div>

                <div className="flex gap-2">
                  <input
                    className="input text-sm"
                    value={searchQ}
                    onChange={(e) => setSearchQ(e.target.value)}
                    placeholder="Test vector similarity for a query..."
                  />
                  <button type="submit" className="btn-secondary whitespace-nowrap">
                    Search
                  </button>
                </div>

                {searchResults.length > 0 && (
                  <div className="mt-4 space-y-2.5">
                    <div className="text-xs font-semibold text-slate-400">
                      Top {searchResults.length} Matches:
                    </div>
                    {searchResults.map((r, i) => (
                      <div
                        key={i}
                        className="text-xs bg-slate-50 border border-slate-200 rounded-lg p-3 text-slate-800 space-y-1"
                      >
                        <div className="leading-relaxed whitespace-pre-wrap">{r.content}</div>
                        <div className="flex items-center justify-between text-[11px] text-slate-400 pt-1 border-t border-slate-200/60">
                          <span className="font-mono text-indigo-600 font-medium">
                            {r.source || "manual"}
                          </span>
                          <span>Cosine Distance: {r.distance}</span>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </form>
            </div>
          )}
        </div>
      </div>

      {/* Create Context Modal */}
      {showCreate && (
        <div className="fixed inset-0 bg-slate-900/40 backdrop-blur-xs flex items-center justify-center p-4 z-40">
          <form
            className="bg-white rounded-2xl p-6 w-full max-w-md space-y-4 shadow-xl"
            onSubmit={createContext}
          >
            <h3 className="text-lg font-bold text-slate-900">Create Context Session</h3>
            <div>
              <label className="label">Context Name</label>
              <input
                className="input"
                placeholder="e.g. Project Documentation, Personal Bio"
                value={newName}
                onChange={(e) => setNewName(e.target.value)}
                required
                autoFocus
              />
            </div>
            <div>
              <label className="label">Description (Optional)</label>
              <textarea
                className="input min-h-[90px]"
                placeholder="What kind of knowledge will be stored here?"
                value={newDesc}
                onChange={(e) => setNewDesc(e.target.value)}
              />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                className="btn-secondary"
                onClick={() => setShowCreate(false)}
              >
                Cancel
              </button>
              <button type="submit" className="btn-primary">
                Create
              </button>
            </div>
          </form>
        </div>
      )}
    </ProtectedLayout>
  );
}
