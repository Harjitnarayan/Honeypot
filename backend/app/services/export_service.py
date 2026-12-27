import csv
import io
from datetime import datetime, timezone
from uuid import UUID

from openpyxl import Workbook
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit import ExportRecord
from app.models.case import Case
from app.models.correlation import CorrelationMatch, Indicator, SuspectProfile
from app.models.evidence import Conversation, EvidenceMessage
from app.security.hashing import sha256_bytes
from app.services.audit_service import append_audit_log


async def _gather_case_export_data(db: AsyncSession, case_id: UUID) -> dict:
    case = (await db.execute(select(Case).where(Case.id == case_id))).scalar_one()
    convs = list(
        (await db.execute(select(Conversation).where(Conversation.case_id == case_id))).scalars().all()
    )
    conv_ids = [c.id for c in convs]
    messages: list[EvidenceMessage] = []
    if conv_ids:
        messages = list(
            (
                await db.execute(
                    select(EvidenceMessage)
                    .where(EvidenceMessage.conversation_id.in_(conv_ids))
                    .order_by(EvidenceMessage.received_or_sent_at.asc())
                )
            )
            .scalars()
            .all()
        )
    indicators = list(
        (await db.execute(select(Indicator).where(Indicator.case_id == case_id))).scalars().all()
    )
    matches = list((await db.execute(select(CorrelationMatch))).scalars().all())
    profiles = list(
        (
            await db.execute(
                select(SuspectProfile)
                .where(SuspectProfile.case_id == case_id)
                .order_by(SuspectProfile.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    return {
        "case": case,
        "conversations": convs,
        "messages": messages,
        "indicators": indicators,
        "matches": matches,
        "profiles": profiles,
    }


def _build_csv_bytes(data: dict) -> tuple[bytes, int]:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        ["indicator_id", "type", "raw_value", "normalized_value", "evidence_tag", "method", "confidence", "source_message_id"]
    )
    for ind in data["indicators"]:
        writer.writerow(
            [
                str(ind.id),
                ind.indicator_type,
                ind.raw_value,
                ind.normalized_value,
                ind.evidence_tag,
                ind.extraction_method,
                f"{ind.confidence:.2f}",
                str(ind.evidence_message_id),
            ]
        )
    return buf.getvalue().encode("utf-8"), len(data["indicators"])


def _build_xlsx_bytes(data: dict) -> tuple[bytes, int]:
    wb = Workbook()
    ws_ind = wb.active
    ws_ind.title = "Indicators"
    ws_ind.append(
        ["indicator_id", "type", "raw_value", "normalized_value", "evidence_tag", "method", "confidence", "source_message_id"]
    )
    for ind in data["indicators"]:
        ws_ind.append(
            [
                str(ind.id),
                ind.indicator_type,
                ind.raw_value,
                ind.normalized_value,
                ind.evidence_tag,
                ind.extraction_method,
                float(f"{ind.confidence:.2f}"),
                str(ind.evidence_message_id),
            ]
        )

    ws_msg = wb.create_sheet("EvidenceMessages")
    ws_msg.append(["message_id", "conversation_id", "direction", "sender_role", "body_text", "sha256", "timestamp"])
    for m in data["messages"]:
        ws_msg.append(
            [
                str(m.id),
                str(m.conversation_id),
                m.direction,
                m.sender_role,
                m.body_text,
                m.message_sha256,
                m.received_or_sent_at.isoformat(),
            ]
        )

    bio = io.BytesIO()
    wb.save(bio)
    return bio.getvalue(), len(data["indicators"]) + len(data["messages"])


def _build_pdf_bytes(data: dict, generated_at: datetime) -> tuple[bytes, int]:
    case: Case = data["case"]
    bio = io.BytesIO()
    c = canvas.Canvas(bio, pagesize=A4)
    width, height = A4
    y = height - 50
    pages = 1

    def line(text: str, font: str = "Helvetica", size: int = 10, dy: int = 15):
        nonlocal y, pages
        if y < 60:
            c.showPage()
            pages += 1
            y = height - 50
        c.setFont(font, size)
        c.drawString(48, y, text[:110])
        y -= dy

    line("TN Police Hackathon 2026 — Evidence-Linked Case Report", "Helvetica-Bold", 14, 22)
    line(f"Case Number: {case.case_number} | Status: {case.status}", "Courier", 10, 16)
    line(f"Title: {case.title}", "Helvetica-Bold", 11, 16)
    line(f"Fraud Category: {case.fraud_category}", "Helvetica", 10, 16)
    line(f"Generated (UTC): {generated_at.isoformat()}", "Courier", 9, 20)

    if data["profiles"]:
        prof: SuspectProfile = data["profiles"][0]
        line("Latest Suspect Profile Summary:", "Helvetica-Bold", 11, 16)
        line(prof.summary, "Helvetica", 10, 16)
        for q in prof.open_questions:
            line(f"  ? Open Question: {q}", "Helvetica", 9, 14)
        for ct in prof.contradictions:
            line(f"  ! Contradiction: {ct}", "Helvetica", 9, 14)
        y -= 8

    line(f"Extracted Indicators ({len(data['indicators'])})", "Helvetica-Bold", 11, 16)
    for ind in data["indicators"][:60]:
        line(
            f"[{ind.indicator_type}] {ind.normalized_value} ({ind.evidence_tag}) src={str(ind.evidence_message_id)[:8]}",
            "Courier",
            8,
            12,
        )

    y -= 10
    line(f"Evidence Messages ({len(data['messages'])})", "Helvetica-Bold", 11, 16)
    for m in data["messages"][:40]:
        line(
            f"{m.direction.upper()} {m.sender_role}: {m.body_text[:72]} (sha256:{m.message_sha256[:10]})",
            "Courier",
            8,
            12,
        )

    c.save()
    return bio.getvalue(), pages


async def create_hashed_export(
    db: AsyncSession,
    *,
    case_id: UUID,
    fmt: str,
    requested_by: UUID,
    actor_role: str,
) -> tuple[bytes, str, str, ExportRecord]:
    fmt = fmt.lower()
    if fmt not in ("pdf", "csv", "xlsx"):
        raise ValueError(f"Unsupported export format '{fmt}'.")

    now = datetime.now(timezone.utc)
    data = await _gather_case_export_data(db, case_id)
    case_num = data["case"].case_number
    ts_slug = now.strftime("%Y%m%dT%H%M%SZ")

    if fmt == "csv":
        content, count = _build_csv_bytes(data)
        mime = "text/csv"
    elif fmt == "xlsx":
        content, count = _build_xlsx_bytes(data)
        mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    else:
        content, count = _build_pdf_bytes(data, now)
        mime = "application/pdf"

    file_hash = sha256_bytes(content)
    filename = f"{case_num}_{ts_slug}.{fmt}"

    record = ExportRecord(
        case_id=case_id,
        format=fmt,
        filename=filename,
        sha256_hash=file_hash,
        row_or_page_count=count,
        requested_by=requested_by,
        created_at=now,
    )
    db.add(record)
    await db.flush()

    await append_audit_log(
        db,
        action="EXPORT_CREATED",
        entity_type="export_record",
        entity_id=str(record.id),
        payload_json={
            "case_number": case_num,
            "format": fmt,
            "filename": filename,
            "sha256_hash": file_hash,
            "row_or_page_count": count,
        },
        actor_id=requested_by,
        actor_role=actor_role,
    )
    await db.commit()
    return content, filename, mime, record
