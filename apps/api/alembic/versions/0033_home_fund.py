"""The Home Fund (docs/home-fund-round/contract.md): additions only.

- `funds`, `fund_members`, `fund_invites` and `fund_topups`;
- `transactions.fund_id`: the fund an entry was paid from (empty: private, or no fund);
- card purposes for the chat, two kinds of message to the payer, when the fund was mentioned, and
  a receipt code for an invitation that no longer works;
- the Home Fund's hourly job among the parts FinBoy watches;
- which product a subscription and a Razorpay enrollment are for, the fund's free month, and one
  open enrollment per kind, so someone on Premium can move over;
- four admin actions.
"""

import sqlalchemy as sa
from alembic import op

revision = "0033_home_fund"
down_revision = "0032_trial_setup"
branch_labels = None
depends_on = None

OPEN = "left_at IS NULL"
LIVE = "status NOT IN ('cancelled','completed','expired')"
CURRENCIES = "'AED','SAR','QAR','KWD','BHD','OMR','USD','GBP','EUR','CAD','AUD','NZD','SGD','MYR'"
PURPOSES = (
    "'consent','confirm','change_amount','undo','due_paid','due_repeat','reminder_opt_in',"
    "'web_login','link','saved','pick_item','pick_category','checkin_opt_in','coach_opt_in',"
    "'advisor_changes','advisor_undo','evening_opt_in','evening','pick_group','drop_personal',"
    "'clear_day','first_evening','stop_autopay'"
)
FUND_PURPOSES = (
    "'fund_start','fund_name','fund_language','fund_join','fund_topup','fund_same','fund_entry',"
    "'fund_amount','fund_menu','fund_limit','fund_leave','fund_entries'"
)
CODES = (
    "'provider_unavailable','invalid_audio','assistant_unavailable',"
    "'processing_failed','window_expired','interrupted','disabled','stale_message',"
    "'invalid_image','capture_unavailable','capture_busy','prompt_expired',"
    "'record_changed','amount_unclear','statement_unavailable','signup_full',"
    "'login_expired','usage_limit','web_not_available','invalid_document',"
    "'document_unavailable','premium_required','date_unclear','reply_unclear',"
    "'prompt_answered','prompt_replaced','speech_unavailable'"
)
ACTIONS = (
    "'login','login_failed','logout','password_changed','sessions_revoked','admin_created',"
    "'admin_disabled','admin_password_reset','admin_enabled','household_signed_out',"
    "'household_suspended','household_restored','household_erased','premium_granted',"
    "'autopay_cancelled','pay_link_created','payment_reconciled','signups_tidied',"
    "'messages_viewed','media_opened','feedback_viewed','feedback_screenshot_opened',"
    "'feedback_status_changed'"
)
FUND_ACTIONS = "'fund_invites_cancelled','fund_member_removed','fund_closed','fund_included'"
WATCHED = "'replies','token','evening','backup','voice','entries','places'"


def replace(table: str, name: str, condition: str) -> None:
    op.drop_constraint(op.f(f"ck_{table}_{name}"), table, type_="check")
    op.create_check_constraint(op.f(f"ck_{table}_{name}"), table, condition)


def now(name: str) -> sa.Column:
    return sa.Column(
        name, sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
    )


def moment(name: str, nullable: bool = True) -> sa.Column:
    return sa.Column(name, sa.DateTime(timezone=True), nullable=nullable)


def flag(name: str, default: str) -> sa.Column:
    return sa.Column(name, sa.Boolean(), server_default=sa.text(default), nullable=False)


def belongs(table: str, column: str, target: str, ondelete: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        [column], [f"{target}.id"], name=op.f(f"fk_{table}_{column}_{target}"), ondelete=ondelete
    )


