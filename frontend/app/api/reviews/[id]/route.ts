import { NextRequest, NextResponse } from "next/server";
import { getCurrentUser } from "@/lib/auth0";
import { getServiceSupabase, isSupabaseConfigured } from "@/lib/supabase";
import { memoryStore } from "@/lib/store";
import { logAuditAction } from "@/lib/audit";

export async function GET(
  request: NextRequest,
  { params }: { params: { id: string } }
) {
  const user = await getCurrentUser();
  if (!user) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  const { id } = params;

  if (isSupabaseConfigured()) {
    const supabase = getServiceSupabase();
    const { data: review, error } = await supabase
      .from("reviews")
      .select("*, interactions(*, contexts(name))")
      .eq("id", id)
      .single();

    if (error || !review) {
      return NextResponse.json({ error: "Review not found" }, { status: 404 });
    }

    const int = review.interactions || {};
    return NextResponse.json({
      id: review.id,
      interaction_id: review.interaction_id,
      status: int.status || "pending_review",
      query: int.query,
      model_response: int.model_response,
      retrieved_context: int.retrieved_context,
      context_name: int.contexts?.name || "Global",
      confidence: int.confidence,
      flagged_reasons: int.flagged_reasons || [],
      decision: review.decision,
      edited_response: review.edited_response,
      notes: review.notes,
      reviewed_by: review.reviewed_by,
      reviewed_at: review.reviewed_at,
      escalated: review.escalated,
      escalated_to: review.escalated_to,
      escalation_note: review.escalation_note,
      created_at: review.created_at,
    });
  }

  // Memory fallback
  const review = memoryStore.reviews.find((r) => r.id === id);
  if (!review) {
    return NextResponse.json({ error: "Review not found" }, { status: 404 });
  }

  const int = memoryStore.interactions.find((i) => i.id === review.interaction_id);
  const ctx = int?.context_id
    ? memoryStore.contexts.find((c) => c.id === int.context_id)
    : null;

  return NextResponse.json({
    id: review.id,
    interaction_id: review.interaction_id,
    status: int?.status || "pending_review",
    query: int?.query || "",
    model_response: int?.model_response || "",
    retrieved_context: int?.retrieved_context || "",
    context_name: ctx?.name || "Global",
    confidence: int?.confidence ?? 0.9,
    flagged_reasons: int?.flagged_reasons || [],
    decision: review.decision,
    edited_response: review.edited_response,
    notes: review.notes,
    reviewed_by: review.reviewed_by,
    reviewed_at: review.reviewed_at,
    escalated: review.escalated,
    escalated_to: review.escalated_to,
    escalation_note: review.escalation_note,
    created_at: review.created_at,
  });
}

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
    const { decision, edited_response, notes } = body;

    if (!["approve", "reject", "edit"].includes(decision)) {
      return NextResponse.json(
        { error: "Invalid decision. Must be 'approve', 'reject', or 'edit'" },
        { status: 400 }
      );
    }

    if (decision === "edit" && (!edited_response || !edited_response.trim())) {
      return NextResponse.json(
        { error: "edited_response is required when decision is 'edit'" },
        { status: 400 }
      );
    }

    const newStatus =
      decision === "approve" ? "approved" : decision === "reject" ? "rejected" : "edited";

    if (isSupabaseConfigured()) {
      const supabase = getServiceSupabase();

      // Get review
      const { data: rev, error: revErr } = await supabase
        .from("reviews")
        .select("interaction_id")
        .eq("id", id)
        .single();

      if (revErr || !rev) {
        return NextResponse.json({ error: "Review not found" }, { status: 404 });
      }

      // Update interaction
      const updateData: Record<string, any> = { status: newStatus };
      if (decision === "reject") {
        updateData.model_response = "I cannot fulfill this request based on safety guidelines.";
      } else if (decision === "edit") {
        updateData.model_response = edited_response.trim();
      }

      await supabase.from("interactions").update(updateData).eq("id", rev.interaction_id);

      // Update review
      const { data: updatedRev, error: updateRevErr } = await supabase
        .from("reviews")
        .update({
          decision,
          reviewed_by: user.sub,
          notes: notes || null,
          edited_response: decision === "edit" ? edited_response.trim() : null,
          reviewed_at: new Date().toISOString(),
        })
        .eq("id", id)
        .select()
        .single();

      if (updateRevErr) {
        return NextResponse.json({ error: updateRevErr.message }, { status: 500 });
      }

      await logAuditAction({
        userId: user.sub,
        actorEmail: user.email,
        action: `review.${decision}`,
        targetType: "review",
        targetId: id,
        details: { decision, notes },
      });

      return NextResponse.json({
        id,
        status: newStatus,
        decision,
        message: `Review successfully marked as ${decision}`,
      });
    }

    // Memory fallback
    const rev = memoryStore.reviews.find((r) => r.id === id);
    if (!rev) {
      return NextResponse.json({ error: "Review not found" }, { status: 404 });
    }

    rev.decision = decision;
    rev.reviewed_by = user.sub;
    rev.notes = notes || null;
    rev.edited_response = decision === "edit" ? edited_response.trim() : null;
    rev.reviewed_at = new Date().toISOString();

    const int = memoryStore.interactions.find((i) => i.id === rev.interaction_id);
    if (int) {
      int.status = newStatus as any;
      if (decision === "reject") {
        int.model_response = "I cannot fulfill this request based on safety guidelines.";
      } else if (decision === "edit") {
        int.model_response = edited_response.trim();
      }
    }

    await logAuditAction({
      userId: user.sub,
      actorEmail: user.email,
      action: `review.${decision}`,
      targetType: "review",
      targetId: id,
      details: { decision, notes },
    });

    return NextResponse.json({
      id,
      status: newStatus,
      decision,
      message: `Review successfully marked as ${decision}`,
    });
  } catch (err: any) {
    return NextResponse.json({ error: err.message || "Failed to submit review" }, { status: 500 });
  }
}
