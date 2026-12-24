"""How far a trial set-up got, and model outages (docs/trial-setup-round/contract.md).

- `trial_setups`: one row per household, with the first time of each step and fixed codes;
- the watch job's checks for voice notes, entries and places left;
- a receipt code for a voice note no provider could hear.
"""

import sqlalchemy as sa
from alembic import op

revision = "0032_trial_setup"
down_revision = "0031_watch"
branch_labels = None
depends_on = None

CHECKS = "'replies','token','evening','backup'"
CHECK = "ck_watch_checks_name"
CODES = (
    "'provider_unavailable','invalid_audio','assistant_unavailable',"
    "'processing_failed','window_expired','interrupted','disabled','stale_message',"
    "'invalid_image','capture_unavailable','capture_busy','prompt_expired',"
    "'record_changed','amount_unclear','statement_unavailable','signup_full',"
    "'login_expired','usage_limit','web_not_available','invalid_document',"
    "'document_unavailable','premium_required','date_unclear','reply_unclear',"
    "'prompt_answered','prompt_replaced'"
)
CODE = "ck_whatsapp_receipts_error_code"


def upgrade() -> None:
    op.create_table(
        "trial_setups",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("opened_at", sa.DateTime(timezone=True)),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("closed_at", sa.DateTime(timezone=True)),
        sa.Column("failed_at", sa.DateTime(timezone=True)),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.Column("failure", sa.Text()),
        sa.Column("reason", sa.Text()),
        sa.Column("browser", sa.Text()),
        sa.CheckConstraint(
            "failure IN ('cancelled','declined','timed_out','pin','funds','other')",
            name=op.f("ck_trial_setups_failure"),
        ),
        sa.CheckConstraint(
            "reason IN ('app','amount','autopay','later')", name=op.f("ck_trial_setups_reason")
        ),
        sa.CheckConstraint(
            "browser IN ('in_app','chrome','samsung','safari','other')",
            name=op.f("ck_trial_setups_browser"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_trial_setups_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("user_id", name=op.f("pk_trial_setups")),
    )
    op.drop_constraint(op.f(CHECK), "watch_checks", type_="check")
    op.create_check_constraint(
        op.f(CHECK), "watch_checks", f"name IN ({CHECKS},'voice','entries','places')"
    )
    op.drop_constraint(op.f(CODE), "whatsapp_receipts", type_="check")
    op.create_check_constraint(
        op.f(CODE), "whatsapp_receipts", f"error_code IN ({CODES},'speech_unavailable')"
    )


def downgrade() -> None:
    op.execute(
        "UPDATE whatsapp_receipts SET error_code = 'invalid_audio'"
        " WHERE error_code = 'speech_unavailable'"
    )
    op.drop_constraint(op.f(CODE), "whatsapp_receipts", type_="check")
    op.create_check_constraint(op.f(CODE), "whatsapp_receipts", f"error_code IN ({CODES})")
    op.execute("DELETE FROM watch_checks WHERE name IN ('voice','entries','places')")
    op.drop_constraint(op.f(CHECK), "watch_checks", type_="check")
    op.create_check_constraint(op.f(CHECK), "watch_checks", f"name IN ({CHECKS})")
    op.drop_table("trial_setups")
