import asyncio
import json
import logging
from datetime import timezone

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload
from starlette.concurrency import iterate_in_threadpool, run_in_threadpool

from app.audit import record_audit
from app.config import Settings, get_settings
from app.database import get_db
from app.models import Conversation, Message
from app.schemas import ChatRequest, ConversationResponse, ConversationSummary, MessageResponse, Principal
from app.security import require_roles
from app.services.documents import extract_text
from app.services.rag import create_chart, index_documents, retrieve, stream_answer

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api")


def _timestamp(value):
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


@router.post("/documents")
async def upload_document(
    file: UploadFile = File(...),
    principal: Principal = Depends(require_roles(get_settings().parse_roles(get_settings().upload_roles) | get_settings().parse_roles(get_settings().admin_roles))),
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
):
    filename = (file.filename or "").split("/")[-1].split("\\")[-1]
    if file.size is not None and file.size > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"File exceeds {settings.max_upload_mb} MB limit")
    raw = await file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    if len(raw) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"File exceeds {settings.max_upload_mb} MB limit")
    await file.seek(0)
    safe_upload = UploadFile(filename=filename, file=file.file, headers=file.headers)
    filename, text = await extract_text(safe_upload)
    try:
        count = await run_in_threadpool(index_documents, text, filename, principal.tenant_id)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail="Document indexing is unavailable") from exc
    record_audit(db, principal, "document.ingest", filename)
    return {"filename": filename, "chunks_indexed": count}


@router.post("/chat/stream")
async def chat_stream(
    request: ChatRequest,
    principal: Principal = Depends(require_roles(get_settings().parse_roles(get_settings().chat_roles) | get_settings().parse_roles(get_settings().admin_roles))),
    db: Session = Depends(get_db),
):
    if request.conversation_id:
        conversation = db.scalar(
            select(Conversation).where(
                Conversation.id == request.conversation_id,
                Conversation.tenant_id == principal.tenant_id,
                Conversation.owner_id == principal.subject,
            )
        )
        if conversation is None:
            raise HTTPException(status_code=404, detail="Conversation not found")
    else:
        conversation = Conversation(
            tenant_id=principal.tenant_id,
            owner_id=principal.subject,
            title=request.message[:80],
        )
        db.add(conversation)
        db.commit()
        db.refresh(conversation)

    try:
        documents = await run_in_threadpool(retrieve, request.message, principal.tenant_id)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail="Retrieval service is unavailable") from exc

    conversation_id = conversation.id
    db.add(Message(conversation_id=conversation_id, role="user", content=request.message))
    db.commit()

    async def event_stream():
        answer_parts: list[str] = []
        try:
            stream = await run_in_threadpool(stream_answer, request.message, documents)
            async for chunk in iterate_in_threadpool(stream):
                content = chunk.content if isinstance(chunk.content, str) else ""
                if content:
                    answer_parts.append(content)
                    yield f"event: token\ndata: {json.dumps({'text': content})}\n\n"
                await asyncio.sleep(0)
            answer = "".join(answer_parts)
            db.add(Message(conversation_id=conversation_id, role="assistant", content=answer))
            from app.models import utc_now
            conversation.updated_at = utc_now()
            db.commit()
            try:
                chart = await run_in_threadpool(create_chart, answer, request.message)
                if chart:
                    yield f"event: chart\ndata: {chart.model_dump_json()}\n\n"
            except Exception:
                logger.exception("Chart generation failed for conversation %s", conversation_id)
            record_audit(db, principal, "chat.complete", conversation_id)
            yield f"event: done\ndata: {json.dumps({'conversation_id': conversation_id})}\n\n"
        except Exception:
            db.rollback()
            logger.exception("Chat stream failed for conversation %s", conversation_id)
            yield f"event: error\ndata: {json.dumps({'message': 'Chat generation failed'})}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.get("/conversations", response_model=list[ConversationSummary])
def list_conversations(
    principal: Principal = Depends(require_roles(get_settings().parse_roles(get_settings().chat_roles) | get_settings().parse_roles(get_settings().admin_roles))),
    db: Session = Depends(get_db),
):
    items = db.scalars(
        select(Conversation)
        .where(Conversation.tenant_id == principal.tenant_id, Conversation.owner_id == principal.subject)
        .order_by(Conversation.updated_at.desc())
        .limit(50)
    ).all()
    return [
        ConversationSummary(id=item.id, title=item.title, updated_at=_timestamp(item.updated_at).isoformat())
        for item in items
    ]


@router.get("/conversations/{conversation_id}", response_model=ConversationResponse)
def get_conversation(
    conversation_id: str,
    principal: Principal = Depends(require_roles(get_settings().parse_roles(get_settings().chat_roles) | get_settings().parse_roles(get_settings().admin_roles))),
    db: Session = Depends(get_db),
):
    conversation = db.scalar(
        select(Conversation)
        .options(selectinload(Conversation.messages))
        .where(
            Conversation.id == conversation_id,
            Conversation.tenant_id == principal.tenant_id,
            Conversation.owner_id == principal.subject,
        )
    )
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return ConversationResponse(
        id=conversation.id,
        title=conversation.title,
        messages=[
            MessageResponse(role=message.role, content=message.content, created_at=_timestamp(message.created_at).isoformat())
            for message in sorted(conversation.messages, key=lambda message: _timestamp(message.created_at))
        ],
    )
