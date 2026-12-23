"""A new household's first evening, and clearing a day (docs/day-two-round/contract.md).

- `whatsapp_evening_sends.kind` also takes `first`: the one message on the first evening;
- two more card purposes: `first_evening`, that message's card, and `clear_day`: "Remove today's
  5 entries?" and putting them back.
"""

from alembic import op

revision = "0030_first_evening"
down_revision = "0029_personal_categories"
branch_labels = None
depends_on = None

PURPOSES = (
    "'consent','confirm','change_amount','undo','due_paid','due_repeat','reminder_opt_in',"
    "'web_login','link','saved','pick_item','pick_category','checkin_opt_in','coach_opt_in',"
    "'advisor_changes','advisor_undo','evening_opt_in','evening','pick_group','drop_personal'"
)


def replace(table: str, name: str, condition: str) -> None:
    op.drop_constraint(op.f(f"ck_{table}_{name}"), table, type_="check")
    op.create_check_constraint(op.f(f"ck_{table}_{name}"), table, condition)


def upgrade() -> None:
    replace("whatsapp_evening_sends", "kind", "kind IN ('evening','weekly','first')")
    replace("whatsapp_prompts", "purpose", f"purpose IN ({PURPOSES},'clear_day','first_evening')")


def downgrade() -> None:
    op.execute("DELETE FROM whatsapp_prompts WHERE purpose IN ('clear_day','first_evening')")
    op.execute("DELETE FROM whatsapp_evening_sends WHERE kind = 'first'")
    replace("whatsapp_prompts", "purpose", f"purpose IN ({PURPOSES})")
    replace("whatsapp_evening_sends", "kind", "kind IN ('evening','weekly')")
