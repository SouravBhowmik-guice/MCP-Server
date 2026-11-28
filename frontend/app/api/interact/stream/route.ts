import { NextRequest } from "next/server";
import { getCurrentUser } from "@/lib/auth0";
import { getServiceSupabase, isSupabaseConfigured } from "@/lib/supabase";
import { memoryStore } from "@/lib/store";
import { generateEmbedding, streamResponse, DEFAULT_MODEL } from "@/lib/gemini";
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

  const docs = memoryStore.documents.filter((d) => d.context_id === contextId).slice(0, topK);
  return docs.map((d) => `[${d.source || "Context"}] ${d.content}`).join("\n\n");
}

export async function POST(request: NextRequest) {
  const user = await getCurrentUser();
  if (!user) {
    return new Response(JSON.stringify({ error: "Unauthorized" }), {
      status: 401,
      headers: { "Content-Type": "application/json" },
    });
  }

  try {
    const body = await request.json();
    const { context_id, query, model = DEFAULT_MODEL } = body;

    if (!query || typeof query !== "string" || !query.trim()) {
      return new Response(JSON.stringify({ error: "Query is required" }), {
        status: 400,
        headers: { "Content-Type": "application/json" },
      });
    }

    // 1. Retrieve dynamic context
    let retrievedContext = "";
    if (context_id) {
      retrievedContext = await retrieveContextChunks(context_id, query.trim(), 5);
    }

    // 2. Build prompt
    const augmentedPrompt = retrievedContext
      ? `Retrieved Knowledge Context:\n${retrievedContext}\n\nUser Question:\n${query.trim()}`
      : query.trim();

    const encoder = new TextEncoder();

    const stream = new ReadableStream({
      async start(controller) {
        function sendEvent(data: Record<string, any>) {
          controller.enqueue(encoder.encode(`data: ${JSON.stringify(data)}\n\n`));
        }

        sendEvent({
          event: "start",
          context_id: context_id || null,
          model,
        });

        let fullText = "";
        const hasGemini = Boolean(process.env.GEMINI_API_KEY || process.env.GOOGLE_GENAI_API_KEY);

        if (hasGemini) {
          try {
            const tokenStream = streamResponse({
              prompt: augmentedPrompt,
              systemInstruction: SYSTEM_PROMPT,
              model,
            });

            for await (const chunk of tokenStream) {
              fullText += chunk;
              sendEvent({ event: "delta", text: chunk });
            }
          } catch (err: any) {
            sendEvent({ event: "error", error: err.message || "Model streaming error" });
            controller.close();
            return;
          }
        } else {
          const fallbackChunks = [
            "[Demo Mode] ",
            "Gemini API key not configured. ",
            `Responding to: "${query.trim()}". `,
            "Connect GEMINI_API_KEY in environment variables.",
          ];
          for (const chunk of fallbackChunks) {
            fullText += chunk;
            sendEvent({ event: "delta", text: chunk });
            await new Promise((r) => setTimeout(r, 60));
          }
        }

        // Run HITL rule evaluation on the complete generated response
        const { flagged, flags } = evaluateSafety({
          query: query.trim(),
          response: fullText,
          confidence: 0.92,
        });

        const status = flagged ? "pending_review" : "completed";
        const interactionId = "int-" + Math.random().toString(36).substring(2, 12);

        // Persist
        if (isSupabaseConfigured()) {
          const supabase = getServiceSupabase();
          const { data: saved } = await supabase
            .from("interactions")
            .insert({
              context_id: context_id || null,
              user_id: user.sub,
              user_email: user.email,
              query: query.trim(),
              retrieved_context: retrievedContext || null,
              model,
              model_response: fullText,
              status,
              confidence: 0.92,
              flagged_reasons: flags,
            })
            .select()
            .single();

          const finalId = saved?.id || interactionId;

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
            details: { status, flags },
          });

          sendEvent({
            event: "done",
            interaction_id: finalId,
            status,
            response_text: fullText,
            confidence: 0.92,
            flagged_reasons: flags,
            retrieved_context: retrievedContext,
          });
        } else {
          // Memory store
          memoryStore.interactions.unshift({
            id: interactionId,
            context_id: context_id || null,
            user_id: user.sub,
            user_email: user.email,
            query: query.trim(),
            retrieved_context: retrievedContext,
            model,
            model_response: fullText,
            status: status as any,
            confidence: 0.92,
            flagged_reasons: flags,
            created_at: new Date().toISOString(),
          });

          if (flagged) {
            memoryStore.reviews.unshift({
              id: "rev-" + Math.random().toString(36).substring(2, 10),
              interaction_id: interactionId,
              escalated: false,
              created_at: new Date().toISOString(),
            });
          }

          sendEvent({
            event: "done",
            interaction_id: interactionId,
            status,
            response_text: fullText,
            confidence: 0.92,
            flagged_reasons: flags,
            retrieved_context: retrievedContext,
          });
        }

        controller.close();
      },
    });

    return new Response(stream, {
      headers: {
        "Content-Type": "text/event-stream; charset=utf-8",
        "Cache-Control": "no-cache, no-transform",
        Connection: "keep-alive",
      },
    });
  } catch (err: any) {
    return new Response(JSON.stringify({ error: err.message || "Streaming failed" }), {
      status: 500,
      headers: { "Content-Type": "application/json" },
    });
  }
}
