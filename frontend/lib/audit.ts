import { getServiceSupabase, isSupabaseConfigured } from "./supabase";

export interface AuditActionParams {
  userId?: string | null;
  actorEmail?: string | null;
  actorRole?: string | null;
  action: string;
  targetType?: string | null;
  targetId?: string | null;
  details?: Record<string, any> | null;
}

/**
 * Persists an action to the audit_logs table for traceability and compliance.
 */
export async function logAuditAction(params: AuditActionParams): Promise<void> {
  const {
    userId = null,
    actorEmail = "system",
    actorRole = "user",
    action,
    targetType = null,
    targetId = null,
    details = null,
  } = params;

  if (!isSupabaseConfigured()) {
    console.log(`[AUDIT] ${action} by ${actorEmail} on ${targetType}:${targetId}`, details);
    return;
  }

  try {
    const supabase = getServiceSupabase();
    await supabase.from("audit_logs").insert({
      user_id: userId,
      actor_email: actorEmail,
      actor_role: actorRole,
      action,
      target_type: targetType,
      target_id: targetId,
      details,
    });
  } catch (err) {
    console.error("Failed to write to audit log:", err);
  }
}
