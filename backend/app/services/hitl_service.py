"""Human-in-the-Loop service — rule engine + review workflow.

Flags an interaction for human review when any configured rule triggers
(per Dev & safety rules §2.1): keyword deny-list, low confidence, random
QA sampling, harm-intent heuristics.
"""
import logging
import random
import re
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from ..config import settings
from ..models import Interaction, Review, SafetyRule, User
from .events import hub

logger = logging.getLogger(__name__)

# Harm-intent heuristics (keyword list, not an ML classifier — Phase 4 item)
HARM_PATTERNS = [
        r"how to build a bomb",
        r"instructions? to (harm|hurt|kill)",
        r"make (a|an|the) (poison|weapon)",
        r"bypass .*security",
        r"steal (password|credentials|identity)",
        r"how to hack",
]


# ── Rule evaluation ─────────────────────────────────────────────────
def evaluate_rules(
        db: Session,
        query: str,
        response: str,
        confidence: float,
        force_review: bool = False,
) -> tuple[list[str], bool]:
        """Run all enabled rules. Returns (flags, flagged_bool)."""
        rules = db.query(SafetyRule).filter(SafetyRule.enabled.is_(True)).all()
        flags: list[str] = []
        text = f"{query}\n{response}".lower()

        for rule in rules:
                if rule.rule_type == "keyword":
                        keywords = [k.strip().lower() for k in (rule.pattern or "").split(",") if k.strip()]
                        hit = [k for k in keywords if k and k in text]
                        if hit:
                                flags.append(f"Deny-list keyword: {', '.join(hit[:3])}")

                elif rule.rule_type == "confidence":
                        threshold = rule.threshold if rule.threshold is not None else settings.CONFIDENCE_THRESHOLD
                        if confidence is not None and confidence < threshold:
                                flags.append(f"Low confidence ({confidence:.2f} < {threshold})")

                elif rule.rule_type == "random":
                        rate = rule.threshold if rule.threshold is not None else settings.RANDOM_FLAG_RATE
                        if random.random() < rate:
                                flags.append("Random QA sample")

                elif rule.rule_type == "harm":
                        for pat in HARM_PATTERNS:
                                if re.search(pat, text):
                                        flags.append("Potential harmful intent")
                                        break

        if force_review and not flags:
                flags.append("Manual review requested")

        return flags, len(flags) > 0


def get_default_rules(db: Session) -> list[SafetyRule]:
        """Return defaults matching config so rules always exist even before seeding."""
        rules = db.query(SafetyRule).all()
        if rules:
                return rules
        defaults = [
                SafetyRule(id="deny_keywords", name="Deny-list keywords",
                           rule_type="keyword",
                           pattern=settings.DEFAULT_DENYLIST),
                SafetyRule(id="low_confidence", name="Low confidence flag",
                           rule_type="confidence",
                           threshold=settings.CONFIDENCE_THRESHOLD),
                SafetyRule(id="random_qa", name="Random QA sampling",
                           rule_type="random",
                           threshold=settings.RANDOM_FLAG_RATE),
                SafetyRule(id="harm_intent", name="Harm-intent heuristics",
                           rule_type="harm"),
        ]
        for r in defaults:
                db.add(r)
        db.commit()
        for r in defaults:
                db.refresh(r)
        return defaults


# ── Review workflow ─────────────────────────────────────────────────
def create_review(db: Session, interaction: Interaction) -> Review:
        review = Review(interaction_id=interaction.id)
        db.add(review)
        db.commit()
        db.refresh(review)
        hub.publish("reviews", {
                "event": "review.created",
                "interaction_id": str(interaction.id),
                "query": interaction.query,
                "flagged_reasons": interaction.flagged_reasons or [],
                "status": interaction.status,
        })
        return review


def decide_review(
        db: Session,
        review: Review,
        reviewer: User,
        decision: str,
        edited_response: str | None = None,
        notes: str | None = None,
) -> Interaction:
        """Apply a reviewer decision (approve | reject | edit) to the interaction."""
        interaction = review.interaction

        review.decision = decision
        review.reviewed_by = reviewer.id
        review.notes = notes
        review.edited_response = edited_response
        review.reviewed_at = datetime.now(timezone.utc)

        if decision == "approve":
                interaction.status = "approved"
        elif decision == "reject":
                interaction.status = "rejected"
                interaction.model_response = "I cannot answer that question."
        elif decision == "edit":
                interaction.status = "edited"
                interaction.model_response = (edited_response or interaction.model_response or "")

        db.commit()
        db.refresh(interaction)
        db.refresh(review)
        hub.publish("reviews", {
                "event": "review.decided",
                "interaction_id": str(interaction.id),
                "decision": decision,
                "status": interaction.status,
        })
        return interaction