"use client";

import { useEffect, useState } from "react";
import ProtectedLayout from "@/components/ProtectedLayout";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/utils";

type AuditRow = {
  id: string;
  actor: string;
  role: string;
  action: string;
  target_type?: string;
  target_id?: string;
  details?: Record<string, any>;
  created_at: string;
};

export default function AuditPage() {
  const [rows, setRows] = useState<AuditRow[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api<AuditRow[]>("/admin/audit?limit=200")
      .then(setRows)
      .catch(() => setRows([]))
      .finally(() => setLoading(false));
  }, []);

  return (
    <ProtectedLayout>
      <div className="mb-6">
        <h1 className="text-2xl font-bold">Audit Trail</h1>
        <p className="text-slate-500 mt-1">
          Log of every action taken across the system
        </p>
      </div>

      {loading ? (
        <div className="text-slate-500">Loading…</div>
      ) : (
        <div className="card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="bg-slate-50 text-left text-slate-500 border-b border-slate-200">
                  <th className="px-4 py-3 font-medium">Timestamp</th>
                  <th className="px-4 py-3 font-medium">Actor</th>
                  <th className="px-4 py-3 font-medium">Action</th>
                  <th className="px-4 py-3 font-medium">Target</th>
                  <th className="px-4 py-3 font-medium">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {rows.map((row) => (
                  <tr key={row.id} className="hover:bg-slate-50 align-top">
                    <td className="px-4 py-3 text-slate-500 whitespace-nowrap">
                      {formatDate(row.created_at)}
                    </td>
                    <td className="px-4 py-3">
                      <div className="font-medium text-slate-800">{row.actor}</div>
                      <div className="text-xs text-slate-400 capitalize">
                        {row.role}
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <span className="badge bg-slate-100 text-slate-700 border-slate-200">
                        {row.action}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-slate-600">
                      {row.target_type || "—"}
                      {row.target_id ? (
                        <span className="text-slate-400 text-xs">
                          {" "}
                          ({row.target_id.slice(0, 8)})
                        </span>
                      ) : null}
                    </td>
                    <td className="px-4 py-3 text-slate-500 text-xs max-w-[300px]">
                      {row.details ? JSON.stringify(row.details).slice(0, 120) : ""}
                    </td>
                  </tr>
                ))}
                {rows.length === 0 && (
                  <tr>
                    <td className="px-4 py-8 text-center text-slate-400" colSpan={5}>
                      No audit entries yet.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </ProtectedLayout>
  );
}