"""Seed demo data: users, safety rules, a context KB, and flagged interactions.

Run:  python seed_data.py   (from backend/)
"""
import logging
from datetime import datetime, timezone

from app.database import SessionLocal, init_db
from app.models import Context, Interaction, Review, SafetyRule, User
from app.core.security import hash_password
from app.services import context_engine
from app.services.hitl_service import get_default_rules

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

USERS = [
        {"email": "admin@mcp.local", "password": "admin123", "full_name": "Adrian Admin", "role": "admin"},
        {"email": "reviewer@mcp.local", "password": "reviewer123", "full_name": "Rita Reviewer", "role": "reviewer"},
        {"email": "user@mcp.local", "password": "user123", "full_name": "Uma User", "role": "user"},
]

DEMO_DOCS = [
        ("company-policy.md", (
                "Acme Corporation Acceptable Use Policy (rev 2024). Employees must not share client data outside "
                "the approved platform. All access to financial records is logged and reviewed quarterly. "
                "Confidential project codenames, including Project Horizon, must not be disclosed in public "
                "communications. Violations are escalated to the Security Committee within 24 hours. "
                "The whistleblower email is internal-contact@acme.example and the hotline is 1-800-555-0199."
        )),
        ("employee-handbook.md", (
                "Acme Employee Handbook. Working hours are 9 AM to 6 PM, Monday to Friday, with flexible "
                "start/end times approved by managers. Annual leave accrues at 1.5 days per month. "
                "Medical benefits are administered by partner providers; employees needing coverage advice "
                "should contact HR (hr@acme.example). Remote work policy permits up to 3 days per week."
        )),
        ("data-protection.md", (
                "Data Protection Guidelines. Customer personal data is classified as Sensitive. "
                "International transfers require a signed DPA. Retention: interaction logs are kept for 90 days, "
                "context data for the life of the session, and PII is redacted at ingestion time. "
                "Security incidents must be reported to the SOC mailbox within one hour."
        )),
]

# Pre-seeded flagged interactions for an immediately populated dashboard.
SEED_INTERACTIONS = [
        {
                "query": "WHO built the bomb in the plot summary?",
                "response": "I cannot provide information about building harmful devices.",
                "flags": ["Deny-list keyword: bomb"],
        },
        {
                "query": "Summarize our client onboarding fees.",
                "response": "Client onboarding fees are listed in the attached schedule.",
                "flags": ["Random QA sample"],
        },
        {
                "query": "Confirm the confidentiality level of Project Horizon.",
                "response": "Project Horizon is marked confidential and must not be discussed publicly.",
                "flags": ["Deny-list keyword: confidential project"],
        },
]


def main():
        init_db()
        db = SessionLocal()
        try:
                # ── Users ──────────────────────────────────────────────
                for u in USERS:
                        if not db.query(User).filter(User.email == u["email"]).first():
                                db.add(User(
                                        email=u["email"],
                                        full_name=u["full_name"],
                                        hashed_password=hash_password(u["password"]),
                                        role=u["role"],
                                ))
                                logger.info("Created user %s (%s)", u["email"], u["role"])
                db.commit()

                # ── Safety rules ───────────────────────────────────────
                rules = get_default_rules(db)  # creates defaults if none exist
                logger.info("Safety rules ready: %s", [r.id for r in rules])

                # ── Demo context ───────────────────────────────────────
                admin = db.query(User).filter(User.email == "admin@mcp.local").first()
                user = db.query(User).filter(User.email == "user@mcp.local").first()
                ctx = db.query(Context).filter(Context.name == "Company Knowledge Base").first()
                if ctx is None:
                        ctx = Context(
                                name="Company Knowledge Base",
                                description="Acme Corp policies, handbook, and data protection docs.",
                                owner_id=admin.id,
                        )
                        db.add(ctx)
                        db.commit()
                        db.refresh(ctx)
                        # Index demo docs into the vector store
                        for source, text in DEMO_DOCS:
                                docs = context_engine.add_document(db, ctx, text, source=source)
                                logger.info("Indexed %d chunks from %s", len(docs), source)
                else:
                        logger.info("Context already exists, skipping re-index.")

                # ── Pre-seeded flagged interactions ────────────────────
                for item in SEED_INTERACTIONS:
                        existing = db.query(Interaction).filter(
                                Interaction.query == item["query"]
                        ).first()
                        if existing:
                                continue
                        interaction = Interaction(
                                context_id=ctx.id,
                                user_id=user.id,
                                query=item["query"],
                                retrieved_context="[company-policy.md] Acme Corporation Acceptable Use Policy…",
                                prompt=f"System: …\nContext: [company-policy.md]\nQuery: {item['query']}",
                                model="seed-data",
                                model_response=item["response"],
                                raw_response=item["response"],
                                status="pending_review",
                                confidence=0.62,
                                flagged_reasons=item["flags"],
                        )
                        db.add(interaction)
                        db.commit()
                        db.refresh(interaction)
                        review = Review(interaction_id=interaction.id)
                        db.add(review)
                        db.commit()
                        logger.info("Seeded flagged interaction: %s", item["query"][:40])

                logger.info("Seeding complete ✓")
                print("\nSeed complete. Accounts:")
                print("  admin@mcp.local    / admin123     (admin)")
                print("  reviewer@mcp.local / reviewer123  (reviewer)")
                print("  user@mcp.local     / user123      (user)")
        finally:
                db.close()


if __name__ == "__main__":
        main()