"""Record which WhatsApp households start their trial through Razorpay."""

import sqlalchemy as sa
from alembic import op

revision = "0028_whatsapp_trial_activation"
down_revision = "0027_trial_end_override"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("trial_requires_setup", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.add_column("users", sa.Column("activated_trial_ends_at", sa.DateTime(timezone=True)))
    op.add_column(
        "razorpay_enrollments",
        sa.Column("starts_trial", sa.Boolean(), server_default=sa.false(), nullable=False),
    )


def downgrade() -> None:
    if op.get_bind().scalar(
        sa.text("SELECT EXISTS (SELECT 1 FROM users WHERE trial_requires_setup)")
    ):
        raise RuntimeError("WhatsApp trial activation history exists")
    if op.get_bind().scalar(
        sa.text("SELECT EXISTS (SELECT 1 FROM razorpay_enrollments WHERE starts_trial)")
    ):
        raise RuntimeError("WhatsApp trial checkout history exists")
    op.drop_column("razorpay_enrollments", "starts_trial")
    op.drop_column("users", "activated_trial_ends_at")
    op.drop_column("users", "trial_requires_setup")
