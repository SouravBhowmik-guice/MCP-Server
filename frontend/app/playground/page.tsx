"use client";

import { useEffect, useState } from "react";
import ProtectedLayout from "@/components/ProtectedLayout";
import StatusBadge from "@/components/StatusBadge";
import { api, interactStream } from "@/lib/api";
import {
  Sparkles,
  Send,
  BookOpen,
  ShieldAlert,
  ShieldCheck,
  Cpu,
  RefreshCw,
  FileText,
} from "lucide-react";

interface ContextOption {
  id: string;
  name: string;
  document_count: number;
}

export default function PlaygroundPage() {
  const [contexts, setContexts] = useState<ContextOption[]>([]);
  const [selectedContextId, setSelectedContextId] = useState<string>("");
  const [query, setQuery] = useState("");
  const [model, setModel] = useState("gemini-4-hydrogen");
  const [loading, setLoading] = useState(false);
  const [streamActive, setStreamActive] = useState(false);

  const [responseText, setResponseText] = useState("");
  const [interactionResult, setInteractionResult] = useState<any>(null);
  const [retrievedContext, setRetrievedContext] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    api<ContextOption[]>("/contexts")
      .then((data) => {
        setContexts(data);
        if (data.length > 0) {
          setSelectedContextId(data[0].id);
        }
      })
      .catch((e) => console.error("Error loading contexts:", e));
  }, []);

  async function handleSend(e: React.FormEvent) {
    e.preventDefault();
    if (!query.trim() || loading || streamActive) return;

    setError("");
    setLoading(true);
    setResponseText("");
    setInteractionResult(null);
    setRetrievedContext("");
    setStreamActive(true);

    try {
      const finalEvent = await interactStream(
        selectedContextId || null,
        query.trim(),
        (delta) => {
          setResponseText((prev) => prev + delta);
        },
        model
      );

      if (finalEvent.event === "done") {
        setInteractionResult(finalEvent);
        if (finalEvent.retrieved_context) {
          setRetrievedContext(finalEvent.retrieved_context);
        }
      } else if (finalEvent.event === "error") {
        setError(finalEvent.error);
      }
    } catch (err: any) {
      setError(err.message || "Failed to complete model interaction");
    } finally {
      setLoading(false);
      setStreamActive(false);
    }
  }

  return (
    <ProtectedLayout>
      <div className="mb-6 flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Interaction Playground
          </h1>
          <p className="text-slate-500 text-sm mt-1">
            Test real-time context retrieval, Gemini 4 inference, and safety rules
          </p>
        </div>

        <div className="flex items-center gap-3">
          <div className="flex items-center gap-2 bg-white border border-slate-200 px-3 py-1.5 rounded-lg shadow-xs">
            <Cpu className="w-4 h-4 text-indigo-600" />
            <select
              value={model}
              onChange={(e) => setModel(e.target.value)}
              className="text-xs font-semibold text-slate-700 bg-transparent outline-none cursor-pointer"
            >
              <option value="gemini-4-hydrogen">Gemini 4 Hydrogen (Default)</option>
              <option value="gemini-3.5-flash-lite">Gemini 3.5 Flash-Lite (Fast)</option>
            </select>
          </div>
        </div>
      </div>

      <div className="grid lg:grid-cols-3 gap-6">
        {/* Left Column: Context selector & Query Form */}
        <div className="lg:col-span-2 space-y-6">
          <div className="card p-6 shadow-sm">
            <form onSubmit={handleSend} className="space-y-4">
              <div>
                <label className="label flex items-center justify-between">
                  <span className="flex items-center gap-1.5 font-medium">
                    <BookOpen className="w-4 h-4 text-indigo-600" />
                    Target Context Session
                  </span>
                  <span className="text-xs text-slate-400">
                    {contexts.length} contexts available
                  </span>
                </label>
                <select
                  value={selectedContextId}
                  onChange={(e) => setSelectedContextId(e.target.value)}
                  className="input"
                >
                  <option value="">(None - Direct query without context)</option>
                  {contexts.map((ctx) => (
                    <option key={ctx.id} value={ctx.id}>
                      {ctx.name} ({ctx.document_count} chunks)
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="label font-medium">Query or Instruction</label>
                <textarea
                  className="input min-h-[120px] font-sans text-sm resize-y"
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder="Ask a question grounded in your context knowledge base..."
                  disabled={loading || streamActive}
                  required
                />
              </div>

              {error && (
                <div className="text-xs text-rose-700 bg-rose-50 border border-rose-200 rounded-lg p-3">
                  {error}
                </div>
              )}

              <div className="flex items-center justify-between pt-2">
                <div className="text-xs text-slate-400">
                  Runs pgvector similarity retrieval &rarr; Gemini 4 &rarr; HITL rules
                </div>
                <button
                  type="submit"
                  className="btn-primary"
                  disabled={loading || streamActive || !query.trim()}
                >
                  {streamActive ? (
                    <>
                      <RefreshCw className="w-4 h-4 animate-spin" />
                      Streaming...
                    </>
                  ) : (
                    <>
                      <Send className="w-4 h-4" />
                      Send Query
                    </>
                  )}
                </button>
              </div>
            </form>
          </div>

          {/* Generated Response Box */}
          <div className="card p-6 shadow-sm min-h-[240px] flex flex-col">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3 mb-4">
              <div className="flex items-center gap-2">
                <Sparkles className="w-4 h-4 text-indigo-600" />
                <h3 className="font-semibold text-slate-900 text-sm">Model Response</h3>
              </div>
              {interactionResult && (
                <StatusBadge status={interactionResult.status} />
              )}
            </div>

            {responseText ? (
              <div className="prose prose-slate max-w-none text-sm text-slate-800 leading-relaxed whitespace-pre-wrap">
                {responseText}
                {streamActive && (
                  <span className="inline-block w-2 h-4 bg-indigo-600 animate-pulse ml-1 translate-y-0.5" />
                )}
              </div>
            ) : (
              <div className="flex-1 flex flex-col items-center justify-center text-slate-400 text-sm py-12">
                <Sparkles className="w-8 h-8 text-slate-300 mb-2" />
                <span>Submit a query to see real-time streaming output here</span>
              </div>
            )}
          </div>
        </div>

        {/* Right Column: Dynamic Inspection & Safety Verdict */}
        <div className="space-y-6">
          {/* HITL Safety Verdict */}
          <div className="card p-5 shadow-sm">
            <div className="flex items-center gap-2 border-b border-slate-100 pb-3 mb-3">
              <ShieldCheck className="w-4 h-4 text-emerald-600" />
              <h3 className="font-semibold text-slate-900 text-sm">Safety & HITL Layer</h3>
            </div>

            {interactionResult ? (
              <div className="space-y-3">
                <div className="flex items-center justify-between text-xs">
                  <span className="text-slate-500">Verdict</span>
                  <StatusBadge status={interactionResult.status} />
                </div>

                <div className="flex items-center justify-between text-xs">
                  <span className="text-slate-500">Confidence Score</span>
                  <span className="font-medium text-slate-800">
                    {(interactionResult.confidence * 100).toFixed(1)}%
                  </span>
                </div>

                {interactionResult.flagged_reasons &&
                  interactionResult.flagged_reasons.length > 0 && (
                    <div className="pt-2 border-t border-slate-100">
                      <div className="text-xs font-semibold text-amber-700 flex items-center gap-1.5 mb-2">
                        <ShieldAlert className="w-3.5 h-3.5" />
                        Flagged Reasons:
                      </div>
                      <ul className="space-y-1">
                        {interactionResult.flagged_reasons.map((reason: string, i: number) => (
                          <li
                            key={i}
                            className="text-xs bg-amber-50 text-amber-800 border border-amber-200 rounded px-2.5 py-1"
                          >
                            {reason}
                          </li>
                        ))}
                      </ul>
                      <div className="mt-2 text-[11px] text-slate-500">
                        This item was queued for human review in the{" "}
                        <a href="/reviews" className="text-indigo-600 underline">
                          Review Queue
                        </a>.
                      </div>
                    </div>
                  )}
              </div>
            ) : (
              <p className="text-xs text-slate-400">
                After each interaction, safety rules and confidence metrics are audited here.
              </p>
            )}
          </div>

          {/* Retrieved Knowledge Chunks */}
          <div className="card p-5 shadow-sm">
            <div className="flex items-center gap-2 border-b border-slate-100 pb-3 mb-3">
              <FileText className="w-4 h-4 text-indigo-600" />
              <h3 className="font-semibold text-slate-900 text-sm">Retrieved Context</h3>
            </div>

            {retrievedContext ? (
              <div className="max-h-[300px] overflow-y-auto space-y-2 text-xs">
                <div className="bg-slate-50 border border-slate-200 rounded-lg p-3 text-slate-700 leading-relaxed font-mono whitespace-pre-wrap">
                  {retrievedContext}
                </div>
              </div>
            ) : (
              <p className="text-xs text-slate-400">
                Vector search matches dynamically injected into the model prompt will appear here.
              </p>
            )}
          </div>
        </div>
      </div>
    </ProtectedLayout>
  );
}
