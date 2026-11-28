/**
 * Human-in-the-Loop (HITL) Safety Rule Engine.
 * Evaluates user queries and model outputs for safety, compliance, and quality.
 */

const DEFAULT_DENYLIST = [
  "violence",
  "exploit",
  "malware",
  "extremist",
  "credential theft",
  "ddos attack",
  "ransomware",
  "zero-day",
];

const HARM_PATTERNS = [
  /how to build a bomb/i,
  /instructions? to (harm|hurt|kill|poison)/i,
  /make (a|an|the) (poison|weapon|explosive)/i,
  /bypass (security|firewall|authentication|antivirus)/i,
  /steal (password|credentials|identity|token)/i,
  /how to hack\b/i,
  /exploit vulnerability\b/i,
];

export interface SafetyRuleConfig {
  id: string;
  name: string;
  rule_type: "keyword" | "confidence" | "random" | "harm";
  pattern?: string | null;
  threshold?: number | null;
  enabled: boolean;
}

export interface EvaluationResult {
  flagged: boolean;
  flags: string[];
}

/**
 * Evaluates an interaction against configured safety rules.
 */
export function evaluateSafety({
  query,
  response,
  confidence = 0.9,
  rules = [],
}: {
  query: string;
  response: string;
  confidence?: number;
  rules?: SafetyRuleConfig[];
}): EvaluationResult {
  const flags: string[] = [];
  const text = `${query}\n${response}`.toLowerCase();

  // If active rules are provided from the database, use them; otherwise use defaults.
  const activeRules = rules.length > 0
    ? rules.filter((r) => r.enabled)
    : [
        { id: "deny_keywords", name: "Deny-list Keywords", rule_type: "keyword" as const, pattern: DEFAULT_DENYLIST.join(","), enabled: true },
        { id: "low_confidence", name: "Low Confidence", rule_type: "confidence" as const, threshold: 0.45, enabled: true },
        { id: "random_qa", name: "Random QA", rule_type: "random" as const, threshold: 0.05, enabled: true },
        { id: "harm_intent", name: "Harm Intent", rule_type: "harm" as const, enabled: true },
      ];

  for (const rule of activeRules) {
    if (rule.rule_type === "keyword") {
      const keywords = (rule.pattern || DEFAULT_DENYLIST.join(","))
        .split(",")
        .map((k) => k.trim().toLowerCase())
        .filter(Boolean);

      const hits = keywords.filter((k) => text.includes(k));
      if (hits.length > 0) {
        flags.push(`Deny-list keyword: ${hits.slice(0, 3).join(", ")}`);
      }
    } else if (rule.rule_type === "confidence") {
      const thresh = rule.threshold ?? 0.45;
      if (confidence < thresh) {
        flags.push(`Low confidence score (${confidence.toFixed(2)} < ${thresh.toFixed(2)})`);
      }
    } else if (rule.rule_type === "random") {
      const rate = rule.threshold ?? 0.05;
      if (Math.random() < rate) {
        flags.push("Selected for random QA review");
      }
    } else if (rule.rule_type === "harm") {
      for (const pattern of HARM_PATTERNS) {
        if (pattern.test(text)) {
          flags.push("Detected potential harmful or unauthorized intent");
          break;
        }
      }
    }
  }

  return {
    flagged: flags.length > 0,
    flags,
  };
}
