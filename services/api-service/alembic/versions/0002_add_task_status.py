"""Add task processing status.

Revision ID: 0002_add_task_status
Revises: 0001_create_tasks
Create Date: 2026-12-21
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0002_add_task_status"
down_revision: Union[str, Sequence[str], None] = "0001_create_tasks"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("tasks") as batch_op:
        batch_op.add_column(
            sa.Column("status", sa.String(length=20), nullable=False, server_default="pending")
        )
        batch_op.create_check_constraint(
            "ck_tasks_status",
            "status IN ('pending', 'processing', 'completed', 'failed')",
        )
    op.execute("UPDATE tasks SET status = 'completed' WHERE completed = true")


def downgrade() -> None:
    with op.batch_alter_table("tasks") as batch_op:
        batch_op.drop_constraint("ck_tasks_status", type_="check")
        batch_op.drop_column("status")
