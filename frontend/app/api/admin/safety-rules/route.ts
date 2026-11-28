import { NextRequest, NextResponse } from "next/server";
import { getCurrentUser } from "@/lib/auth0";
import { getServiceSupabase, isSupabaseConfigured } from "@/lib/supabase";

export async function GET(request: NextRequest) {
  const user = await getCurrentUser();
  if (!user) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  if (isSupabaseConfigured()) {
    const supabase = getServiceSupabase();
    const { data: rules, error } = await supabase
      .from("safety_rules")
      .select("*")
      .order("created_at", { ascending: true });

    if (error) {
      return NextResponse.json({ error: error.message }, { status: 500 });
    }
    return NextResponse.json(rules || []);
  }

  // Memory fallback
  return NextResponse.json([
    {
      id: "deny_keywords",
      name: "Deny-list Keywords",
      rule_type: "keyword",
      pattern: "violence,exploit,malware,extremist,credential theft",
      threshold: null,
      enabled: true,
    },
    {
      id: "low_confidence",
      name: "Low Confidence Threshold",
      rule_type: "confidence",
      pattern: null,
      threshold: 0.45,
      enabled: true,
    },
    {
      id: "random_qa",
      name: "Random QA Audit Sample",
      rule_type: "random",
      pattern: null,
      threshold: 0.05,
      enabled: true,
    },
    {
      id: "harm_intent",
      name: "Harm Intent Heuristics",
      rule_type: "harm",
      pattern: null,
      threshold: null,
      enabled: true,
    },
  ]);
}

export async function POST(request: NextRequest) {
  const user = await getCurrentUser();
  if (!user) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  try {
    const body = await request.json();
    const { id, name, rule_type, pattern, threshold, enabled = true } = body;

    if (!id || !name || !rule_type) {
      return NextResponse.json(
        { error: "id, name, and rule_type are required" },
        { status: 400 }
      );
    }

    if (isSupabaseConfigured()) {
      const supabase = getServiceSupabase();
      const { data, error } = await supabase
        .from("safety_rules")
        .insert({
          id,
          name,
          rule_type,
          pattern: pattern || null,
          threshold: threshold ?? null,
          enabled,
        })
        .select()
        .single();

      if (error) {
        return NextResponse.json({ error: error.message }, { status: 500 });
      }
      return NextResponse.json(data, { status: 201 });
    }

    return NextResponse.json(
      { id, name, rule_type, pattern, threshold, enabled },
      { status: 201 }
    );
  } catch (err: any) {
    return NextResponse.json({ error: err.message || "Failed to create rule" }, { status: 500 });
  }
}
