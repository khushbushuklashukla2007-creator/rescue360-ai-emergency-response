"""Trusted family emergency contacts CRUD endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.users import EmergencyContact, User
from app.schemas.domain import FamilyContactCreate, FamilyContactOut

router = APIRouter(prefix="/family", tags=["Family Contacts"])


@router.get("/contacts", response_model=list[FamilyContactOut])
def list_contacts(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[FamilyContactOut]:
    rows = (
        db.query(EmergencyContact)
        .filter(
            EmergencyContact.owner_user_id == current_user.id,
            EmergencyContact.is_active.is_(True),
        )
        .order_by(EmergencyContact.created_at.desc())
        .all()
    )
    return [FamilyContactOut.model_validate(r) for r in rows]


@router.post("/contacts", response_model=FamilyContactOut, status_code=status.HTTP_201_CREATED)
def add_contact(
    payload: FamilyContactCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FamilyContactOut:
    contact = EmergencyContact(
        owner_user_id=current_user.id,
        contact_name=payload.contact_name.strip(),
        phone=payload.phone.strip(),
        relationship_label=payload.relationship_label.strip(),
        notify_consent=payload.notify_consent,
        is_active=True,
    )
    db.add(contact)
    db.commit()
    db.refresh(contact)
    return FamilyContactOut.model_validate(contact)


@router.delete("/contacts/{contact_id}", status_code=status.HTTP_200_OK)
def delete_contact(
    contact_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    contact = (
        db.query(EmergencyContact)
        .filter(
            EmergencyContact.id == contact_id,
            EmergencyContact.owner_user_id == current_user.id,
            EmergencyContact.is_active.is_(True),
        )
        .first()
    )
    if contact is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Contact not found")
    contact.is_active = False
    db.commit()
    return {"ok": True, "deleted_id": contact_id}
