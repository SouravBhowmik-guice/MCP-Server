"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import ProtectedLayout from "@/components/ProtectedLayout";
import StatCard from "@/components/StatCard";
import StatusBadge from "@/components/StatusBadge";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/utils";

type Stats = {
  total_interactions: number;
  pending_reviews: number;
  approved: number;
  rejected: number;
  edited: number;
  completed: number;
  total_contexts: number;
  total_documents: number;
  flag_breakdown: Record<string, number>;
};

type ReviewItem = {
  id: string;
  interaction_id: string;
  status: string;
  query: string;
  context_name?: string;
  confidence?: number;
  flagged_reasons: string[];
  created_at: string;
};

export default function DashboardPage() {
  const [stats, setStats] = useState<Stats | null>(null);
  const [pending, setPending] = useState<ReviewItem[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      try {
        const [s, p] = await Promise.all([
          api<Stats>("/admin/stats"),
          api<ReviewItem[]>("/reviews?status=pending_review&limit=8"),
        ]);
        setStats(s);
        setPending(p);
      } catch {
        /* auth guard will redirect */
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  return (
    <ProtectedLayout>
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold">Overview</h1>
          <p className="text-slate-500 mt-1">
            System health and review activity at a glance
          </p>
        </div>
        <Link href="/reviews" className="btn-primary">
          Review queue →
        </Link>
      </div>

      {loading ? (
        <div className="text-slate-500">Loading…</div>
      ) : (
        stats && (
          <>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-8">
              <StatCard
                label="Pending reviews"
                value={stats.pending_reviews}
                tone="amber"
              />
              <StatCard
                label="Total interactions"
                value={stats.total_interactions}
                tone="brand"
              />
              <StatCard label="Approved" value={stats.approved} tone="emerald" />
              <StatCard label="Rejected" value={stats.rejected} tone="rose" />
              <StatCard
                label="Contexts"
                value={stats.total_contexts}
                tone="default"
              />
              <StatCard
                label="Indexed documents"
                value={stats.total_documents}
                tone="default"
              />
            </div>

            <div className="grid md:grid-cols-3 gap-6">
              <div className="md:col-span-2 card p-5">
                <h2 className="font-semibold mb-4">Awaiting review</h2>
                {pending.length === 0 ? (
                  <p className="text-slate-500 text-sm">
                    No interactions currently awaiting review.
                  </p>
                ) : (
                  <ul className="divide-y divide-slate-100">
                    {pending.map((item) => (
                      <li key={item.id} className="py-3">
                        <Link
                          href={`/reviews/${item.id}`}
                          className="flex items-start justify-between gap-4 group"
                        >
                          <div className="min-w-0">
                            <p className="text-sm font-medium text-slate-800 group-hover:text-brand-600 truncate">
                              {item.query}
                            </p>
                            <p className="text-xs text-slate-500 mt-1">
                              {item.context_name} · {formatDate(item.created_at)}
                            </p>
                          </div>
                          <StatusBadge status={item.status} />
                        </Link>
                      </li>
                    ))}
                  </ul>
                )}
              </div>

              <div className="card p-5">
                <h2 className="font-semibold mb-4">Flag reasons</h2>
                {Object.keys(stats.flag_breakdown).length === 0 ? (
                  <p className="text-slate-500 text-sm">No flags recorded.</p>
                ) : (
                  <ul className="space-y-2">
                    {Object.entries(stats.flag_breakdown).map(([reason, count]) => (
                      <li
                        key={reason}
                        className="flex items-center justify-between text-sm"
                      >
                        <span className="text-slate-600">{reason}</span>
                        <span className="badge bg-brand-50 text-brand-700 border-brand-200">
                          {count}
                        </span>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </div>
          </>
        )
      )}
    </ProtectedLayout>
  );
}