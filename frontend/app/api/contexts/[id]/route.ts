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
    const { data: ctx, error } = await supabase
      .from("contexts")
      .select("*, context_documents(*)")
      .eq("id", id)
      .single();

    if (error || !ctx) {
      return NextResponse.json({ error: "Context not found" }, { status: 404 });
    }

    return NextResponse.json({
      id: ctx.id,
      name: ctx.name,
      description: ctx.description,
      owner_id: ctx.owner_id,
      document_count: ctx.context_documents ? ctx.context_documents.length : 0,
      chunk_count: ctx.context_documents ? ctx.context_documents.length : 0,
      created_at: ctx.created_at,
      updated_at: ctx.updated_at,
      documents: ctx.context_documents || [],
    });
  }

  // Memory fallback
  const ctx = memoryStore.contexts.find((c) => c.id === id);
  if (!ctx) {
    return NextResponse.json({ error: "Context not found" }, { status: 404 });
  }
  const docs = memoryStore.documents.filter((d) => d.context_id === id);

  return NextResponse.json({
    ...ctx,
    document_count: docs.length,
    chunk_count: docs.length,
    documents: docs,
  });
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
    const { error } = await supabase.from("contexts").delete().eq("id", id);
    if (error) {
      return NextResponse.json({ error: error.message }, { status: 500 });
    }
  } else {
    memoryStore.contexts = memoryStore.contexts.filter((c) => c.id !== id);
    memoryStore.documents = memoryStore.documents.filter((d) => d.context_id !== id);
  }

  await logAuditAction({
    userId: user.sub,
    actorEmail: user.email,
    action: "context.delete",
    targetType: "context",
    targetId: id,
  });

  return new NextResponse(null, { status: 204 });
}
