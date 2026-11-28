import { NextRequest, NextResponse } from "next/server";
import { getCurrentUser } from "@/lib/auth0";
import { getServiceSupabase, isSupabaseConfigured } from "@/lib/supabase";
import { memoryStore } from "@/lib/store";
import { redactPii, chunkText } from "@/lib/text";
import { generateEmbedding } from "@/lib/gemini";
import { logAuditAction } from "@/lib/audit";

export async function POST(
  request: NextRequest,
  { params }: { params: { id: string } }
) {
  const user = await getCurrentUser();
  if (!user) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  const { id: contextId } = params;

  try {
    const body = await request.json();
    const { content, source = "manual", redact = true } = body;

    if (!content || typeof content !== "string" || !content.trim()) {
      return NextResponse.json({ error: "Document content is required" }, { status: 400 });
    }

    const processedContent = redact ? redactPii(content) : content;
    const chunks = chunkText(processedContent);

    if (chunks.length === 0) {
      return NextResponse.json({ error: "No indexable content found" }, { status: 400 });
    }

    // Embed chunks using Gemini if API key is present
    const hasGemini = Boolean(process.env.GEMINI_API_KEY || process.env.GOOGLE_GENAI_API_KEY);
    const embeddedChunks: Array<{ content: string; embedding: number[] | null; index: number }> = [];

    for (let i = 0; i < chunks.length; i++) {
      let embedding: number[] | null = null;
      if (hasGemini) {
        try {
          embedding = await generateEmbedding(chunks[i]);
        } catch (e) {
          console.warn(`Embedding failed for chunk ${i}:`, e);
        }
      }
      embeddedChunks.push({
        content: chunks[i],
        embedding,
        index: i,
      });
    }

    if (isSupabaseConfigured()) {
      const supabase = getServiceSupabase();

      // Verify context exists
      const { data: ctx, error: ctxErr } = await supabase
        .from("contexts")
        .select("id")
        .eq("id", contextId)
        .single();

      if (ctxErr || !ctx) {
        return NextResponse.json({ error: "Context not found" }, { status: 404 });
      }

      const rows = embeddedChunks.map((c) => ({
        context_id: contextId,
        content: c.content,
        source,
        chunk_index: c.index,
        embedding: c.embedding,
      }));

      const { data: inserted, error: insertErr } = await supabase
        .from("context_documents")
        .insert(rows)
        .select();

      if (insertErr) {
        return NextResponse.json({ error: insertErr.message }, { status: 500 });
      }

      await logAuditAction({
        userId: user.sub,
        actorEmail: user.email,
        action: "context.add_document",
        targetType: "context",
        targetId: contextId,
        details: { chunks_indexed: inserted.length, source },
      });

      return NextResponse.json(inserted, { status: 201 });
    }

    // Fallback in-memory
    const ctx = memoryStore.contexts.find((c) => c.id === contextId);
    if (!ctx) {
      return NextResponse.json({ error: "Context not found" }, { status: 404 });
    }

    const insertedMemoryDocs = embeddedChunks.map((c) => {
      const doc = {
        id: "doc-" + Math.random().toString(36).substring(2, 10),
        context_id: contextId,
        content: c.content,
        source,
        chunk_index: c.index,
        embedding: c.embedding || undefined,
        created_at: new Date().toISOString(),
      };
      memoryStore.documents.push(doc);
      return doc;
    });

    await logAuditAction({
      userId: user.sub,
      actorEmail: user.email,
      action: "context.add_document",
      targetType: "context",
      targetId: contextId,
      details: { chunks_indexed: insertedMemoryDocs.length, source },
    });

    return NextResponse.json(insertedMemoryDocs, { status: 201 });
  } catch (err: any) {
    return NextResponse.json({ error: err.message || "Failed to add document" }, { status: 500 });
  }
}
