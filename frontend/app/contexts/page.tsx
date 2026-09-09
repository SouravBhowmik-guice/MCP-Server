"use client";

import { useEffect, useState } from "react";
import ProtectedLayout from "@/components/ProtectedLayout";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/utils";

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

  async function load() {
    const data = await api<ContextItem[]>("/contexts?limit=100");
    setContexts(data);
    setLoading(false);
  }

  useEffect(() => {
    load();
  }, []);

  async function createContext(e: React.FormEvent) {
    e.preventDefault();
    if (!newName.trim()) return;
    await api("/contexts", { method: "POST", body: { name: newName, description: newDesc } });
    setNewName("");
    setNewDesc("");
    setShowCreate(false);
    await load();
  }

  async function addDocument(e: React.FormEvent) {
    e.preventDefault();
    if (!selected || !docContent.trim()) return;
    await api(`/contexts/${selected.id}/documents`, {
      method: "POST",
      body: { content: docContent, source: docSource || "manual" },
    });
    setDocContent("");
    setDocSource("");
    setMessage("Document indexed ✓");
    setTimeout(() => setMessage(""), 3000);
    await load();
    const fresh = await api<ContextItem>(`/contexts/${selected.id}`);
    setSelected(fresh);
  }

  async function deleteContext(id: string) {
    if (!confirm("Delete this context and all its vectors?")) return;
    await api(`/contexts/${id}`, { method: "DELETE" });
    setSelected(null);
    await load();
  }

  async function runSearch(e: React.FormEvent) {
    e.preventDefault();
    if (!selected || !searchQ.trim()) return;
    const results = await api<any[]>(`/contexts/${selected.id}/search`, {
      params: { q: searchQ, top_k: 5 },
    });
    setSearchResults(results);
  }

  return (
    <ProtectedLayout>
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold">Contexts</h1>
          <p className="text-slate-500 mt-1">
            Manage context sessions and indexed knowledge
          </p>
        </div>
        <button className="btn-primary" onClick={() => setShowCreate(true)}>
          + New context
        </button>
      </div>

      {message && (
        <div className="mb-4 text-sm text-emerald-700 bg-emerald-50 border border-emerald-200 rounded-lg px-4 py-3">
          {message}
        </div>
      )}

      <div className="grid lg:grid-cols-3 gap-6">
        {/* Context list */}
        <div className="lg:col-span-1">
          {loading ? (
            <div className="text-slate-500">Loading…</div>
          ) : contexts.length === 0 ? (
            <div className="card p-6 text-center text-slate-500">
              No contexts yet.
            </div>
          ) : (
            <div className="space-y-3">
              {contexts.map((ctx) => (
                <button
                  key={ctx.id}
                  onClick={() => {
                    setSelected(ctx);
                    setSearchResults([]);
                  }}
                  className={`card w-full text-left p-4 ${
                    selected?.id === ctx.id
                      ? "ring-2 ring-brand-500"
                      : "hover:border-brand-300"
                  }`}
                >
                  <div className="font-medium text-slate-800">{ctx.name}</div>
                  {ctx.description && (
                    <p className="text-xs text-slate-500 mt-1 line-clamp-2">
                      {ctx.description}
                    </p>
                  )}
                  <div className="mt-2 text-xs text-slate-400">
                    {ctx.document_count} docs · {ctx.chunk_count} chunks
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Detail */}
        <div className="lg:col-span-2">
          {!selected ? (
            <div className="card p-8 text-center text-slate-400">
              Select a context to view or add documents
            </div>
          ) : (
            <div className="space-y-6">
              <div className="card p-5">
                <div className="flex items-start justify-between">
                  <div>
                    <h2 className="text-lg font-semibold">{selected.name}</h2>
                    <p className="text-sm text-slate-500 mt-1">
                      {selected.description || "No description"} · Created{" "}
                      {formatDate(selected.created_at)}
                    </p>
                  </div>
                  <button
                    className="btn-danger"
                    onClick={() => deleteContext(selected.id)}
                  >
                    Delete
                  </button>
                </div>
              </div>

              {/* Add document */}
              <form className="card p-5" onSubmit={addDocument}>
                <h3 className="font-semibold mb-3">Add document</h3>
                <div className="space-y-3">
                  <div>
                    <label className="label">Source (optional)</label>
                    <input
                      className="input"
                      value={docSource}
                      onChange={(e) => setDocSource(e.target.value)}
                      placeholder="e.g. company-policy.md"
                    />
                  </div>
                  <div>
                    <label className="label">Content</label>
                    <textarea
                      className="input min-h-[140px]"
                      value={docContent}
                      onChange={(e) => setDocContent(e.target.value)}
                      placeholder="Paste document text here…"
                    />
                  </div>
                  <button type="submit" className="btn-primary">
                    Index document
                  </button>
                </div>
              </form>

              {/* Search */}
              <form className="card p-5" onSubmit={runSearch}>
                <h3 className="font-semibold mb-3">Semantic search</h3>
                <div className="flex gap-2">
                  <input
                    className="input"
                    value={searchQ}
                    onChange={(e) => setSearchQ(e.target.value)}
                    placeholder="Search within this context…"
                  />
                  <button type="submit" className="btn-secondary whitespace-nowrap">
                    Search
                  </button>
                </div>
                {searchResults.length > 0 && (
                  <ul className="mt-4 space-y-2">
                    {searchResults.map((r, i) => (
                      <li
                        key={i}
                        className="text-sm bg-slate-50 border border-slate-200 rounded-lg px-3 py-2"
                      >
                        <div className="text-slate-700 line-clamp-3">{r.content}</div>
                        <div className="text-xs text-slate-400 mt-1">
                          {r.source} · dist {r.distance}
                        </div>
                      </li>
                    ))}
                  </ul>
                )}
              </form>
            </div>
          )}
        </div>
      </div>

      {/* Create modal */}
      {showCreate && (
        <div className="fixed inset-0 bg-black/40 flex items-center justify-center p-4 z-30">
          <form
            className="bg-white rounded-xl p-6 w-full max-w-md space-y-4"
            onSubmit={createContext}
          >
            <h3 className="text-lg font-semibold">New context</h3>
            <div>
              <label className="label">Name</label>
              <input
                className="input"
                value={newName}
                onChange={(e) => setNewName(e.target.value)}
                required
              />
            </div>
            <div>
              <label className="label">Description</label>
              <textarea
                className="input"
                value={newDesc}
                onChange={(e) => setNewDesc(e.target.value)}
              />
            </div>
            <div className="flex justify-end gap-2">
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