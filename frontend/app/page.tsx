"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import ProtectedLayout from "@/components/ProtectedLayout";
import StatCard from "@/components/StatCard";
import StatusBadge from "@/components/StatusBadge";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/utils";
import {
  MessageSquare,
  ShieldCheck,
  FolderGit2,
  AlertTriangle,
  ArrowRight,
  Clock,
  Sparkles,
} from "lucide-react";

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
        const [p, s] = await Promise.all([
          api<ReviewItem[]>("/reviews?status=pending_review&limit=8"),
          api<Stats>("/admin/stats"),
        ]);
        setPending(p);
        setStats(s);
      } catch (err) {
        console.error("Failed to load dashboard data:", err);
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  return (
    <ProtectedLayout>
      {/* Welcome banner & primary action */}
      <div className="bg-linear-to-r from-indigo-900 to-indigo-800 rounded-2xl p-6 sm:p-8 text-white mb-8 shadow-sm flex flex-col md:flex-row md:items-center justify-between gap-6">
        <div>
          <div className="inline-flex items-center gap-2 bg-indigo-500/20 text-indigo-200 px-3 py-1 rounded-full text-xs font-medium mb-3 border border-indigo-500/30">
            <Sparkles className="w-3.5 h-3.5" />
            Gemini 4 Hydrogen Active
          </div>
          <h1 className="text-2xl sm:text-3xl font-bold tracking-tight">
            Personal Context & Safety Gateway
          </h1>
          <p className="text-indigo-200 text-sm mt-2 max-w-xl leading-relaxed">
            Dynamic vector retrieval with pgvector, real-time Gemini inference, and human-in-the-loop verification.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <Link
            href="/playground"
            className="inline-flex items-center gap-2 bg-white text-indigo-900 hover:bg-indigo-50 px-5 py-2.5 rounded-xl font-semibold text-sm transition-all shadow-sm"
          >
            <MessageSquare className="w-4 h-4 text-indigo-600" />
            Open Playground
          </Link>
          <Link
            href="/reviews"
            className="inline-flex items-center gap-2 bg-indigo-700/60 hover:bg-indigo-700 text-white px-4 py-2.5 rounded-xl font-medium text-sm border border-indigo-500/40 transition-colors"
          >
            <ShieldCheck className="w-4 h-4" />
            Review Queue
          </Link>
        </div>
      </div>

      {loading ? (
        <div className="flex items-center justify-center py-16 text-slate-400 text-sm">
          Loading metrics...
        </div>
      ) : (
        <>
          {/* Key metrics grid */}
          {stats && (
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-8">
              <StatCard
                label="Pending Reviews"
                value={stats.pending_reviews}
                tone={stats.pending_reviews > 0 ? "amber" : "default"}
              />
              <StatCard
                label="Total Interactions"
                value={stats.total_interactions}
                tone="brand"
              />
              <StatCard
                label="Approved by Reviewer"
                value={stats.approved}
                tone="emerald"
              />
              <StatCard
                label="Indexed Context Chunks"
                value={stats.total_documents}
                tone="default"
              />
            </div>
          )}

          <div className="grid lg:grid-cols-3 gap-6">
            {/* Awaiting Review List */}
            <div className="lg:col-span-2 card p-6 shadow-sm">
              <div className="flex items-center justify-between mb-5 border-b border-slate-100 pb-3">
                <div className="flex items-center gap-2">
                  <Clock className="w-4 h-4 text-amber-600" />
                  <h2 className="font-semibold text-slate-900 text-base">Awaiting Review</h2>
                </div>
                <Link
                  href="/reviews"
                  className="text-xs font-medium text-indigo-600 hover:text-indigo-700 flex items-center gap-1"
                >
                  View all <ArrowRight className="w-3.5 h-3.5" />
                </Link>
              </div>

              {pending.length === 0 ? (
                <div className="py-12 text-center text-slate-400 text-sm">
                  <ShieldCheck className="w-10 h-10 text-emerald-400 mx-auto mb-2 opacity-80" />
                  No interactions currently awaiting review. All clear!
                </div>
              ) : (
                <ul className="divide-y divide-slate-100">
                  {pending.map((item) => (
                    <li key={item.id} className="py-3.5 first:pt-0 last:pb-0">
                      <Link
                        href={`/reviews/${item.id}`}
                        className="flex items-start justify-between gap-4 group"
                      >
                        <div className="min-w-0 flex-1">
                          <p className="text-sm font-medium text-slate-800 group-hover:text-indigo-600 truncate transition-colors">
                            {item.query}
                          </p>
                          <div className="flex items-center gap-2 text-xs text-slate-400 mt-1">
                            <span>{item.context_name || "Direct Query"}</span>
                            <span>&bull;</span>
                            <span>{formatDate(item.created_at)}</span>
                            {item.flagged_reasons?.length > 0 && (
                              <>
                                <span>&bull;</span>
                                <span className="text-amber-700 font-medium truncate max-w-[200px]">
                                  {item.flagged_reasons[0]}
                                </span>
                              </>
                            )}
                          </div>
                        </div>
                        <StatusBadge status={item.status} />
                      </Link>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            {/* Quick Insights / Flags */}
            <div className="space-y-6">
              <div className="card p-6 shadow-sm">
                <div className="flex items-center gap-2 border-b border-slate-100 pb-3 mb-4">
                  <AlertTriangle className="w-4 h-4 text-slate-600" />
                  <h2 className="font-semibold text-slate-900 text-sm">Triggered Rule Breakdown</h2>
                </div>

                {!stats || Object.keys(stats.flag_breakdown).length === 0 ? (
                  <p className="text-xs text-slate-400 py-4 text-center">
                    No safety flags recorded yet.
                  </p>
                ) : (
                  <ul className="space-y-2.5">
                    {Object.entries(stats.flag_breakdown).map(([reason, count]) => (
                      <li
                        key={reason}
                        className="flex items-center justify-between text-xs p-2 rounded-lg bg-slate-50 border border-slate-100"
                      >
                        <span className="text-slate-700 font-medium truncate max-w-[200px]" title={reason}>
                          {reason}
                        </span>
                        <span className="bg-white px-2 py-0.5 rounded border border-slate-200 font-semibold text-slate-800">
                          {count}
                        </span>
                      </li>
                    ))}
                  </ul>
                )}
              </div>

              {/* Quick Links */}
              <div className="card p-6 shadow-sm">
                <h3 className="font-semibold text-slate-900 text-sm mb-3">Quick Navigation</h3>
                <div className="space-y-2">
                  <Link
                    href="/contexts"
                    className="flex items-center justify-between p-2.5 rounded-lg border border-slate-200 hover:border-indigo-300 hover:bg-indigo-50/50 transition-colors group text-xs font-medium text-slate-700"
                  >
                    <span className="flex items-center gap-2">
                      <FolderGit2 className="w-4 h-4 text-indigo-600" />
                      Manage Context Knowledge
                    </span>
                    <ArrowRight className="w-3.5 h-3.5 text-slate-400 group-hover:text-indigo-600" />
                  </Link>

                  <Link
                    href="/audit"
                    className="flex items-center justify-between p-2.5 rounded-lg border border-slate-200 hover:border-indigo-300 hover:bg-indigo-50/50 transition-colors group text-xs font-medium text-slate-700"
                  >
                    <span className="flex items-center gap-2">
                      <ShieldCheck className="w-4 h-4 text-emerald-600" />
                      View Audit Log
                    </span>
                    <ArrowRight className="w-3.5 h-3.5 text-slate-400 group-hover:text-indigo-600" />
                  </Link>
                </div>
              </div>
            </div>
          </div>
        </>
      )}
    </ProtectedLayout>
  );
}
