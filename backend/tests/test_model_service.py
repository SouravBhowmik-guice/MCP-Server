"""Model proxy unit tests: text extraction and confidence heuristic.

The confidence heuristic must be monotonic: common tokens (logprob near 0)
yield HIGH confidence; rare tokens (logprob very negative) yield LOW.
"""
from app.services.model_service import model_proxy, ModelProxy


def test_extract_text_no_choices():
    assert ModelProxy._extract_text({"choices": []}) == ""


def test_extract_text_from_message():
    data = {"choices": [{"message": {"content": "hello world"}}]}
    assert ModelProxy._extract_text(data) == "hello world"


def test_extract_text_no_content():
    data = {"choices": [{"message": {}}]}
    assert ModelProxy._extract_text(data) == ""


# ── Confidence ─────────────────────────────────────────────────────
def test_confidence_fallback_no_logprobs():
    data = {"choices": [{"message": {"content": "x"}}]}
    assert model_proxy._extract_confidence(data) == 0.5


def test_confidence_fallback_empty_content_logprobs():
    data = {"choices": [{"message": {}, "logprobs": {"content": []}}]}
    assert model_proxy._extract_confidence(data) == 0.5


def test_confidence_is_high_for_confident_tokens():
    data = {"choices": [{"message": {"content": "x"}, "logprobs": {"content": [
        {"logprob": -0.05}, {"logprob": -0.1}, {"logprob": -0.2}]}}]}
    conf = model_proxy._extract_confidence(data)
    assert conf > 0.7, f"expected high confidence, got {conf}"


def test_confidence_is_low_for_uncertain_tokens():
    data = {"choices": [{"message": {"content": "x"}, "logprobs": {"content": [
        {"logprob": -5.0}, {"logprob": -6.0}, {"logprob": -7.0}]}}]}
    conf = model_proxy._extract_confidence(data)
    assert conf < 0.05, f"expected low confidence, got {conf}"


def test_confidence_monotonic_not_inverted():
    confident = {"choices": [{"message": {"content": "x"}, "logprobs": {"content": [
        {"logprob": -0.1}, {"logprob": -0.1}]}}]}
    uncertain = {"choices": [{"message": {"content": "x"}, "logprobs": {"content": [
        {"logprob": -5.0}, {"logprob": -5.0}]}}]}
    c_high = model_proxy._extract_confidence(confident)
    c_low = model_proxy._extract_confidence(uncertain)
    assert c_high > c_low, f"confidence inverted: high={c_high} low={c_low}"