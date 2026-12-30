"""AI classification (rule-based, transparent) and grounded First-Aid Assistant endpoints."""

import json

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.core.database import get_db
from app.models.common import UserRole
from app.models.emergencies import Emergency
from app.models.support import AIClassification, AuditLog, FirstAidSource
from app.models.users import User
from app.schemas.domain import (
    AIClassificationOut,
    ClassifyRequest,
    ClassifyResponse,
    FirstAidRequest,
    FirstAidResponse,
    OverrideClassificationRequest,
)
from app.services.classifier import classify_emergency, enforce_no_downgrade
from app.services.first_aid_rag import retrieve_first_aid_guidance, sync_first_aid_sources_to_db

router = APIRouter(prefix="/ai", tags=["AI & First Aid"])


@router.post("/classify", response_model=ClassifyResponse)
def classify(
    payload: ClassifyRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ClassifyResponse:
    """Return transparent rule-based category & priority suggestions."""
    res = classify_emergency(payload.description, payload.selected_category)

    if payload.emergency_id:
        emg = db.query(Emergency).filter(Emergency.id == payload.emergency_id).first()
        if emg and (emg.creator_user_id == current_user.id or current_user.role == UserRole.ADMIN):
            db.add(
                AIClassification(
                    emergency_id=emg.id,
                    predicted_category=res.predicted_category,
                    predicted_priority=res.predicted_priority,
                    confidence=res.confidence,
                    explanation=res.explanation,
                    model_version=res.model_version,
                    needs_human_review=res.needs_human_review,
                )
            )
            emg.priority = enforce_no_downgrade(
                emg.priority, res.predicted_priority, emg.priority_locked_by_human
            )
            db.commit()

    return ClassifyResponse(
        predicted_category=res.predicted_category,
        predicted_priority=res.predicted_priority,
        confidence=res.confidence,
        explanation=res.explanation,
        model_version=res.model_version,
        needs_human_review=res.needs_human_review,
    )


@router.post("/classify/{classification_id}/override", response_model=AIClassificationOut)
def override_classification(
    classification_id: str,
    payload: OverrideClassificationRequest,
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> AIClassificationOut:
    """Allow an authorized admin to override emergency priority with audit reason."""
    cls_row = db.query(AIClassification).filter(AIClassification.id == classification_id).first()
    if cls_row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Classification record not found")

    cls_row.human_override_priority = payload.priority
    cls_row.human_override_by_user_id = current_user.id
    cls_row.human_override_reason = payload.reason

    emg = db.query(Emergency).filter(Emergency.id == cls_row.emergency_id).first()
    if emg:
        emg.priority = payload.priority
        emg.priority_locked_by_human = True

    db.add(
        AuditLog(
            actor_user_id=current_user.id,
            action="ai.priority_override",
            target_type="emergency",
            target_id=cls_row.emergency_id,
            metadata_json=json.dumps({"new_priority": payload.priority.value, "reason": payload.reason}),
        )
    )
    db.commit()
    db.refresh(cls_row)
    return AIClassificationOut.model_validate(cls_row)


@router.post("/first-aid", response_model=FirstAidResponse)
def first_aid_assistant(payload: FirstAidRequest) -> FirstAidResponse:
    """Grounded first-aid guidance retrieved strictly from approved /docs/first_aid docs."""
    res = retrieve_first_aid_guidance(payload.question)
    return FirstAidResponse(
        found=res.found,
        urgent_call_112=res.urgent_call_112,
        answer=res.answer,
        disclaimer=res.disclaimer,
        citations=res.citations,
    )


@router.get("/first-aid/sources")
def list_first_aid_sources(db: Session = Depends(get_db)) -> list[dict]:
    sync_first_aid_sources_to_db(db)
    rows = db.query(FirstAidSource).order_by(FirstAidSource.title.asc()).all()
    return [
        {
            "id": r.id,
            "title": r.title,
            "publisher": r.publisher,
            "document_ref": r.document_ref,
            "version": r.version,
            "is_approved": r.is_approved,
            "reviewed_at": r.reviewed_at,
        }
        for r in rows
    ]
