import { NextResponse } from "next/server";
import { isSupabaseConfigured } from "@/lib/supabase";
import { isAuth0Configured } from "@/lib/auth0";

export async function GET() {
  const geminiConfigured = Boolean(
    process.env.GEMINI_API_KEY || process.env.GOOGLE_GENAI_API_KEY
  );

  return NextResponse.json({
    status: "ok",
    version: "2.0.0",
    service: "MCP Server (Next.js Unified)",
    timestamp: new Date().toISOString(),
    providers: {
      supabase: isSupabaseConfigured() ? "connected" : "memory_fallback",
      auth0: isAuth0Configured ? "configured" : "dev_mode",
      gemini: geminiConfigured ? "configured" : "missing_key",
    },
  });
}
