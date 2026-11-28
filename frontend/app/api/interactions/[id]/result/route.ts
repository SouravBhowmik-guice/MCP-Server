import { NextRequest, NextResponse } from "next/server";
import { getCurrentUser } from "@/lib/auth0";
import { getServiceSupabase, isSupabaseConfigured } from "@/lib/supabase";
import { memoryStore } from "@/lib/store";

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
    const { data: int, error } = await supabase
      .from("interactions")
      .select("*")
      .eq("id", id)
      .single();

    if (error || !int) {
      return NextResponse.json({ error: "Interaction not found" }, { status: 404 });
    }

    return NextResponse.json({
      interaction_id: int.id,
      status: int.status,
      response_text: int.model_response,
      confidence: int.confidence,
      flagged_reasons: int.flagged_reasons,
      created_at: int.created_at,
    });
  }

  // Memory fallback
  const int = memoryStore.interactions.find((i) => i.id === id);
  if (!int) {
    return NextResponse.json({ error: "Interaction not found" }, { status: 404 });
  }

  return NextResponse.json({
    interaction_id: int.id,
    status: int.status,
    response_text: int.model_response,
    confidence: int.confidence,
    flagged_reasons: int.flagged_reasons,
    created_at: int.created_at,
  });
}
