import { NextRequest, NextResponse } from "next/server";
import { getCurrentUser } from "@/lib/auth0";
import { getServiceSupabase, isSupabaseConfigured } from "@/lib/supabase";

export async function PUT(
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
    const { name, pattern, threshold, enabled } = body;

    if (isSupabaseConfigured()) {
      const supabase = getServiceSupabase();
      const { data, error } = await supabase
        .from("safety_rules")
        .update({
          ...(name !== undefined && { name }),
          ...(pattern !== undefined && { pattern }),
          ...(threshold !== undefined && { threshold }),
          ...(enabled !== undefined && { enabled }),
        })
        .eq("id", id)
        .select()
        .single();

      if (error) {
        return NextResponse.json({ error: error.message }, { status: 500 });
      }
      return NextResponse.json(data);
    }

    return NextResponse.json({ id, ...body });
  } catch (err: any) {
    return NextResponse.json({ error: err.message || "Failed to update rule" }, { status: 500 });
  }
}

export async function DELETE(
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
    await supabase.from("safety_rules").delete().eq("id", id);
  }

  return new NextResponse(null, { status: 204 });
}
