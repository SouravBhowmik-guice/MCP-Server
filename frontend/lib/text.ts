/**
 * Text utility functions for context ingestion and safety redaction.
 */

// ── PII Patterns ─────────────────────────────────────────────────────────────
const EMAIL_REGEX = /\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b/g;
const SSN_REGEX = /\b\d{3}-?\d{2}-?\d{4}\b/g;
const PHONE_REGEX = /\b(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]\d{3}[-.\s]?\d{4}\b/g;
const CREDIT_CARD_REGEX = /\b(?:\d{4}[ -]?){3}\d{2,4}\b|\b(?:\d{4}[ -]?\d{6}[ -]?\d{5}\b)/g;

/**
 * Validates a credit card candidate using the standard Luhn algorithm.
 * Avoids redacting arbitrary numbers, order IDs, or part numbers.
 */
function isLuhnValid(candidate: string): boolean {
  const digits = candidate.replace(/\D/g, "");
  if (digits.length < 13 || digits.length > 19) return false;

  let sum = 0;
  let alternate = false;

  for (let i = digits.length - 1; i >= 0; i--) {
    let n = parseInt(digits.charAt(i), 10);
    if (alternate) {
      n *= 2;
      if (n > 9) n = n - 9;
    }
    sum += n;
    alternate = !alternate;
  }

  return sum % 10 === 0;
}

/**
 * Redacts common PII indicators (emails, phones, SSNs, and Luhn-valid payment cards)
 * before ingestion or model context passing.
 */
export function redactPii(text: string): string {
  if (!text) return "";

  let result = text
    .replace(EMAIL_REGEX, "[REDACTED_EMAIL]")
    .replace(SSN_REGEX, "[REDACTED_SSN]")
    .replace(PHONE_REGEX, "[REDACTED_PHONE]");

  result = result.replace(CREDIT_CARD_REGEX, (match) => {
    return isLuhnValid(match) ? "[REDACTED_CARD]" : match;
  });

  return result;
}

/**
 * Splits document text into overlapping chunks, attempting to break cleanly
 * at whitespace boundaries.
 */
export function chunkText(
  text: string,
  chunkSize = 1000,
  overlap = 150
): string[] {
  const normalized = text.replace(/\s+/g, " ").trim();
  if (!normalized) return [];
  if (normalized.length <= chunkSize) return [normalized];

  const chunks: string[] = [];
  let start = 0;

  while (start < normalized.length) {
    let end = Math.min(start + chunkSize, normalized.length);
    let chunk = normalized.slice(start, end);

    if (end < normalized.length) {
      const lastSpace = chunk.lastIndexOf(" ");
      if (lastSpace > chunkSize / 2) {
        end = start + lastSpace;
        chunk = normalized.slice(start, end);
      }
    }

    const trimmed = chunk.trim();
    if (trimmed) chunks.push(trimmed);

    if (end >= normalized.length) break;
    start = Math.max(start + 1, end - overlap);
  }

  return chunks;
}
