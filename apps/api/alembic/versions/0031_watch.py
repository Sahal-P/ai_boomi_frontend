"""Watching FinBoy, and stopping AutoPay in WhatsApp (docs/safety-net-round/contract.md).

- `watch_checks`: what the watch job last found, one row per check;
- one more card purpose, `stop_autopay`: "Stop AutoPay?".
"""

import sqlalchemy as sa
from alembic import op

revision = "0031_watch"
down_revision = "0030_first_evening"
branch_labels = None
depends_on = None

PURPOSES = (
    "'consent','confirm','change_amount','undo','due_paid','due_repeat','reminder_opt_in',"
    "'web_login','link','saved','pick_item','pick_category','checkin_opt_in','coach_opt_in',"
    "'advisor_changes','advisor_undo','evening_opt_in','evening','pick_group','drop_personal',"
    "'clear_day','first_evening'"
)
PURPOSE = "ck_whatsapp_prompts_purpose"


def upgrade() -> None:
    op.create_table(
        "watch_checks",
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("state", sa.Text(), nullable=False),
        sa.Column("since", sa.DateTime(timezone=True), nullable=False),
        sa.Column("checked_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_ok_at", sa.DateTime(timezone=True)),
        sa.Column("expires_at", sa.DateTime(timezone=True)),
        sa.Column("failures", sa.Integer()),
        sa.Column("told", sa.Text()),
        sa.Column("told_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint(
            "name IN ('replies','token','evening','backup')", name=op.f("ck_watch_checks_name")
        ),
        sa.CheckConstraint(
            "state IN ('ok','soon','urgent','failing')", name=op.f("ck_watch_checks_state")
        ),
        sa.CheckConstraint(
            "told IN ('soon','urgent','failing')", name=op.f("ck_watch_checks_told")
        ),
        sa.PrimaryKeyConstraint("name", name=op.f("pk_watch_checks")),
    )
    op.drop_constraint(op.f(PURPOSE), "whatsapp_prompts", type_="check")
    op.create_check_constraint(
        op.f(PURPOSE), "whatsapp_prompts", f"purpose IN ({PURPOSES},'stop_autopay')"
    )


def downgrade() -> None:
    op.execute("DELETE FROM whatsapp_prompts WHERE purpose = 'stop_autopay'")
    op.drop_constraint(op.f(PURPOSE), "whatsapp_prompts", type_="check")
    op.create_check_constraint(op.f(PURPOSE), "whatsapp_prompts", f"purpose IN ({PURPOSES})")
    op.drop_table("watch_checks")
