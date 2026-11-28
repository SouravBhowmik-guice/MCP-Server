import { NextRequest, NextResponse } from "next/server";
import { getCurrentUser } from "@/lib/auth0";
import { getServiceSupabase, isSupabaseConfigured } from "@/lib/supabase";
import { memoryStore } from "@/lib/store";
import { generateEmbedding } from "@/lib/gemini";

function cosineSimilarity(a: number[], b: number[]): number {
  let dot = 0;
  let normA = 0;
  let normB = 0;
  for (let i = 0; i < a.length; i++) {
    dot += a[i] * b[i];
    normA += a[i] * a[i];
    normB += b[i] * b[i];
  }
  if (normA === 0 || normB === 0) return 0;
  return dot / (Math.sqrt(normA) * Math.sqrt(normB));
}

export async function GET(
  request: NextRequest,
  { params }: { params: { id: string } }
) {
  const user = await getCurrentUser();
  if (!user) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  const { id: contextId } = params;
  const searchParams = request.nextUrl.searchParams;
  const q = searchParams.get("q") || "";
  const topK = parseInt(searchParams.get("top_k") || "5", 10);

  if (!q.trim()) {
    return NextResponse.json([]);
  }

  const hasGemini = Boolean(process.env.GEMINI_API_KEY || process.env.GOOGLE_GENAI_API_KEY);

  // 1. Supabase pgvector search
  if (isSupabaseConfigured()) {
    const supabase = getServiceSupabase();

    if (hasGemini) {
      try {
        const queryVector = await generateEmbedding(q);
        const { data: matches, error } = await supabase.rpc("match_context_documents", {
          query_embedding: queryVector,
          filter_context_id: contextId,
          match_count: topK,
        });

        if (!error && Array.isArray(matches) && matches.length > 0) {
          return NextResponse.json(
            matches.map((m: any) => ({
              id: m.id,
              content: m.content,
              source: m.source || "unknown",
              distance: Number((1 - (m.similarity || 0)).toFixed(4)),
            }))
          );
        }
      } catch (err) {
        console.warn("Vector search failed, falling back to text search:", err);
      }
    }

    // Fallback text match in Supabase
    const { data: docs } = await supabase
      .from("context_documents")
      .select("id, content, source")
      .eq("context_id", contextId)
      .ilike("content", `%${q.trim()}%`)
      .limit(topK);

    return NextResponse.json(
      (docs || []).map((d: any) => ({
        id: d.id,
        content: d.content,
        source: d.source || "text-match",
        distance: 0.1,
      }))
    );
  }

  // 2. In-memory search fallback
  const docs = memoryStore.documents.filter((d) => d.context_id === contextId);
  if (docs.length === 0) return NextResponse.json([]);

  if (hasGemini) {
    try {
      const qVec = await generateEmbedding(q);
      const scored = docs
        .filter((d) => d.embedding && d.embedding.length > 0)
        .map((d) => {
          const sim = cosineSimilarity(qVec, d.embedding!);
          return {
            id: d.id,
            content: d.content,
            source: d.source || "manual",
            distance: Number((1 - sim).toFixed(4)),
          };
        })
        .sort((a, b) => a.distance - b.distance)
        .slice(0, topK);

      if (scored.length > 0) return NextResponse.json(scored);
    } catch {
      // continue to keyword match
    }
  }

  // Simple keyword scoring fallback
  const words = q.toLowerCase().split(/\s+/).filter(Boolean);
  const scored = docs
    .map((d) => {
      const lower = d.content.toLowerCase();
      let matchCount = 0;
      for (const w of words) {
        if (lower.includes(w)) matchCount++;
      }
      return {
        id: d.id,
        content: d.content,
        source: d.source || "manual",
        distance: matchCount > 0 ? Number((1 - matchCount / words.length).toFixed(4)) : 0.99,
        matchCount,
      };
    })
    .filter((d) => d.matchCount > 0)
    .sort((a, b) => a.distance - b.distance)
    .slice(0, topK);

  return NextResponse.json(scored);
}
