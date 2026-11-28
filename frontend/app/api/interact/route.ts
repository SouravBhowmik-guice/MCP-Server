import { NextRequest, NextResponse } from "next/server";
import { getCurrentUser } from "@/lib/auth0";
import { getServiceSupabase, isSupabaseConfigured } from "@/lib/supabase";
import { memoryStore } from "@/lib/store";
import { generateEmbedding, generateResponse, DEFAULT_MODEL } from "@/lib/gemini";
import { evaluateSafety } from "@/lib/hitl";
import { logAuditAction } from "@/lib/audit";

const SYSTEM_PROMPT =
  "You are a precise, grounded personal AI assistant. " +
  "Base your answers on the provided context whenever relevant. " +
  "If the context is insufficient, state so honestly without hallucinating. " +
  "Keep your responses concise, helpful, and direct.";

async function retrieveContextChunks(contextId: string, query: string, topK = 5): Promise<string> {
  const hasGemini = Boolean(process.env.GEMINI_API_KEY || process.env.GOOGLE_GENAI_API_KEY);

  if (isSupabaseConfigured()) {
    const supabase = getServiceSupabase();
    if (hasGemini) {
      try {
        const queryVector = await generateEmbedding(query);
        const { data: matches } = await supabase.rpc("match_context_documents", {
          query_embedding: queryVector,
          filter_context_id: contextId,
          match_count: topK,
        });

        if (Array.isArray(matches) && matches.length > 0) {
          return matches.map((m: any) => `[${m.source || "Context"}] ${m.content}`).join("\n\n");
        }
      } catch (err) {
        console.warn("Vector search failed during interaction retrieval:", err);
      }
    }

    // Text search fallback
    const { data: docs } = await supabase
      .from("context_documents")
      .select("content, source")
      .eq("context_id", contextId)
      .limit(topK);

    if (docs && docs.length > 0) {
      return docs.map((d: any) => `[${d.source || "Context"}] ${d.content}`).join("\n\n");
    }
    return "";
  }

  // Memory fallback
  const docs = memoryStore.documents.filter((d) => d.context_id === contextId).slice(0, topK);
  return docs.map((d) => `[${d.source || "Context"}] ${d.content}`).join("\n\n");
}

export async function POST(request: NextRequest) {
  const user = await getCurrentUser();
  if (!user) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  try {
    const body = await request.json();
    const { context_id, query, model = DEFAULT_MODEL } = body;

    if (!query || typeof query !== "string" || !query.trim()) {
      return NextResponse.json({ error: "Query is required" }, { status: 400 });
    }

    // 1. Retrieve dynamic context
    let retrievedContext = "";
    if (context_id) {
      retrievedContext = await retrieveContextChunks(context_id, query.trim(), 5);
    }

    // 2. Build augmented prompt
    const augmentedPrompt = retrievedContext
      ? `Retrieved Knowledge Context:\n${retrievedContext}\n\nUser Question:\n${query.trim()}`
      : query.trim();

    // 3. Call Gemini API
    let modelResultText = "";
    let confidence = 0.92;

    const hasGemini = Boolean(process.env.GEMINI_API_KEY || process.env.GOOGLE_GENAI_API_KEY);
    if (hasGemini) {
      const result = await generateResponse({
        prompt: augmentedPrompt,
        systemInstruction: SYSTEM_PROMPT,
        model,
      });
      modelResultText = result.text;
      confidence = result.confidence;
    } else {
      modelResultText = `[Demo Mode] Gemini API key not configured. Your query was: "${query.trim()}". With context from: ${context_id || "none"}.`;
    }

    // 4. Run HITL Safety Rule Engine
    const { flagged, flags } = evaluateSafety({
      query: query.trim(),
      response: modelResultText,
      confidence,
    });

    const status = flagged ? "pending_review" : "completed";
    const interactionId = "int-" + Math.random().toString(36).substring(2, 12);

    // 5. Persist interaction & review if needed
    if (isSupabaseConfigured()) {
      const supabase = getServiceSupabase();

      const { data: savedInteraction, error: intErr } = await supabase
        .from("interactions")
        .insert({
          context_id: context_id || null,
          user_id: user.sub,
          user_email: user.email,
          query: query.trim(),
          retrieved_context: retrievedContext || null,
          model,
          model_response: modelResultText,
          status,
          confidence,
          flagged_reasons: flags,
        })
        .select()
        .single();

      if (intErr) {
        console.error("Failed to save interaction:", intErr);
      }

      const finalId = savedInteraction ? savedInteraction.id : interactionId;

      if (flagged) {
        await supabase.from("reviews").insert({
          interaction_id: finalId,
          escalated: false,
        });
      }

      await logAuditAction({
        userId: user.sub,
        actorEmail: user.email,
        action: flagged ? "interaction.flagged" : "interaction.completed",
        targetType: "interaction",
        targetId: finalId,
        details: { status, flags, context_id },
      });

      return NextResponse.json({
        interaction_id: finalId,
        response_text: modelResultText,
        status,
        confidence,
        flagged_reasons: flags,
        retrieved_context: retrievedContext,
        message: flagged ? "This response has been flagged for human safety review." : undefined,
      });
    }

    // Fallback in-memory
    const memInteraction = {
      id: interactionId,
      context_id: context_id || null,
      user_id: user.sub,
      user_email: user.email,
      query: query.trim(),
      retrieved_context: retrievedContext,
      model,
      model_response: modelResultText,
      status: status as any,
      confidence,
      flagged_reasons: flags,
      created_at: new Date().toISOString(),
    };
    memoryStore.interactions.unshift(memInteraction);

    if (flagged) {
      memoryStore.reviews.unshift({
        id: "rev-" + Math.random().toString(36).substring(2, 10),
        interaction_id: interactionId,
        escalated: false,
        created_at: new Date().toISOString(),
      });
    }

    await logAuditAction({
      userId: user.sub,
      actorEmail: user.email,
      action: flagged ? "interaction.flagged" : "interaction.completed",
      targetType: "interaction",
      targetId: interactionId,
      details: { status, flags, context_id },
    });

    return NextResponse.json({
      interaction_id: interactionId,
      response_text: modelResultText,
      status,
      confidence,
      flagged_reasons: flags,
      retrieved_context: retrievedContext,
      message: flagged ? "This response has been flagged for human safety review." : undefined,
    });
  } catch (err: any) {
    console.error("Interaction endpoint error:", err);
    return NextResponse.json(
      { error: err.message || "Model interaction failed" },
      { status: 500 }
    );
  }
}
