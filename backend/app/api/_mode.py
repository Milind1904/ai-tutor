import uuid
from typing import Iterable, List, Optional, Tuple, Union

from sqlalchemy.orm import Session as DBSession

from app.db import models


VALID_MODES = {"classic", "continuous", "interactive"}


class ModeValidationError(ValueError):
    pass


class SessionContextError(ValueError):
    pass


def normalize_enabled_modes(enabled_modes: Optional[Iterable[str]]) -> List[str]:
    if enabled_modes is None:
        return ["classic"]

    normalized = []
    for mode in enabled_modes:
        if mode not in VALID_MODES:
            raise ModeValidationError(f"Unknown mode: {mode}")
        if mode not in normalized:
            normalized.append(mode)

    if not normalized:
        raise ModeValidationError("At least one mode must be enabled")

    return normalized


def resolve_mode(course: models.Course, requested: Optional[str]) -> str:
    requested_mode = requested or "classic"
    if requested_mode not in VALID_MODES:
        raise ModeValidationError(f"Unknown mode: {requested_mode}")

    enabled_modes = normalize_enabled_modes(course.enabled_modes)
    if requested_mode not in enabled_modes:
        raise ModeValidationError(f"Mode {requested_mode} not enabled for course")

    return requested_mode


def get_session_course_or_404(
    db: DBSession,
    session_id: Union[str, uuid.UUID],
) -> Tuple[models.Session, models.Course]:
    try:
        parsed_session_id = uuid.UUID(str(session_id))
    except ValueError as exc:
        raise SessionContextError("Session not found") from exc

    session_record = db.query(models.Session).filter(
        models.Session.id == parsed_session_id
    ).first()
    if not session_record:
        raise SessionContextError("Session not found")

    course = db.query(models.Course).filter(
        models.Course.id == session_record.course_id
    ).first()
    if not course:
        raise SessionContextError("Course not found")

    return session_record, course
