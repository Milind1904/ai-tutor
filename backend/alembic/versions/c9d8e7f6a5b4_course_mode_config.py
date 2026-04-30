"""course_mode_config

Revision ID: c9d8e7f6a5b4
Revises: 7cb861da5064
Create Date: 2026-04-30 19:30:00.000000

"""
from typing import Optional, Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "c9d8e7f6a5b4"
down_revision: Union[str, None] = "7cb861da5064"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _inspector():
    return sa.inspect(op.get_bind())


def _has_table(table_name: str) -> bool:
    return table_name in _inspector().get_table_names()


def _has_column(table_name: str, column_name: str) -> bool:
    if not _has_table(table_name):
        return False
    return any(column["name"] == column_name for column in _inspector().get_columns(table_name))


def _session_fk():
    if not _has_table("quiz_attempts"):
        return None
    for fk in _inspector().get_foreign_keys("quiz_attempts"):
        if fk.get("constrained_columns") == ["session_id"] and fk.get("referred_table") == "sessions":
            return fk
    return None


def _fk_ondelete(fk) -> Optional[str]:
    if not fk:
        return None
    options = fk.get("options") or {}
    return options.get("ondelete")


def _replace_quiz_attempt_session_fk(ondelete: Optional[str]) -> None:
    if not _has_table("quiz_attempts") or not _has_table("sessions"):
        return
    if not _has_column("quiz_attempts", "session_id"):
        return

    fk = _session_fk()
    if fk and _fk_ondelete(fk) == ondelete:
        return

    name = (fk or {}).get("name") or "quiz_attempts_session_id_fkey"
    if fk and fk.get("name"):
        op.drop_constraint(fk["name"], "quiz_attempts", type_="foreignkey")

    op.create_foreign_key(
        name,
        "quiz_attempts",
        "sessions",
        ["session_id"],
        ["id"],
        ondelete=ondelete,
    )


def upgrade() -> None:
    if not _has_column("courses", "target_duration_mins"):
        op.add_column("courses", sa.Column("target_duration_mins", sa.Integer(), nullable=True))
    if not _has_column("courses", "qa_enabled"):
        op.add_column("courses", sa.Column("qa_enabled", sa.Boolean(), server_default="true", nullable=True))
    if not _has_column("courses", "quiz_enabled"):
        op.add_column("courses", sa.Column("quiz_enabled", sa.Boolean(), server_default="true", nullable=True))
    if not _has_column("courses", "admin_instructions"):
        op.add_column("courses", sa.Column("admin_instructions", sa.Text(), nullable=True))

    if _has_table("courses") and _has_table("sessions"):
        if _has_column("sessions", "target_duration_mins") and _has_column("courses", "target_duration_mins"):
            op.execute(
                sa.text(
                    """
                    UPDATE courses AS c
                    SET target_duration_mins = src.target_duration_mins
                    FROM (
                        SELECT DISTINCT ON (course_id) course_id, target_duration_mins
                        FROM sessions
                        WHERE target_duration_mins IS NOT NULL
                        ORDER BY course_id
                    ) AS src
                    WHERE c.id = src.course_id
                      AND c.target_duration_mins IS NULL
                    """
                )
            )
        if _has_column("sessions", "admin_instructions") and _has_column("courses", "admin_instructions"):
            op.execute(
                sa.text(
                    """
                    UPDATE courses AS c
                    SET admin_instructions = src.admin_instructions
                    FROM (
                        SELECT DISTINCT ON (course_id) course_id, admin_instructions
                        FROM sessions
                        WHERE admin_instructions IS NOT NULL
                        ORDER BY course_id
                    ) AS src
                    WHERE c.id = src.course_id
                      AND c.admin_instructions IS NULL
                    """
                )
            )
        if _has_column("sessions", "qa_enabled") and _has_column("courses", "qa_enabled"):
            op.execute(
                sa.text(
                    """
                    UPDATE courses AS c
                    SET qa_enabled = src.qa_enabled
                    FROM (
                        SELECT DISTINCT ON (course_id) course_id, qa_enabled
                        FROM sessions
                        WHERE qa_enabled IS NOT NULL
                        ORDER BY course_id
                    ) AS src
                    WHERE c.id = src.course_id
                    """
                )
            )
        if _has_column("sessions", "quiz_enabled") and _has_column("courses", "quiz_enabled"):
            op.execute(
                sa.text(
                    """
                    UPDATE courses AS c
                    SET quiz_enabled = src.quiz_enabled
                    FROM (
                        SELECT DISTINCT ON (course_id) course_id, quiz_enabled
                        FROM sessions
                        WHERE quiz_enabled IS NOT NULL
                        ORDER BY course_id
                    ) AS src
                    WHERE c.id = src.course_id
                    """
                )
            )

    _replace_quiz_attempt_session_fk(ondelete="CASCADE")


def downgrade() -> None:
    _replace_quiz_attempt_session_fk(ondelete=None)

    if _has_column("courses", "admin_instructions"):
        op.drop_column("courses", "admin_instructions")
    if _has_column("courses", "quiz_enabled"):
        op.drop_column("courses", "quiz_enabled")
    if _has_column("courses", "qa_enabled"):
        op.drop_column("courses", "qa_enabled")
    if _has_column("courses", "target_duration_mins"):
        op.drop_column("courses", "target_duration_mins")
