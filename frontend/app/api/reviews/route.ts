import { NextRequest, NextResponse } from "next/server";
import { getCurrentUser } from "@/lib/auth0";
import { getServiceSupabase, isSupabaseConfigured } from "@/lib/supabase";
import { memoryStore } from "@/lib/store";

export async function GET(request: NextRequest) {
  const user = await getCurrentUser();
  if (!user) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  const searchParams = request.nextUrl.searchParams;
  const statusFilter = searchParams.get("status"); // e.g. "pending_review", "approved", "rejected", "edited"
  const escalatedOnly = searchParams.get("escalated") === "true";
  const limit = parseInt(searchParams.get("limit") || "100", 10);

  if (isSupabaseConfigured()) {
    const supabase = getServiceSupabase();

    let query = supabase
      .from("reviews")
      .select("*, interactions(*, contexts(name))")
      .order("created_at", { ascending: false })
      .limit(limit);

    if (escalatedOnly) {
      query = query.eq("escalated", true);
    }

    const { data: reviews, error } = await query;
    if (error) {
      return NextResponse.json({ error: error.message }, { status: 500 });
    }

    let items = (reviews || []).map((r: any) => {
      const int = r.interactions || {};
      return {
        id: r.id,
        interaction_id: r.interaction_id,
        status: int.status || "pending_review",
        query: int.query || "",
        model_response: int.model_response || "",
        context_name: int.contexts?.name || "Global",
        confidence: int.confidence,
        flagged_reasons: int.flagged_reasons || [],
        created_at: r.created_at || int.created_at,
        escalated: Boolean(r.escalated),
        escalated_to: r.escalated_to,
        escalation_note: r.escalation_note,
      };
    });

    if (statusFilter) {
      items = items.filter((it: any) => it.status === statusFilter);
    }

    return NextResponse.json(items);
  }

  // Memory fallback
  let items = memoryStore.reviews.map((r) => {
    const int = memoryStore.interactions.find((i) => i.id === r.interaction_id);
    const ctx = int?.context_id
      ? memoryStore.contexts.find((c) => c.id === int.context_id)
      : null;

    return {
      id: r.id,
      interaction_id: r.interaction_id,
      status: int?.status || "pending_review",
      query: int?.query || "",
      model_response: int?.model_response || "",
      context_name: ctx?.name || "Global",
      confidence: int?.confidence ?? 0.9,
      flagged_reasons: int?.flagged_reasons || [],
      created_at: r.created_at,
      escalated: r.escalated,
      escalated_to: r.escalated_to,
      escalation_note: r.escalation_note,
    };
  });

  if (statusFilter) {
    items = items.filter((it) => it.status === statusFilter);
  }
  if (escalatedOnly) {
    items = items.filter((it) => it.escalated);
  }

  return NextResponse.json(items.slice(0, limit));
}
