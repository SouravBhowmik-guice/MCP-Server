"use client";

import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import ProtectedLayout from "@/components/ProtectedLayout";
import StatusBadge from "@/components/StatusBadge";
import { api, ApiError } from "@/lib/api";
import { formatDate } from "@/lib/utils";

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
      .then(setReview)
      .catch(() => setReview(null))
      .finally(() => setLoading(false));
  }, [reviewId]);

  async function decide(action: "approve" | "reject" | "edit") {
    setError("");
    setBusy(true);
    try {
      const body =
        action === "edit"
          ? { edited_response: editedResponse, notes: notes || undefined }
          : { notes: notes || undefined };
      await api(`/reviews/${reviewId}/${action}`, {
        method: "POST",
        body: notes || action === "edit" ? body : undefined,
      });
      router.push("/reviews");
      router.refresh();
    } catch (err: any) {
      setError(err?.detail || "Action failed");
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
      setError(err?.detail || "Escalation failed");
    } finally {
      setBusy(false);
    }
  }

  if (loading) {
    return (
      <ProtectedLayout>
        <div className="text-slate-500">Loading…</div>
      </ProtectedLayout>
    );
  }

  if (!review) {
    return (
      <ProtectedLayout>
        <div className="text-slate-500">Review not found.</div>
      </ProtectedLayout>
    );
  }

  const decided = !!review.decision;

  return (
    <ProtectedLayout>
      <button
        onClick={() => router.back()}
        className="text-sm text-slate-500 hover:text-slate-700 mb-4"
      >
        ← Back to queue
      </button>

      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold">Review interaction</h1>
          <p className="text-slate-500 mt-1">
            {review.context_name} · Created {formatDate(review.created_at)}
          </p>
          {review.escalated && (
            <span className="badge bg-purple-100 text-purple-800 border-purple-200 mt-2 inline-block">
              Escalated
              {review.escalated_to ? ` to ${review.escalated_to}` : " to senior reviewer"}
              {review.escalation_note ? ` — ${review.escalation_note}` : ""}
            </span>
          )}
        </div>
        <StatusBadge status={review.status} />
      </div>

      <div className="grid lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 space-y-6">
          {/* User query */}
          <div className="card p-5">
            <h2 className="font-semibold mb-2 text-slate-500 text-sm uppercase tracking-wide">
              User query
            </h2>
            <p className="text-slate-800 whitespace-pre-wrap">{review.query}</p>
          </div>

          {/* Retrieved context */}
          {review.retrieved_context && (
            <div className="card p-5">
              <h2 className="font-semibold mb-2 text-slate-500 text-sm uppercase tracking-wide">
                Retrieved context
              </h2>
              <p className="text-slate-700 whitespace-pre-wrap text-sm leading-relaxed line-clamp-6">
                {review.retrieved_context}
              </p>
            </div>
          )}

          {/* Model response */}
          <div className="card p-5">
            <h2 className="font-semibold mb-2 text-slate-500 text-sm uppercase tracking-wide">
              Model response
            </h2>
            {editMode ? (
              <textarea
                className="input min-h-[160px]"
                value={editedResponse}
                onChange={(e) => setEditedResponse(e.target.value)}
              />
            ) : (
              <p className="text-slate-800 whitespace-pre-wrap">
                {review.edited_response || review.model_response}
              </p>
            )}
          </div>

          {/* Review notes */}
          <div className="card p-5">
            <h2 className="font-semibold mb-2 text-slate-500 text-sm uppercase tracking-wide">
              Reviewer notes
            </h2>
            <textarea
              className="input min-h-[80px]"
              placeholder="Add notes for the audit trail…"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              disabled={decided}
            />
          </div>
        </div>

        <div className="space-y-6">
          {/* Flag reasons */}
          <div className="card p-5">
            <h2 className="font-semibold mb-3 text-slate-500 text-sm uppercase tracking-wide">
              Why flagged
            </h2>
            <ul className="space-y-2">
              {(review.flagged_reasons || []).map((r, i) => (
                <li
                  key={i}
                  className="text-sm bg-amber-50 border border-amber-200 text-amber-800 rounded-lg px-3 py-2"
                >
                  {String(r)}
                </li>
              ))}
              {(review.flagged_reasons || []).length === 0 && (
                <li className="text-sm text-slate-500">No flags</li>
              )}
            </ul>
            <div className="mt-4 pt-4 border-t border-slate-100">
              <div className="text-sm text-slate-600">
                Confidence:{" "}
                <span className="font-medium">
                  {review.confidence?.toFixed(2) ?? "—"}
                </span>
              </div>
            </div>
          </div>

          {/* Decision panel */}
          <div className="card p-5">
            <h2 className="font-semibold mb-4">Decision</h2>
            {decided ? (
              <div>
                <div className="text-sm">
                  <span className="text-slate-500">Decided by:</span>{" "}
                  <span className="font-medium">{review.reviewed_by}</span>
                </div>
                <div className="mt-2">
                  <StatusBadge status={review.status} />
                </div>
              </div>
            ) : (
              <div className="space-y-3">
                {error && (
                  <div className="text-sm text-rose-600 bg-rose-50 border border-rose-200 rounded-lg px-3 py-2">
                    {error}
                  </div>
                )}
                <button
                  className="btn-success w-full"
                  disabled={busy}
                  onClick={() => decide("approve")}
                >
                  Approve
                </button>
                <button
                  className="btn-danger w-full"
                  disabled={busy}
                  onClick={() => decide("reject")}
                >
                  Reject
                </button>
                {!editMode ? (
                  <button
                    className="btn-secondary w-full"
                    disabled={busy}
                    onClick={() => {
                      setEditedResponse(review.model_response || "");
                      setEditMode(true);
                    }}
                  >
                    Edit & approve
                  </button>
                ) : (
                  <div className="space-y-2">
                    <button
                      className="btn-primary w-full"
                      disabled={busy || !editedResponse.trim()}
                      onClick={() => decide("edit")}
                    >
                      Approve edited response
                    </button>
                    <button
                      className="btn-secondary w-full"
                      disabled={busy}
                      onClick={() => setEditMode(false)}
                    >
                      Cancel edit
                    </button>
                  </div>
                )}

                {!review.escalated ? (
                  <button
                    className="btn-secondary w-full border-purple-300 text-purple-700 hover:bg-purple-50"
                    disabled={busy}
                    onClick={() => setEscalateMode(true)}
                  >
                    ⚠ Escalate to senior reviewer
                  </button>
                ) : (
                  <div className="text-xs text-slate-500">
                    Escalated{" "}
                    {review.escalated_at ? formatDate(review.escalated_at) : ""}
                    {review.escalated_to ? ` → ${review.escalated_to}` : ""}.
                  </div>
                )}

                {escalateMode && (
                  <div className="space-y-2 border-t border-slate-100 pt-3">
                    <input
                      className="input"
                      placeholder="Escalate to (name / email)"
                      value={escalateTo}
                      onChange={(e) => setEscalateTo(e.target.value)}
                    />
                    <button
                      className="btn-danger w-full"
                      disabled={busy}
                      onClick={escalate}
                    >
                      Confirm escalation
                    </button>
                    <button
                      className="btn-secondary w-full"
                      disabled={busy}
                      onClick={() => setEscalateMode(false)}
                    >
                      Cancel
                    </button>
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