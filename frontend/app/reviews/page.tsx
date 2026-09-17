"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import ProtectedLayout from "@/components/ProtectedLayout";
import StatusBadge from "@/components/StatusBadge";
import { api } from "@/lib/api";
import { formatDate, shortId } from "@/lib/utils";

type ReviewItem = {
  id: string;
  interaction_id: string;
  status: string;
  query: string;
  model_response?: string;
  context_name?: string;
  confidence?: number;
  flagged_reasons: string[];
  created_at: string;
  escalated: boolean;
};

const FILTERS = [
  { value: "pending_review", label: "Pending" },
  { value: "approved", label: "Approved" },
  { value: "rejected", label: "Rejected" },
  { value: "edited", label: "Edited" },
];

export default function ReviewsPage() {
  const [items, setItems] = useState<ReviewItem[]>([]);
  const [filter, setFilter] = useState("pending_review");
  const [escalatedOnly, setEscalatedOnly] = useState(false);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    const esc = escalatedOnly ? "&escalated=true" : "";
    api<ReviewItem[]>(`/reviews?status=${filter}${esc}&limit=100`)
      .then(setItems)
      .catch(() => setItems([]))
      .finally(() => setLoading(false));
  }, [filter, escalatedOnly]);

  return (
    <ProtectedLayout>
      <div className="mb-6">
        <h1 className="text-2xl font-bold">Review Queue</h1>
        <p className="text-slate-500 mt-1">
          Flagged interactions requiring human review
        </p>
      </div>

      <div className="flex gap-2 mb-6">
        {FILTERS.map((f) => (
          <button
            key={f.value}
            onClick={() => setFilter(f.value)}
            className={`px-4 py-2 rounded-lg text-sm font-medium border ${
              filter === f.value
                ? "bg-brand-600 text-white border-brand-600"
                : "bg-white text-slate-600 border-slate-300 hover:bg-slate-50"
            }`}
          >
            {f.label}
          </button>
        ))}
        <button
          onClick={() => setEscalatedOnly((v) => !v)}
          className={`px-4 py-2 rounded-lg text-sm font-medium border ml-auto ${
            escalatedOnly
              ? "bg-purple-600 text-white border-purple-600"
              : "bg-white text-slate-600 border-slate-300 hover:bg-slate-50"
          }`}
          title="Reviews escalated to a senior reviewer / SME"
        >
          {escalatedOnly ? "▲ Escalated only" : "Escalated"}
        </button>
      </div>

      {loading ? (
        <div className="text-slate-500">Loading…</div>
      ) : items.length === 0 ? (
        <div className="card p-8 text-center text-slate-500">
          No {filter.replace("_", " ")} items
          {escalatedOnly ? " (escalated)" : ""}.
        </div>
      ) : (
        <div className="card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="bg-slate-50 text-left text-slate-500 border-b border-slate-200">
                  <th className="px-4 py-3 font-medium">Query</th>
                  <th className="px-4 py-3 font-medium">Context</th>
                  <th className="px-4 py-3 font-medium">Flags</th>
                  <th className="px-4 py-3 font-medium">Confidence</th>
                  <th className="px-4 py-3 font-medium">Created</th>
                  <th className="px-4 py-3 font-medium">Status</th>
                  <th className="px-4 py-3 font-medium"></th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {items.map((item) => (
                  <tr key={item.id} className="hover:bg-slate-50">
                    <td className="px-4 py-3 max-w-[260px] truncate font-medium text-slate-800">
                      {item.query}
                    </td>
                    <td className="px-4 py-3 text-slate-500">
                      {item.context_name || "—"}
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex flex-wrap gap-1">
                        {(item.flagged_reasons || []).slice(0, 2).map((r, i) => (
                          <span
                            key={i}
                            className="badge bg-amber-50 text-amber-700 border-amber-200"
                          >
                            {String(r).split(":").slice(-1)[0].trim().slice(0, 18)}
                          </span>
                        ))}
                        {(item.flagged_reasons || []).length > 2 && (
                          <span className="badge bg-slate-100 text-slate-500 border-slate-200">
                            +{(item.flagged_reasons || []).length - 2}
                          </span>
                        )}
                      </div>
                    </td>
                    <td className="px-4 py-3 text-slate-600">
                      {item.confidence?.toFixed(2) ?? "—"}
                    </td>
                    <td className="px-4 py-3 text-slate-500">
                      {formatDate(item.created_at)}
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-2">
                        <StatusBadge status={item.status} />
                        {item.escalated && (
                          <span
                            className="badge bg-purple-100 text-purple-800 border-purple-200"
                            title={
                              (item.escalated_to
                                ? `Escalated to ${item.escalated_to}`
                                : "Escalated to senior reviewer") +
                              (item.escalation_note
                                ? ` — ${item.escalation_note}`
                                : "")
                            }
                          >
                            Escalated
                          </span>
                        )}
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <Link
                        href={`/reviews/${item.id}`}
                        className="text-brand-600 hover:text-brand-700 font-medium"
                      >
                        Review →
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </ProtectedLayout>
  );
}