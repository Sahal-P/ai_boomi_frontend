"""A household's own categories (docs/personal-categories/contract.md).

- `personal_categories`: names a household gave ("kuri"), each counted under one main category;
- `transactions.personal_category_id` and `merchant_categories.personal_category_id`, set to null
  when a name is removed, so records and payees keep their main category;
- two card purposes: `pick_group` (which group a new name counts under) and `drop_personal`
  (remove a name at the cap of ten).
"""

import sqlalchemy as sa
from alembic import op

revision = "0029_personal_categories"
down_revision = "0028_whatsapp_trial_activation"
branch_labels = None
depends_on = None

CATEGORIES = (
    "'salary','other_income','rent','food_dining','groceries','transport','shopping','utilities',"
    "'subscriptions','travel','health','education','investments','loan_emi','fees','transfer',"
    "'farming','livestock','phone_recharge','family_events','work','friends','remittance','wages',"
    "'farm_sales','govt_benefit','other'"
)
PURPOSES = (
    "'consent','confirm','change_amount','undo','due_paid','due_repeat','reminder_opt_in',"
    "'web_login','link','saved','pick_item','pick_category','checkin_opt_in','coach_opt_in',"
    "'advisor_changes','advisor_undo','evening_opt_in','evening'"
)
NEW_PURPOSES = "'pick_group','drop_personal'"


def replace(table: str, name: str, condition: str) -> None:
    op.drop_constraint(op.f(f"ck_{table}_{name}"), table, type_="check")
    op.create_check_constraint(op.f(f"ck_{table}_{name}"), table, condition)


def _link(table: str) -> None:
    op.add_column(table, sa.Column("personal_category_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        op.f(f"fk_{table}_personal_category_id_personal_categories"),
        table,
        "personal_categories",
        ["personal_category_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(
        op.f(f"ix_{table}_personal_category_id"), table, ["personal_category_id"], unique=False
    )


def _unlink(table: str) -> None:
    op.drop_index(op.f(f"ix_{table}_personal_category_id"), table_name=table)
    op.drop_constraint(
        op.f(f"fk_{table}_personal_category_id_personal_categories"), table, type_="foreignkey"
    )
    op.drop_column(table, "personal_category_id")


def upgrade() -> None:
    op.create_table(
        "personal_categories",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("number", sa.SmallInteger(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("name_key", sa.Text(), nullable=False),
        sa.Column("category", sa.Text(), nullable=False),
        sa.Column(
            "last_used_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint(
            f"category IN ({CATEGORIES})", name=op.f("ck_personal_categories_category")
        ),
        sa.CheckConstraint("number BETWEEN 1 AND 10", name=op.f("ck_personal_categories_number")),
        sa.CheckConstraint(
            "length(name) BETWEEN 1 AND 24", name=op.f("ck_personal_categories_name")
        ),
        sa.CheckConstraint(
            "length(name_key) BETWEEN 1 AND 48", name=op.f("ck_personal_categories_name_key")
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_personal_categories_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_personal_categories")),
        sa.UniqueConstraint("user_id", "number", name="uq_personal_categories_user_number"),
        sa.UniqueConstraint("user_id", "name_key", name="uq_personal_categories_user_name"),
    )
    _link("transactions")
    _link("merchant_categories")
    replace("whatsapp_prompts", "purpose", f"purpose IN ({PURPOSES},{NEW_PURPOSES})")


def downgrade() -> None:
    # Names are lost on the way down; every record and payee keeps its main category.
    op.execute("DELETE FROM whatsapp_prompts WHERE purpose IN ('pick_group','drop_personal')")
    replace("whatsapp_prompts", "purpose", f"purpose IN ({PURPOSES})")
    _unlink("merchant_categories")
    _unlink("transactions")
    op.drop_table("personal_categories")
