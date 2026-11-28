import { NextRequest, NextResponse } from "next/server";
import { getCurrentUser } from "@/lib/auth0";
import { getServiceSupabase, isSupabaseConfigured } from "@/lib/supabase";
import { memoryStore } from "@/lib/store";

export async function GET(request: NextRequest) {
  const user = await getCurrentUser();
  if (!user) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  if (isSupabaseConfigured()) {
    const supabase = getServiceSupabase();

    // Fetch counts from Supabase
    const [
      { count: totalInteractions },
      { count: pendingReviews },
      { count: approved },
      { count: rejected },
      { count: edited },
      { count: completed },
      { count: totalContexts },
      { count: totalDocuments },
      { data: flaggedInteractions },
    ] = await Promise.all([
      supabase.from("interactions").select("*", { count: "exact", head: true }),
      supabase.from("interactions").select("*", { count: "exact", head: true }).eq("status", "pending_review"),
      supabase.from("interactions").select("*", { count: "exact", head: true }).eq("status", "approved"),
      supabase.from("interactions").select("*", { count: "exact", head: true }).eq("status", "rejected"),
      supabase.from("interactions").select("*", { count: "exact", head: true }).eq("status", "edited"),
      supabase.from("interactions").select("*", { count: "exact", head: true }).eq("status", "completed"),
      supabase.from("contexts").select("*", { count: "exact", head: true }),
      supabase.from("context_documents").select("*", { count: "exact", head: true }),
      supabase.from("interactions").select("flagged_reasons").not("flagged_reasons", "is", null).limit(100),
    ]);

    const flagBreakdown: Record<string, number> = {};
    if (flaggedInteractions) {
      for (const item of flaggedInteractions) {
        if (Array.isArray(item.flagged_reasons)) {
          for (const reason of item.flagged_reasons) {
            flagBreakdown[reason] = (flagBreakdown[reason] || 0) + 1;
          }
        }
      }
    }

    return NextResponse.json({
      total_interactions: totalInteractions || 0,
      pending_reviews: pendingReviews || 0,
      approved: approved || 0,
      rejected: rejected || 0,
      edited: edited || 0,
      completed: completed || 0,
      total_contexts: totalContexts || 0,
      total_documents: totalDocuments || 0,
      flag_breakdown: flagBreakdown,
    });
  }

  // Memory fallback
  const ints = memoryStore.interactions;
  const flagBreakdown: Record<string, number> = {};
  for (const item of ints) {
    if (Array.isArray(item.flagged_reasons)) {
      for (const reason of item.flagged_reasons) {
        flagBreakdown[reason] = (flagBreakdown[reason] || 0) + 1;
      }
    }
  }

  return NextResponse.json({
    total_interactions: ints.length,
    pending_reviews: ints.filter((i) => i.status === "pending_review").length,
    approved: ints.filter((i) => i.status === "approved").length,
    rejected: ints.filter((i) => i.status === "rejected").length,
    edited: ints.filter((i) => i.status === "edited").length,
    completed: ints.filter((i) => i.status === "completed").length,
    total_contexts: memoryStore.contexts.length,
    total_documents: memoryStore.documents.length,
    flag_breakdown: flagBreakdown,
  });
}