def upgrade() -> None:
    op.create_table(
        "funds",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("source", sa.Text(), nullable=False),
        sa.Column("low_minor", sa.BigInteger()),
        flag("low_alerts", "true"),
        flag("weekly", "true"),
        flag("free", "false"),
        moment("low_told_at"),
        moment("week_told_at"),
        moment("start_told_at"),
        now("created_at"),
        moment("closed_at"),
        sa.Column("closed_by", sa.Text()),
        sa.CheckConstraint("source IN ('chat','page','offer')", name=op.f("ck_funds_source")),
        sa.CheckConstraint(
            "closed_by IN ('payer','home','admin')", name=op.f("ck_funds_closed_by")
        ),
        sa.CheckConstraint(
            "low_minor > 0 AND low_minor <= 1000000000", name=op.f("ck_funds_low_minor")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_funds")),
    )
    op.create_table(
        "fund_members",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("fund_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("role", sa.Text(), nullable=False),
        sa.Column("name", sa.Text()),
        flag("shares_categories", "true"),
        flag("shares_entries", "false"),
        now("joined_at"),
        moment("left_at"),
        moment("ended_told_at"),
        sa.CheckConstraint("role IN ('payer','home')", name=op.f("ck_fund_members_role")),
        sa.CheckConstraint("length(name) BETWEEN 1 AND 24", name=op.f("ck_fund_members_name")),
        belongs("fund_members", "fund_id", "funds", "CASCADE"),
        belongs("fund_members", "user_id", "users", "CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_fund_members")),
    )
    op.create_index(op.f("ix_fund_members_fund_id"), "fund_members", ["fund_id"])
    op.create_index(op.f("ix_fund_members_user_id"), "fund_members", ["user_id"])
    op.create_index(
        "uq_fund_members_open_user",
        "fund_members",
        ["user_id"],
        unique=True,
        postgresql_where=sa.text(OPEN),
    )
    op.create_index(
        "uq_fund_members_open_role",
        "fund_members",
        ["fund_id", "role"],
        unique=True,
        postgresql_where=sa.text(OPEN),
    )
    op.create_table(
        "fund_invites",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("fund_id", sa.Uuid(), nullable=False),
        sa.Column("role", sa.Text(), nullable=False),
        sa.Column("language", sa.Text(), nullable=False),
        sa.Column("code_digest", sa.Text(), nullable=False),
        now("created_at"),
        moment("expires_at", nullable=False),
        moment("used_at"),
        sa.Column("used_by", sa.Uuid()),
        moment("cancelled_at"),
        sa.CheckConstraint("role IN ('payer','home')", name=op.f("ck_fund_invites_role")),
        sa.CheckConstraint("language IN ('en','hi','ml')", name=op.f("ck_fund_invites_language")),
        belongs("fund_invites", "fund_id", "funds", "CASCADE"),
        belongs("fund_invites", "used_by", "users", "SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_fund_invites")),
        sa.UniqueConstraint("code_digest", name=op.f("uq_fund_invites_code_digest")),
    )
    op.create_index(op.f("ix_fund_invites_fund_id"), "fund_invites", ["fund_id"])
    op.create_index(op.f("ix_fund_invites_used_by"), "fund_invites", ["used_by"])
    op.create_table(
        "fund_topups",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("fund_id", sa.Uuid(), nullable=False),
        sa.Column("added_by", sa.Text(), nullable=False),
        sa.Column("user_id", sa.Uuid()),
        sa.Column("amount_minor", sa.BigInteger(), nullable=False),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("foreign_amount", sa.Numeric(14, 2)),
        sa.Column("foreign_currency", sa.Text()),
        sa.Column("sent_entry_id", sa.Uuid()),
        sa.Column("received_entry_id", sa.Uuid()),
        sa.Column("status", sa.Text(), server_default="counted", nullable=False),
        now("created_at"),
        now("updated_at"),
        sa.CheckConstraint("added_by IN ('payer','home')", name=op.f("ck_fund_topups_added_by")),
        sa.CheckConstraint(
            "status IN ('counted','asked','removed')", name=op.f("ck_fund_topups_status")
        ),
        sa.CheckConstraint(
            "amount_minor > 0 AND amount_minor <= 1000000000",
            name=op.f("ck_fund_topups_amount_minor"),
        ),
        sa.CheckConstraint(
            f"foreign_currency IN ({CURRENCIES})", name=op.f("ck_fund_topups_foreign_currency")
        ),
        sa.CheckConstraint(
            "(foreign_amount IS NULL) = (foreign_currency IS NULL)",
            name=op.f("ck_fund_topups_foreign_pair"),
        ),
        belongs("fund_topups", "fund_id", "funds", "CASCADE"),
        belongs("fund_topups", "user_id", "users", "SET NULL"),
        belongs("fund_topups", "sent_entry_id", "transactions", "SET NULL"),
        belongs("fund_topups", "received_entry_id", "transactions", "SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_fund_topups")),
    )
    op.create_index("ix_fund_topups_fund_id_day", "fund_topups", ["fund_id", "day"])
    for column in ("user_id", "sent_entry_id", "received_entry_id"):
        op.create_index(op.f(f"ix_fund_topups_{column}"), "fund_topups", [column])

    op.add_column("transactions", sa.Column("fund_id", sa.Uuid()))
    op.create_foreign_key(
        op.f("fk_transactions_fund_id_funds"),
        "transactions",
        "funds",
        ["fund_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(op.f("ix_transactions_fund_id"), "transactions", ["fund_id"])

    op.add_column("whatsapp_bindings", moment("fund_offered_at"))
    for column, target in (
        ("fund_id", "funds"),
        ("fund_invite_id", "fund_invites"),
        ("fund_topup_id", "fund_topups"),
    ):
        op.add_column("whatsapp_prompts", sa.Column(column, sa.Uuid()))
        op.create_foreign_key(
            op.f(f"fk_whatsapp_prompts_{column}_{target}"),
            "whatsapp_prompts",
            target,
            [column],
            ["id"],
            ondelete="CASCADE",
        )
        op.create_index(op.f(f"ix_whatsapp_prompts_{column}"), "whatsapp_prompts", [column])
    replace("whatsapp_prompts", "purpose", f"purpose IN ({PURPOSES},{FUND_PURPOSES})")
    replace(
        "whatsapp_evening_sends",
        "kind",
        "kind IN ('evening','weekly','first','fund_joined','fund_low','fund_week')",
    )
    replace("whatsapp_receipts", "error_code", f"error_code IN ({CODES},'invite_expired')")

    op.add_column(
        "subscriptions", sa.Column("product", sa.Text(), server_default="premium", nullable=False)
    )
    op.add_column("subscriptions", moment("fund_free_until"))
    op.create_check_constraint(
        op.f("ck_subscriptions_product"), "subscriptions", "product IN ('premium','home_fund')"
    )
    op.add_column(
        "razorpay_enrollments",
        sa.Column("product", sa.Text(), server_default="premium", nullable=False),
    )
    op.create_check_constraint(
        op.f("ck_razorpay_enrollments_product"),
        "razorpay_enrollments",
        "product IN ('premium','fund_month','fund_year')",
    )
    op.drop_index("ix_razorpay_enrollments_one_open", table_name="razorpay_enrollments")
    for name, kind in (
        ("ix_razorpay_enrollments_one_open", "product = 'premium'"),
        ("ix_razorpay_enrollments_one_open_fund", "product <> 'premium'"),
    ):
        op.create_index(
            name,
            "razorpay_enrollments",
            ["user_id"],
            unique=True,
            postgresql_where=sa.text(f"{LIVE} AND {kind}"),
        )
    replace("admin_events", "action", f"action IN ({ACTIONS},{FUND_ACTIONS})")
    replace("watch_checks", "name", f"name IN ({WATCHED},'fund')")


def downgrade() -> None:
    op.execute("DELETE FROM watch_checks WHERE name = 'fund'")
    replace("watch_checks", "name", f"name IN ({WATCHED})")
    op.execute(f"DELETE FROM admin_events WHERE action IN ({FUND_ACTIONS})")
    replace("admin_events", "action", f"action IN ({ACTIONS})")
    op.execute("DELETE FROM razorpay_enrollments WHERE product <> 'premium'")
    op.drop_index("ix_razorpay_enrollments_one_open_fund", table_name="razorpay_enrollments")
    op.drop_index("ix_razorpay_enrollments_one_open", table_name="razorpay_enrollments")
    op.create_index(
        "ix_razorpay_enrollments_one_open",
        "razorpay_enrollments",
        ["user_id"],
        unique=True,
        postgresql_where=sa.text(LIVE),
    )
    op.drop_constraint(
        op.f("ck_razorpay_enrollments_product"), "razorpay_enrollments", type_="check"
    )
    op.drop_column("razorpay_enrollments", "product")
    op.drop_constraint(op.f("ck_subscriptions_product"), "subscriptions", type_="check")
    op.drop_column("subscriptions", "fund_free_until")
    op.drop_column("subscriptions", "product")

    op.execute(
        "UPDATE whatsapp_receipts SET error_code = 'prompt_expired'"
        " WHERE error_code = 'invite_expired'"
    )
    replace("whatsapp_receipts", "error_code", f"error_code IN ({CODES})")
    op.execute(
        "DELETE FROM whatsapp_evening_sends WHERE kind IN ('fund_joined','fund_low','fund_week')"
    )
    replace("whatsapp_evening_sends", "kind", "kind IN ('evening','weekly','first')")
    op.execute(f"DELETE FROM whatsapp_prompts WHERE purpose IN ({FUND_PURPOSES})")
    replace("whatsapp_prompts", "purpose", f"purpose IN ({PURPOSES})")
    for column in ("fund_topup_id", "fund_invite_id", "fund_id"):
        op.drop_column("whatsapp_prompts", column)
    op.drop_column("whatsapp_bindings", "fund_offered_at")
    op.drop_column("transactions", "fund_id")
    for table in ("fund_topups", "fund_invites", "fund_members", "funds"):
        op.drop_table(table)
