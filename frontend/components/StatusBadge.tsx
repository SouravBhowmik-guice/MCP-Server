import { STATUS_STYLES, statusLabel } from "@/lib/utils";

export default function StatusBadge({ status }: { status: string }) {
  const style = STATUS_STYLES[status] || STATUS_STYLES.completed;
  return <span className={`badge ${style}`}>{statusLabel(status)}</span>;
}