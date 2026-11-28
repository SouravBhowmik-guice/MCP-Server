import { NextRequest, NextResponse } from "next/server";
import { getCurrentUser } from "@/lib/auth0";
import { getServiceSupabase, isSupabaseConfigured } from "@/lib/supabase";

export async function GET(request: NextRequest) {
  const user = await getCurrentUser();
  if (!user) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  const searchParams = request.nextUrl.searchParams;
  const limit = parseInt(searchParams.get("limit") || "50", 10);
  const actionFilter = searchParams.get("action");

  if (isSupabaseConfigured()) {
    const supabase = getServiceSupabase();
    let query = supabase
      .from("audit_logs")
      .select("*")
      .order("created_at", { ascending: false })
      .limit(limit);

    if (actionFilter) {
      query = query.eq("action", actionFilter);
    }

    const { data: logs, error } = await query;
    if (error) {
      return NextResponse.json({ error: error.message }, { status: 500 });
    }
    return NextResponse.json(logs || []);
  }

  // Fallback dev logs
  return NextResponse.json([
    {
      id: "log-init",
      user_id: user.sub,
      actor_email: user.email,
      actor_role: user.role,
      action: "system.init",
      target_type: "system",
      target_id: "mcp-server",
      details: { environment: "Next.js 14 Vercel Unified" },
      created_at: new Date().toISOString(),
    },
  ]);
}
