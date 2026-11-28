import { STATUS_STYLES, statusLabel } from "@/lib/utils";

export default function StatusBadge({ status }: { status: string }) {
  const style =
    STATUS_STYLES[status] ||
    "bg-slate-100 text-slate-700 border-slate-200";

  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold border ${style}`}
    >
      {statusLabel(status)}
    </span>
  );
}
