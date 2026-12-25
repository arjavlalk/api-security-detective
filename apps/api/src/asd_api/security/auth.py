"""Authentication and strict tenant isolation helpers."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from asd_api.db.base import get_db
from asd_api.db.models import Assessment, OrganizationMember, User
from asd_api.security.crypto import hash_api_token


def get_current_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> User:
    """Authenticate a request using a Bearer API token."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid Bearer token.",
        )

    raw_token = authorization.split(" ", 1)[1].strip()
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Empty Bearer token.",
        )

    token_hash = hash_api_token(raw_token)
    user = db.scalar(
        select(User).where(User.api_token_hash == token_hash, User.is_active.is_(True))
    )
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or inactive API token.",
        )

    if user.api_token_expires_at is not None:
        expires_at = (
            user.api_token_expires_at
            if user.api_token_expires_at.tzinfo is not None
            else user.api_token_expires_at.replace(tzinfo=UTC)
        )
        if expires_at <= datetime.now(UTC):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Session expired. Please sign in again.",
            )
    return user


def get_authorized_assessment(
    db: Session,
    assessment_id: UUID,
    user: User,
) -> Assessment:
    """Fetch an assessment only if the user owns it or belongs to its organization."""
    assessment = db.get(Assessment, assessment_id)
    if assessment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assessment not found.",
        )

    if assessment.owner_id == user.id:
        return assessment

    if assessment.organization_id is not None:
        membership = db.scalar(
            select(OrganizationMember).where(
                OrganizationMember.organization_id == assessment.organization_id,
                OrganizationMember.user_id == user.id,
            )
        )
        if membership is not None:
            return assessment

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Assessment not found.",
    )
