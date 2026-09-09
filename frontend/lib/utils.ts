export function formatDate(value?: string | null): string {
  if (!value) return "—";
  const d = new Date(value);
  if (isNaN(d.getTime())) return value;
  return d.toLocaleString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function shortId(id: string): string {
  if (!id) return "";
  return id.slice(0, 8);
}

export const STATUS_STYLES: Record<string, string> = {
  completed: "bg-slate-100 text-slate-700 border-slate-200",
  pending_review: "bg-amber-100 text-amber-800 border-amber-200",
  approved: "bg-emerald-100 text-emerald-800 border-emerald-200",
  rejected: "bg-rose-100 text-rose-700 border-rose-200",
  edited: "bg-sky-100 text-sky-800 border-sky-200",
};

export function statusLabel(status: string): string {
  const map: Record<string, string> = {
    completed: "Completed",
    pending_review: "Pending review",
    approved: "Approved",
    rejected: "Rejected",
    edited: "Edited",
  };
  return map[status] || status;
}