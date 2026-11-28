import { NextRequest, NextResponse } from "next/server";
import { getCurrentUser } from "@/lib/auth0";
import { getServiceSupabase, isSupabaseConfigured } from "@/lib/supabase";
import { memoryStore } from "@/lib/store";
import { logAuditAction } from "@/lib/audit";

export async function GET(request: NextRequest) {
  const user = await getCurrentUser();
  if (!user) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  if (isSupabaseConfigured()) {
    const supabase = getServiceSupabase();
    const { data: contexts, error } = await supabase
      .from("contexts")
      .select("*, context_documents(id)")
      .order("created_at", { ascending: false });

    if (error) {
      return NextResponse.json({ error: error.message }, { status: 500 });
    }

    const formatted = (contexts || []).map((ctx: any) => ({
      id: ctx.id,
      name: ctx.name,
      description: ctx.description,
      owner_id: ctx.owner_id,
      document_count: ctx.context_documents ? ctx.context_documents.length : 0,
      chunk_count: ctx.context_documents ? ctx.context_documents.length : 0,
      created_at: ctx.created_at,
      updated_at: ctx.updated_at,
    }));

    return NextResponse.json(formatted);
  }

  // Fallback memory store
  const formatted = memoryStore.contexts.map((ctx) => {
    const docs = memoryStore.documents.filter((d) => d.context_id === ctx.id);
    return {
      ...ctx,
      document_count: docs.length,
      chunk_count: docs.length,
    };
  });

  return NextResponse.json(formatted);
}

export async function POST(request: NextRequest) {
  const user = await getCurrentUser();
  if (!user) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  try {
    const body = await request.json();
    const { name, description } = body;

    if (!name || typeof name !== "string" || !name.trim()) {
      return NextResponse.json({ error: "Context name is required" }, { status: 400 });
    }

    if (isSupabaseConfigured()) {
      const supabase = getServiceSupabase();
      const { data, error } = await supabase
        .from("contexts")
        .insert({
          name: name.trim(),
          description: description?.trim() || null,
          owner_id: user.sub,
        })
        .select()
        .single();

      if (error) {
        return NextResponse.json({ error: error.message }, { status: 500 });
      }

      await logAuditAction({
        userId: user.sub,
        actorEmail: user.email,
        action: "context.create",
        targetType: "context",
        targetId: data.id,
        details: { name: data.name },
      });

      return NextResponse.json(data, { status: 201 });
    }

    // Fallback memory store
    const newContext = {
      id: "ctx-" + Math.random().toString(36).substring(2, 10),
      name: name.trim(),
      description: description?.trim() || "",
      owner_id: user.sub,
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
    };
    memoryStore.contexts.unshift(newContext);

    await logAuditAction({
      userId: user.sub,
      actorEmail: user.email,
      action: "context.create",
      targetType: "context",
      targetId: newContext.id,
      details: { name: newContext.name },
    });

    return NextResponse.json(newContext, { status: 201 });
  } catch (err: any) {
    return NextResponse.json({ error: err.message || "Failed to create context" }, { status: 500 });
  }
}
