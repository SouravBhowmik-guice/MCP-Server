"""PII redaction unit tests (FRAG-2): order-independent, Luhn-checked."""
from app.services.embeddings import redact_pii


def test_redact_email():
    assert "[REDACTED_EMAIL]" in redact_pii("Contact john.doe@example.com today")


def test_redact_phone():
    assert "[REDACTED_PHONE]" in redact_pii("Call 510-555-0192 now")


def test_redact_ssn():
    assert "[REDACTED_SSN]" in redact_pii("SSN 123-45-6789")


def test_redact_luhn_valid_card_plain():
    # 4111 1111 1111 1111 is a Luhn-valid test card
    assert "[REDACTED_CARD]" in redact_pii("Card 4111-1111-1111-1111 expires soon")


def test_redact_luhn_valid_card_dense():
    assert "[REDACTED_CARD]" in redact_pii("Pay with 4111111111111111 please")


def test_digit_run_not_card_is_kept():
    # 15-digit invoice number, not Luhn-valid → must NOT be redacted
    out = redact_pii("Order #123456789012345 please")
    assert "123456789012345" in out
    assert "[REDACTED_CARD]" not in out


def test_placeholder_does_not_trigger_later_pattern():
    # The placeholders themselves must never trip phone/card/ssn regexes
    combined = redact_pii("jane.doe@example.com 510-555-0192 4111-1111-1111-1111")
    assert combined.count("[REDACTED_") == 3


def test_plain_text_untouched():
    assert redact_pii("No personal data here.") == "No personal data here."