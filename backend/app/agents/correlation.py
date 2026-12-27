from difflib import SequenceMatcher
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.correlation import AccountLinkCandidate, CorrelationMatch, Indicator
from app.models.evidence import Conversation

FUZZY_TYPES = {"name", "handle", "email", "location", "upi_id"}
FUZZY_THRESHOLD = 0.84


def _pair_key(id_a: UUID, id_b: UUID) -> tuple[UUID, UUID]:
    return (id_a, id_b) if str(id_a) < str(id_b) else (id_b, id_a)


async def run_correlation_scan(db: AsyncSession) -> dict:
    """
    Correlate all extracted indicators across conversations, platforms, and cases.
    - Separates 'exact' from 'fuzzy' matches clearly.
    - NEVER auto-merges identities; creates pending AccountLinkCandidate records.
    """
    ind_res = await db.execute(select(Indicator))
    indicators = list(ind_res.scalars().all())
    conv_res = await db.execute(select(Conversation))
    conv_map = {c.id: c for c in conv_res.scalars().all()}

    existing_matches_res = await db.execute(select(CorrelationMatch))
    existing_pairs = {
        _pair_key(m.indicator_a_id, m.indicator_b_id)
        for m in existing_matches_res.scalars().all()
    }

    existing_links_res = await db.execute(select(AccountLinkCandidate))
    existing_link_map: dict[tuple[UUID, UUID], AccountLinkCandidate] = {
        _pair_key(c.conversation_a_id, c.conversation_b_id): c
        for c in existing_links_res.scalars().all()
    }

    new_matches: list[CorrelationMatch] = []
    new_links: list[AccountLinkCandidate] = []

    for i in range(len(indicators)):
        a = indicators[i]
        for j in range(i + 1, len(indicators)):
            b = indicators[j]
            if a.conversation_id == b.conversation_id:
                continue
            if a.indicator_type != b.indicator_type:
                continue

            pk = _pair_key(a.id, b.id)
            if pk in existing_pairs:
                continue

            match_type = ""
            score = 0.0
            rationale = ""

            if a.normalized_value == b.normalized_value:
                match_type = "exact"
                score = 1.0
                rationale = f"Exact {a.indicator_type} match: '{a.normalized_value}'"
            elif a.indicator_type in FUZZY_TYPES:
                ratio = SequenceMatcher(None, a.normalized_value, b.normalized_value).ratio()
                if ratio >= FUZZY_THRESHOLD:
                    match_type = "fuzzy"
                    score = round(ratio, 3)
                    rationale = (
                        f"Fuzzy {a.indicator_type} similarity ({score:.2f}): "
                        f"'{a.normalized_value}' vs '{b.normalized_value}'"
                    )

            if not match_type:
                continue

            conv_a = conv_map.get(a.conversation_id)
            conv_b = conv_map.get(b.conversation_id)
            cross_case = a.case_id != b.case_id
            cross_platform = bool(conv_a and conv_b and conv_a.platform != conv_b.platform)

            match = CorrelationMatch(
                indicator_a_id=pk[0],
                indicator_b_id=pk[1],
                indicator_type=a.indicator_type,
                match_type=match_type,
                similarity_score=score,
                cross_case=cross_case,
                cross_platform=cross_platform,
                rationale=rationale,
            )
            db.add(match)
            await db.flush()
            existing_pairs.add(pk)
            new_matches.append(match)

            # Never auto-merge: create or update PENDING link candidate
            cpk = _pair_key(a.conversation_id, b.conversation_id)
            if cpk in existing_link_map:
                cand = existing_link_map[cpk]
                basis = list(cand.match_basis or [])
                if str(match.id) not in basis:
                    basis.append(str(match.id))
                    cand.match_basis = basis
            else:
                cand = AccountLinkCandidate(
                    conversation_a_id=cpk[0],
                    conversation_b_id=cpk[1],
                    match_basis=[str(match.id)],
                    status="pending",
                )
                db.add(cand)
                await db.flush()
                existing_link_map[cpk] = cand
                new_links.append(cand)

    await db.commit()
    return {
        "new_matches": len(new_matches),
        "new_link_candidates": len(new_links),
        "exact_matches": sum(1 for m in new_matches if m.match_type == "exact"),
        "fuzzy_matches": sum(1 for m in new_matches if m.match_type == "fuzzy"),
    }
