import { NextRequest, NextResponse } from "next/server";
import { getCurrentUser } from "@/lib/auth0";
import { getServiceSupabase, isSupabaseConfigured } from "@/lib/supabase";
import { memoryStore } from "@/lib/store";
import { logAuditAction } from "@/lib/audit";

export async function POST(
  request: NextRequest,
  { params }: { params: { id: string } }
) {
  const user = await getCurrentUser();
  if (!user) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  const { id } = params;

  try {
    const body = await request.json();
    const { escalated_to = "Senior Reviewer / SME", note = "" } = body;

    if (isSupabaseConfigured()) {
      const supabase = getServiceSupabase();
      const { error } = await supabase
        .from("reviews")
        .update({
          escalated: true,
          escalated_at: new Date().toISOString(),
          escalated_to,
          escalation_note: note,
        })
        .eq("id", id);

      if (error) {
        return NextResponse.json({ error: error.message }, { status: 500 });
      }

      await logAuditAction({
        userId: user.sub,
        actorEmail: user.email,
        action: "review.escalate",
        targetType: "review",
        targetId: id,
        details: { escalated_to, note },
      });

      return NextResponse.json({
        id,
        escalated: true,
        escalated_to,
        message: "Review successfully escalated",
      });
    }

    // Memory fallback
    const rev = memoryStore.reviews.find((r) => r.id === id);
    if (!rev) {
      return NextResponse.json({ error: "Review not found" }, { status: 404 });
    }

    rev.escalated = true;
    rev.escalated_at = new Date().toISOString();
    rev.escalated_to = escalated_to;
    rev.escalation_note = note;

    await logAuditAction({
      userId: user.sub,
      actorEmail: user.email,
      action: "review.escalate",
      targetType: "review",
      targetId: id,
      details: { escalated_to, note },
    });

    return NextResponse.json({
      id,
      escalated: true,
      escalated_to,
      message: "Review successfully escalated",
    });
  } catch (err: any) {
    return NextResponse.json({ error: err.message || "Failed to escalate review" }, { status: 500 });
  }
}
