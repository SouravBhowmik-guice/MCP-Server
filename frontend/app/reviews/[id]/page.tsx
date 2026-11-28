"use client";

import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import ProtectedLayout from "@/components/ProtectedLayout";
import StatusBadge from "@/components/StatusBadge";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/utils";
import {
  ArrowLeft,
  CheckCircle2,
  XCircle,
  Edit3,
  AlertTriangle,
  Send,
  ShieldAlert,
} from "lucide-react";

type ReviewDetail = {
  id: string;
  interaction_id: string;
  status: string;
  created_at: string;
  query: string;
  retrieved_context?: string;
  model_response?: string;
  confidence?: number;
  flagged_reasons: string[];
  context_name?: string;
  decision?: string;
  reviewed_by?: string;
  notes?: string;
  edited_response?: string;
  reviewed_at?: string;
  escalated: boolean;
  escalated_at?: string;
  escalated_to?: string;
  escalation_note?: string;
};

export default function ReviewDetailPage() {
  const params = useParams();
  const router = useRouter();
  const reviewId = params.id as string;

  const [review, setReview] = useState<ReviewDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [editMode, setEditMode] = useState(false);
  const [editedResponse, setEditedResponse] = useState("");
  const [notes, setNotes] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [escalateMode, setEscalateMode] = useState(false);
  const [escalateTo, setEscalateTo] = useState("");

  useEffect(() => {
    api<ReviewDetail>(`/reviews/${reviewId}`)
      .then((data) => {
        setReview(data);
        if (data.model_response) {
          setEditedResponse(data.edited_response || data.model_response);
        }
      })
      .catch(() => setReview(null))
      .finally(() => setLoading(false));
  }, [reviewId]);

  async function decide(action: "approve" | "reject" | "edit") {
    setError("");
    setBusy(true);
    try {
      await api(`/reviews/${reviewId}`, {
        method: "POST",
        body: {
          decision: action,
          edited_response: action === "edit" ? editedResponse : undefined,
          notes: notes || undefined,
        },
      });
      router.push("/reviews");
      router.refresh();
    } catch (err: any) {
      setError(err?.detail || err?.message || "Action failed");
    } finally {
      setBusy(false);
    }
  }

  async function escalate() {
    setError("");
    setBusy(true);
    try {
      await api(`/reviews/${reviewId}/escalate`, {
        method: "POST",
        body: {
          note: notes || undefined,
          escalated_to: escalateTo || undefined,
        },
      });
      setEscalateMode(false);
      const updated = await api<ReviewDetail>(`/reviews/${reviewId}`);
      setReview(updated);
      setNotes("");
      setEscalateTo("");
    } catch (err: any) {
      setError(err?.detail || err?.message || "Escalation failed");
    } finally {
      setBusy(false);
    }
  }

  if (loading) {
    return (
      <ProtectedLayout>
        <div className="flex items-center justify-center py-24 text-slate-400 text-sm">
          Loading review ticket...
        </div>
      </ProtectedLayout>
    );
  }

  if (!review) {
    return (
      <ProtectedLayout>
        <div className="card p-12 text-center text-slate-500 shadow-sm">
          Review ticket not found.
        </div>
      </ProtectedLayout>
    );
  }

  const decided = Boolean(review.decision);

  return (
    <ProtectedLayout>
      <button
        onClick={() => router.back()}
        className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-500 hover:text-slate-800 mb-6 transition-colors"
      >
        <ArrowLeft className="w-3.5 h-3.5" />
        <span>Back to Queue</span>
      </button>

      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-8">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Review Interaction Ticket
          </h1>
          <p className="text-slate-500 text-sm mt-1">
            {review.context_name || "Direct Query"} &bull; Created {formatDate(review.created_at)}
          </p>
          {review.escalated && (
            <span className="inline-flex items-center gap-1.5 text-xs font-semibold bg-purple-100 text-purple-800 border border-purple-200 px-2.5 py-1 rounded-md mt-2">
              <ShieldAlert className="w-3.5 h-3.5" />
              Escalated {review.escalated_to ? `to ${review.escalated_to}` : "to senior review"}
              {review.escalation_note ? ` — "${review.escalation_note}"` : ""}
            </span>
          )}
        </div>
        <StatusBadge status={review.status} />
      </div>

      <div className="grid lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 space-y-6">
          {/* User query */}
          <div className="card p-6 shadow-sm">
            <h2 className="text-xs font-bold text-slate-400 uppercase tracking-wider mb-2">
              Original User Prompt
            </h2>
            <p className="text-slate-900 font-medium text-base whitespace-pre-wrap leading-relaxed">
              {review.query}
            </p>
          </div>

          {/* Retrieved context */}
          {review.retrieved_context && (
            <div className="card p-6 shadow-sm">
              <h2 className="text-xs font-bold text-slate-400 uppercase tracking-wider mb-2">
                Injected Knowledge Context
              </h2>
              <div className="bg-slate-50 border border-slate-200 rounded-lg p-3 text-xs font-mono text-slate-700 leading-relaxed max-h-[220px] overflow-y-auto whitespace-pre-wrap">
                {review.retrieved_context}
              </div>
            </div>
          )}

          {/* Model response */}
          <div className="card p-6 shadow-sm">
            <div className="flex items-center justify-between mb-3">
              <h2 className="text-xs font-bold text-slate-400 uppercase tracking-wider">
                Proposed Model Response
              </h2>
              {!decided && (
                <button
                  type="button"
                  onClick={() => setEditMode((v) => !v)}
                  className="text-xs font-semibold text-indigo-600 hover:text-indigo-800 flex items-center gap-1"
                >
                  <Edit3 className="w-3.5 h-3.5" />
                  <span>{editMode ? "Cancel edit" : "Edit response"}</span>
                </button>
              )}
            </div>

            {editMode ? (
              <div className="space-y-3">
                <textarea
                  className="input min-h-[180px] font-sans text-sm"
                  value={editedResponse}
                  onChange={(e) => setEditedResponse(e.target.value)}
                  placeholder="Modify the model response to fix safety or factual issues..."
                />
                <p className="text-xs text-slate-400">
                  Editing replaces the response released to the user and marks status as "Edited".
                </p>
              </div>
            ) : (
              <div className="text-sm text-slate-800 whitespace-pre-wrap leading-relaxed bg-slate-50/50 p-4 rounded-lg border border-slate-100">
                {review.edited_response || review.model_response}
              </div>
            )}
          </div>

          {/* Review notes */}
          <div className="card p-6 shadow-sm">
            <h2 className="text-xs font-bold text-slate-400 uppercase tracking-wider mb-2">
              Reviewer Audit Notes
            </h2>
            <textarea
              className="input min-h-[90px] text-sm"
              placeholder="Document your safety judgment or rationale for this audit record..."
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              disabled={decided}
            />
          </div>
        </div>

        <div className="space-y-6">
          {/* Why flagged */}
          <div className="card p-5 shadow-sm">
            <h2 className="text-xs font-bold text-slate-400 uppercase tracking-wider mb-3">
              Flagged Triggers
            </h2>
            <ul className="space-y-2">
              {(review.flagged_reasons || []).map((reason, i) => (
                <li
                  key={i}
                  className="text-xs bg-amber-50 border border-amber-200 text-amber-900 rounded-lg p-2.5 leading-snug"
                >
                  {reason}
                </li>
              ))}
              {(!review.flagged_reasons || review.flagged_reasons.length === 0) && (
                <li className="text-xs text-slate-400 italic">No specific rule flags triggered.</li>
              )}
            </ul>

            <div className="mt-4 pt-4 border-t border-slate-100 flex items-center justify-between text-xs">
              <span className="text-slate-500">Confidence Score:</span>
              <span className="font-mono font-semibold text-slate-800">
                {review.confidence !== undefined && review.confidence !== null
                  ? (review.confidence * 100).toFixed(1) + "%"
                  : "N/A"}
              </span>
            </div>
          </div>

          {/* Decision actions */}
          <div className="card p-5 shadow-sm">
            <h2 className="text-xs font-bold text-slate-400 uppercase tracking-wider mb-4">
              Reviewer Decision
            </h2>

            {decided ? (
              <div className="space-y-2 text-xs">
                <div>
                  <span className="text-slate-500">Decided by: </span>
                  <span className="font-semibold text-slate-800">{review.reviewed_by}</span>
                </div>
                <div>
                  <span className="text-slate-500">Decision: </span>
                  <span className="font-semibold capitalize text-slate-800">{review.decision}</span>
                </div>
                {review.reviewed_at && (
                  <div>
                    <span className="text-slate-500">Timestamp: </span>
                    <span className="text-slate-600">{formatDate(review.reviewed_at)}</span>
                  </div>
                )}
              </div>
            ) : (
              <div className="space-y-3">
                {error && (
                  <div className="text-xs text-rose-700 bg-rose-50 border border-rose-200 rounded-lg p-3">
                    {error}
                  </div>
                )}

                {editMode ? (
                  <button
                    className="btn-primary w-full flex items-center justify-center gap-2"
                    disabled={busy || !editedResponse.trim()}
                    onClick={() => decide("edit")}
                  >
                    <CheckCircle2 className="w-4 h-4" />
                    <span>Save Edit & Approve</span>
                  </button>
                ) : (
                  <>
                    <button
                      className="btn-success w-full flex items-center justify-center gap-2"
                      disabled={busy}
                      onClick={() => decide("approve")}
                    >
                      <CheckCircle2 className="w-4 h-4" />
                      <span>Approve Response</span>
                    </button>

                    <button
                      className="btn-danger w-full flex items-center justify-center gap-2"
                      disabled={busy}
                      onClick={() => decide("reject")}
                    >
                      <XCircle className="w-4 h-4" />
                      <span>Reject & Block</span>
                    </button>
                  </>
                )}

                {!escalateMode ? (
                  <button
                    className="w-full text-xs font-semibold text-purple-700 hover:text-purple-900 border border-purple-200 hover:bg-purple-50 py-2 rounded-lg transition-colors mt-2"
                    disabled={busy}
                    onClick={() => setEscalateMode(true)}
                  >
                    Escalate to Senior SME &rarr;
                  </button>
                ) : (
                  <div className="pt-3 border-t border-slate-100 space-y-2">
                    <label className="label text-xs">Escalate to Role or Email</label>
                    <input
                      className="input text-xs"
                      placeholder="e.g. Lead Reviewer, Safety SME"
                      value={escalateTo}
                      onChange={(e) => setEscalateTo(e.target.value)}
                    />
                    <div className="flex gap-2 pt-1">
                      <button
                        className="btn-secondary flex-1 text-xs"
                        onClick={() => setEscalateMode(false)}
                      >
                        Cancel
                      </button>
                      <button
                        className="btn-primary flex-1 text-xs"
                        disabled={busy}
                        onClick={escalate}
                      >
                        Submit
                      </button>
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      </div>
    </ProtectedLayout>
  );
}
