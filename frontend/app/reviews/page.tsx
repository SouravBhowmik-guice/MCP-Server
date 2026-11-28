"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import ProtectedLayout from "@/components/ProtectedLayout";
import StatusBadge from "@/components/StatusBadge";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/utils";
import {
  ShieldAlert,
  ArrowRight,
  Filter,
  AlertCircle,
  Inbox,
} from "lucide-react";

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
  escalated_to?: string;
  escalation_note?: string;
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
      <div className="mb-6 flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Safety Review Queue
          </h1>
          <p className="text-slate-500 text-sm mt-1">
            Human-in-the-loop oversight for model responses flagged by safety rules
          </p>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-2 mb-6">
        <div className="flex items-center gap-1 bg-white border border-slate-200 rounded-lg p-1 shadow-2xs">
          {FILTERS.map((f) => (
            <button
              key={f.value}
              onClick={() => setFilter(f.value)}
              className={`px-3 py-1.5 rounded-md text-xs font-semibold transition-colors ${
                filter === f.value
                  ? "bg-indigo-600 text-white shadow-2xs"
                  : "text-slate-600 hover:text-slate-900 hover:bg-slate-100"
              }`}
            >
              {f.label}
            </button>
          ))}
        </div>

        <button
          onClick={() => setEscalatedOnly((v) => !v)}
          className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold border transition-colors ml-auto ${
            escalatedOnly
              ? "bg-purple-50 text-purple-700 border-purple-300"
              : "bg-white text-slate-600 border-slate-200 hover:bg-slate-50"
          }`}
          title="Filter to reviews escalated to senior review"
        >
          <AlertCircle className="w-3.5 h-3.5 text-purple-600" />
          <span>{escalatedOnly ? "Escalated Only" : "Filter Escalated"}</span>
        </button>
      </div>

      {loading ? (
        <div className="flex items-center justify-center py-20 text-slate-400 text-sm">
          Loading review queue...
        </div>
      ) : items.length === 0 ? (
        <div className="card p-12 text-center text-slate-400 shadow-sm">
          <Inbox className="w-10 h-10 text-slate-300 mx-auto mb-3" />
          <h3 className="font-semibold text-slate-700 text-base mb-1">
            No {filter.replace("_", " ")} items
          </h3>
          <p className="text-xs text-slate-400">
            {escalatedOnly
              ? "No escalated reviews found in this filter."
              : "All model interactions are clean or resolved."}
          </p>
        </div>
      ) : (
        <div className="card overflow-hidden shadow-sm">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="bg-slate-50/75 border-b border-slate-200 text-slate-500 text-xs uppercase tracking-wider font-semibold">
                  <th className="px-5 py-3">Query</th>
                  <th className="px-5 py-3">Context</th>
                  <th className="px-5 py-3">Triggered Flags</th>
                  <th className="px-5 py-3">Confidence</th>
                  <th className="px-5 py-3">Created</th>
                  <th className="px-5 py-3">Status</th>
                  <th className="px-5 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {items.map((item) => (
                  <tr key={item.id} className="hover:bg-slate-50/80 transition-colors">
                    <td className="px-5 py-4 max-w-[280px]">
                      <div className="font-medium text-slate-900 truncate" title={item.query}>
                        {item.query}
                      </div>
                    </td>
                    <td className="px-5 py-4 text-xs text-slate-500 whitespace-nowrap">
                      {item.context_name || "Direct Query"}
                    </td>
                    <td className="px-5 py-4">
                      <div className="flex flex-wrap gap-1 max-w-[260px]">
                        {(item.flagged_reasons || []).slice(0, 2).map((r, i) => (
                          <span
                            key={i}
                            className="inline-flex items-center px-2 py-0.5 rounded text-[11px] font-medium bg-amber-50 text-amber-800 border border-amber-200"
                            title={r}
                          >
                            {r.length > 28 ? r.slice(0, 28) + "…" : r}
                          </span>
                        ))}
                        {(item.flagged_reasons || []).length > 2 && (
                          <span className="inline-flex items-center px-1.5 py-0.5 rounded text-[11px] font-medium bg-slate-100 text-slate-600">
                            +{(item.flagged_reasons || []).length - 2}
                          </span>
                        )}
                      </div>
                    </td>
                    <td className="px-5 py-4 text-xs font-mono text-slate-600 whitespace-nowrap">
                      {item.confidence !== undefined && item.confidence !== null
                        ? (item.confidence * 100).toFixed(1) + "%"
                        : "—"}
                    </td>
                    <td className="px-5 py-4 text-xs text-slate-400 whitespace-nowrap">
                      {formatDate(item.created_at)}
                    </td>
                    <td className="px-5 py-4 whitespace-nowrap">
                      <div className="flex items-center gap-2">
                        <StatusBadge status={item.status} />
                        {item.escalated && (
                          <span
                            className="inline-flex items-center px-2 py-0.5 rounded text-[10px] font-semibold bg-purple-100 text-purple-800 border border-purple-200"
                            title={
                              item.escalation_note
                                ? `Escalated: ${item.escalation_note}`
                                : "Escalated for senior review"
                            }
                          >
                            Escalated
                          </span>
                        )}
                      </div>
                    </td>
                    <td className="px-5 py-4 text-right whitespace-nowrap">
                      <Link
                        href={`/reviews/${item.id}`}
                        className="inline-flex items-center gap-1 text-xs font-semibold text-indigo-600 hover:text-indigo-800"
                      >
                        <span>Review</span>
                        <ArrowRight className="w-3.5 h-3.5" />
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
