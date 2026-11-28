"use client";

import { useEffect, useState } from "react";
import ProtectedLayout from "@/components/ProtectedLayout";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/utils";
import { Shield, FileClock, Filter, User } from "lucide-react";

type AuditItem = {
  id: string;
  user_id?: string;
  actor_email?: string;
  actor_role?: string;
  action: string;
  target_type?: string;
  target_id?: string;
  details?: Record<string, any>;
  created_at: string;
};

export default function AuditPage() {
  const [logs, setLogs] = useState<AuditItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [actionFilter, setActionFilter] = useState("");

  useEffect(() => {
    setLoading(true);
    const filterParam = actionFilter ? `?action=${actionFilter}` : "";
    api<AuditItem[]>(`/audit${filterParam}`)
      .then(setLogs)
      .catch((err) => {
        console.error("Failed to load audit logs:", err);
        setLogs([]);
      })
      .finally(() => setLoading(false));
  }, [actionFilter]);

  return (
    <ProtectedLayout>
      <div className="mb-6 flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Audit Trail
          </h1>
          <p className="text-slate-500 text-sm mt-1">
            Immutable log of system actions, reviewer decisions, and safety triggers
          </p>
        </div>

        <div className="flex items-center gap-2">
          <Filter className="w-4 h-4 text-slate-400" />
          <select
            className="input text-xs py-1.5 font-medium"
            value={actionFilter}
            onChange={(e) => setActionFilter(e.target.value)}
          >
            <option value="">All Actions</option>
            <option value="interaction.completed">interaction.completed</option>
            <option value="interaction.flagged">interaction.flagged</option>
            <option value="review.approve">review.approve</option>
            <option value="review.reject">review.reject</option>
            <option value="review.edit">review.edit</option>
            <option value="context.create">context.create</option>
            <option value="context.add_document">context.add_document</option>
          </select>
        </div>
      </div>

      {loading ? (
        <div className="flex items-center justify-center py-20 text-slate-400 text-sm">
          Loading audit entries...
        </div>
      ) : logs.length === 0 ? (
        <div className="card p-12 text-center text-slate-400 shadow-sm">
          <FileClock className="w-10 h-10 text-slate-300 mx-auto mb-2" />
          <p className="text-sm">No audit logs matching this filter.</p>
        </div>
      ) : (
        <div className="card overflow-hidden shadow-sm">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="bg-slate-50 border-b border-slate-200 text-slate-500 text-xs font-semibold uppercase tracking-wider">
                  <th className="px-5 py-3">Timestamp</th>
                  <th className="px-5 py-3">Action</th>
                  <th className="px-5 py-3">Actor</th>
                  <th className="px-5 py-3">Target</th>
                  <th className="px-5 py-3">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {logs.map((log) => (
                  <tr key={log.id} className="hover:bg-slate-50/80 transition-colors">
                    <td className="px-5 py-3.5 text-xs text-slate-500 whitespace-nowrap">
                      {formatDate(log.created_at)}
                    </td>
                    <td className="px-5 py-3.5 whitespace-nowrap">
                      <span className="font-mono text-xs font-semibold px-2 py-0.5 rounded-md bg-slate-100 text-slate-800 border border-slate-200">
                        {log.action}
                      </span>
                    </td>
                    <td className="px-5 py-3.5 text-xs text-slate-600 whitespace-nowrap">
                      <div className="flex items-center gap-1.5">
                        <User className="w-3.5 h-3.5 text-slate-400" />
                        <span className="font-medium">{log.actor_email || "system"}</span>
                      </div>
                    </td>
                    <td className="px-5 py-3.5 text-xs text-slate-500 whitespace-nowrap">
                      {log.target_type ? `${log.target_type}:${log.target_id?.slice(0, 8)}` : "—"}
                    </td>
                    <td className="px-5 py-3.5 text-xs text-slate-600 max-w-xs truncate">
                      {log.details ? JSON.stringify(log.details) : "—"}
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
