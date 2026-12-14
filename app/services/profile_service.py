"""Career profile aggregation and verification helpers."""

from __future__ import annotations

from app.extensions import db
from app.models.user import (
    AdditionalItem,
    Certification,
    Education,
    Experience,
    Project,
    Skill,
    User,
    UserProfile,
)


def get_or_create_profile(user: User) -> UserProfile:
    """Ensure every user has a UserProfile row."""
    if user.profile is None:
        profile = UserProfile(
            user_id=user.id,
            full_name=user.full_name,
            email=user.email,
        )
        db.session.add(profile)
        db.session.commit()
        return profile
    return user.profile


def serialize_user_profile(user: User) -> dict:
    """Return complete verified career profile dictionary for resume generation & AI grounding."""
    profile = get_or_create_profile(user)
    return {
        "profile": profile.to_dict(),
        "educations": [e.to_dict() for e in user.educations],
        "experiences": [e.to_dict() for e in user.experiences],
        "projects": [p.to_dict() for p in user.projects],
        "skills": [s.to_dict() for s in user.skills],
        "certifications": [c.to_dict() for c in user.certifications],
        "additional_items": [a.to_dict() for a in user.additional_items],
    }


def get_confirmed_skill_names(user: User) -> list[str]:
    """Return only explicitly confirmed skill names from the user's profile."""
    return [s.name for s in user.skills if s.is_confirmed]


def reorder_user_records(model_cls, user_id: int, ordered_ids: list[int]) -> None:
    """Persist display_order for user-owned profile child items."""
    items = model_cls.query.filter_by(user_id=user_id).all()
    by_id = {item.id: item for item in items}
    order_idx = 0
    for item_id in ordered_ids:
        if item_id in by_id:
            by_id[item_id].display_order = order_idx
            order_idx += 1
    for item in items:
        if item.id not in ordered_ids:
            item.display_order = order_idx
            order_idx += 1
    db.session.commit()
