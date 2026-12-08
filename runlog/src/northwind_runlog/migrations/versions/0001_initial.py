import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "jobs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("started_at", sa.String(), nullable=False),
        sa.Column("finished_at", sa.String()),
    )
    op.create_table(
        "trials",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "job_id", sa.Uuid(), sa.ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("task_type", sa.String()),
        sa.Column("model", sa.String()),
        sa.Column("reward", sa.Float()),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("data", JSONB(), nullable=False),
        sa.UniqueConstraint("job_id", "name", name="uq_trials_job_name"),
    )
    op.create_index("ix_trials_started_at", "trials", ["started_at"])
    op.create_index("ix_trials_task_type_model", "trials", ["task_type", "model"])
    op.create_table(
        "steps",
        sa.Column(
            "trial_id", sa.Uuid(), sa.ForeignKey("trials.id", ondelete="CASCADE"), primary_key=True
        ),
        sa.Column("step_id", sa.Integer(), primary_key=True),
        sa.Column("data", JSONB(), nullable=False),
    )
    op.create_table(
        "world_events",
        sa.Column(
            "trial_id", sa.Uuid(), sa.ForeignKey("trials.id", ondelete="CASCADE"), primary_key=True
        ),
        sa.Column("service", sa.String(), primary_key=True),
        sa.Column("seq", sa.Integer(), primary_key=True),
        sa.Column("ts", sa.DateTime(timezone=True), nullable=False),
        sa.Column("data", JSONB(), nullable=False),
    )
    op.create_index("ix_world_events_trial_ts", "world_events", ["trial_id", "ts"])


def downgrade() -> None:
    op.drop_table("world_events")
    op.drop_table("steps")
    op.drop_table("trials")
    op.drop_table("jobs")
