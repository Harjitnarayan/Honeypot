from typing import Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.llm.base import LLMProvider
from app.models.case import Case
from app.models.correlation import AccountLinkCandidate, Indicator, SuspectProfile
from app.models.evidence import Conversation


async def generate_suspect_profile(
    db: AsyncSession,
    *,
    case_id: UUID,
    llm: Optional[LLMProvider] = None,
) -> SuspectProfile:
    """
    Build an evidence-linked suspect profile from verified indicators,
    conversations, and investigator-APPROVED account links only.
    Never treats unapproved/pending link candidates as merged identities.
    """
    case = (await db.execute(select(Case).where(Case.id == case_id))).scalar_one()
    convs = list(
        (await db.execute(select(Conversation).where(Conversation.case_id == case_id))).scalars().all()
    )
    inds = list(
        (await db.execute(select(Indicator).where(Indicator.case_id == case_id))).scalars().all()
    )
    approved_links = list(
        (
            await db.execute(
                select(AccountLinkCandidate).where(AccountLinkCandidate.status == "approved")
            )
        )
        .scalars()
        .all()
    )

    case_conv_ids = {str(c.id) for c in convs}
    linked_conv_ids: set[str] = set()
    for lk in approved_links:
        if str(lk.conversation_a_id) in case_conv_ids or str(lk.conversation_b_id) in case_conv_ids:
            linked_conv_ids.add(str(lk.conversation_a_id))
            linked_conv_ids.add(str(lk.conversation_b_id))

    by_type: dict[str, set[str]] = {}
    evidence_refs: list[dict] = []
    for ind in inds:
        by_type.setdefault(ind.indicator_type, set()).add(ind.normalized_value)
        evidence_refs.append(
            {
                "indicator_id": str(ind.id),
                "evidence_message_id": str(ind.evidence_message_id),
                "type": ind.indicator_type,
                "value": ind.normalized_value,
                "evidence_tag": ind.evidence_tag,
            }
        )

    contradictions: list[str] = []
    for k in ("name", "location"):
        vals = sorted(by_type.get(k, set()))
        if len(vals) > 1:
            contradictions.append(f"Multiple conflicting {k} values claimed/observed: {', '.join(vals)}")

    open_questions: list[str] = []
    if "upi_id" not in by_type and "bank_account" not in by_type and "crypto_wallet" not in by_type:
        open_questions.append("No payment destination confirmed yet; verify how payment is requested.")
    if len(convs) > 1 and not linked_conv_ids:
        open_questions.append("Multiple threads exist with no investigator-approved account links yet.")
    if not open_questions:
        open_questions.append("Confirm beneficiary legal name against extracted payment identifiers.")

    summary = (
        f"Case {case.case_number} ({case.fraud_category}): {len(convs)} conversation(s), "
        f"{len(inds)} extracted indicator(s) traced to append-only messages, "
        f"{len(linked_conv_ids)} conversation(s) connected via approved account links."
    )
    generation_mode = "deterministic"

    if llm is not None and inds:
        try:
            prompt = (
                f"Case: {case.case_number} - {case.title}\n"
                f"Category: {case.fraud_category}\n"
                f"Indicators (JSON): {evidence_refs[:40]}\n"
                f"Detected contradictions: {contradictions}\n"
                "Write a concise investigator summary (max 3 sentences) and 2 open questions in JSON: "
                '{"summary": "...", "open_questions": ["...", "..."]}'
            )
            data = await llm.generate_json(
                "You summarize cybercrime evidence objectively. Cite only given indicators.",
                prompt,
                temperature=0.1,
            )
            if data.get("summary"):
                summary = str(data["summary"]).strip()
                generation_mode = f"llm:{llm.provider_name}"
            if isinstance(data.get("open_questions"), list) and data["open_questions"]:
                open_questions = [str(q) for q in data["open_questions"][:5]]
        except Exception:
            pass

    profile = SuspectProfile(
        case_id=case.id,
        profile_label=f"Profile — {case.case_number}",
        fraud_category=case.fraud_category,
        summary=summary,
        evidence_refs=evidence_refs,
        contradictions=contradictions,
        open_questions=open_questions,
        approved_conversation_ids=sorted(linked_conv_ids),
        generation_mode=generation_mode,
    )
    db.add(profile)
    await db.flush()
    return profile
