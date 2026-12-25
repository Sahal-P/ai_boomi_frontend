"""Operator CLI for FinBoy Premium. Prints IDs, dates and counts only, never contact details.

python -m finboy.services.billing.cli run
python -m finboy.services.billing.cli status <household-uuid>
python -m finboy.services.billing.cli grant <household-uuid> --days 30
python -m finboy.services.billing.cli trial-end <household-uuid> --end-now
python -m finboy.services.billing.cli check-provider
python -m finboy.services.billing.cli fund-plans --create
python -m finboy.services.billing.cli link <household-uuid> --language hi

Locally, prefix each with `uv run --package finboy-api`.
"""

import argparse
import json
import sys
from collections import Counter
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from finboy.core.clock import IST
from finboy.core.config import LOCAL_USER_ID, Settings
from finboy.db.models.billing import BillingPayment, Subscription
from finboy.db.models.core import User
from finboy.db.session import build_engine
from finboy.services.accounts import households
from finboy.services.billing import checkout, links, plans, razorpay, renewals


def set_trial_end(session: Session, household: UUID, *, restore: bool) -> None:
    user = session.get(User, household, with_for_update=True)
    if (
        user is None
        or user.id == LOCAL_USER_ID
        or user.pilot
        or not user.joined_via
        or not user.consented_at
        or not households.active(user)
    ):
        raise ValueError("Trial override requires an active self-serve household")
    now = datetime.now(UTC)
    plan = session.get(Subscription, household)
    if (plan and plan.paid_through and plan.paid_through > now) or checkout.open_enrollment(
        session, household
    ):
        raise ValueError("Trial override requires no paid coverage or open checkout")
    user.trial_end_override = None if restore else now
    session.commit()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="finboy-billing",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("run", help="reconcile Razorpay subscriptions (the timer)")
    status = commands.add_parser("status", help="one household's plan and payment counts")
    status.add_argument("household", type=UUID)
    grant = commands.add_parser("grant", help="add days of Premium without a payment (support)")
    grant.add_argument("household", type=UUID)
    grant.add_argument("--days", type=int, choices=range(1, 367), required=True, metavar="1-366")
    trial = commands.add_parser("trial-end", help="end or restore one household's trial")
    trial.add_argument("household", type=UUID)
    when = trial.add_mutually_exclusive_group(required=True)
    when.add_argument("--end-now", action="store_true")
    when.add_argument("--restore", action="store_true")
    commands.add_parser("check-provider", help="verify every configured plan")
    fund = commands.add_parser(
        "fund-plans", help="the Home Fund's two Razorpay plans: check them, or make missing ones"
    )
    fund.add_argument(
        "--create", action="store_true", help="make each plan that isn't set; prints its ID"
    )
    pay = commands.add_parser("link", help="print a household's 7-day pay link, to send privately")
    pay.add_argument("household", type=UUID)
    pay.add_argument("--language", choices=["en", "hi", "ml"], default="en")
    args = parser.parse_args(argv)

    settings = Settings()
    provider = {"run", "check-provider", "fund-plans"}
    if args.command in provider and not settings.razorpay_configured:
        return 2
    if args.command == "fund-plans":
        return fund_plans(settings, create=args.create)
    if args.command not in provider and not settings.billing_enabled:
        print("Billing is off (BILLING_ENABLED=false); nothing to do.")
        return 0
    engine = build_engine(settings)
    factory = sessionmaker(engine, expire_on_commit=False)
    try:
        with factory() as session:
            if args.command == "run":
                with razorpay.Client(settings) as client:
                    summary = renewals.run(session, settings, client)
                print(json.dumps(summary))
                return int(summary["failed"] > 0)
            elif args.command == "status":
                plan = plans.plan_for(session, settings, args.household)
                counts = Counter(
                    session.scalars(
                        select(BillingPayment.status).where(
                            BillingPayment.user_id == args.household
                        )
                    )
                )
                print(
                    json.dumps(
                        {
                            "state": plan.state,
                            "trial_ends": _day(plan.trial_ends_at),
                            "paid_through": _day(plan.paid_through),
                            "renewal": plan.renewal,
                            "next_charge_on": str(plan.next_charge_on or "") or None,
                            "payments": dict(counts),
                        }
                    )
                )
            elif args.command == "grant":
                until = renewals.grant(session, args.household, args.days)
                print(f"Premium until {until.astimezone(IST):%d %b %Y %H:%M} IST")
            elif args.command == "trial-end":
                try:
                    set_trial_end(session, args.household, restore=args.restore)
                except ValueError as exc:
                    print(exc, file=sys.stderr)
                    return 2
                updated = plans.plan_for(session, settings, args.household)
                print(
                    json.dumps(
                        {"state": updated.state, "trial_ends_ist": _day(updated.trial_ends_at)}
                    )
                )
            elif args.command == "link":
                user = session.get(User, args.household)
                if user is None or not households.active(user) or user.pilot:
                    print("No such self-serve household.", file=sys.stderr)
                    return 2
                print(links.link(settings, user.id, user.session_epoch, args.language))
            else:
                try:
                    with razorpay.Client(settings) as client:
                        client.require_plan(settings.razorpay_plan_id or "", plans.PRICE_MINOR)
                except razorpay.Unavailable:
                    print("Configured Razorpay plan could not be verified.", file=sys.stderr)
                    return 2
                print("Razorpay monthly INR plan verified.")
                if settings.razorpay_fund_plan_id or settings.razorpay_fund_year_plan_id:
                    return fund_plans(settings, create=False)
    finally:
        engine.dispose()
    return 0


def fund_plans(settings: Settings, *, create: bool) -> int:
    """Checks both Home Fund plans against the price FinBoy shows. With `create`, makes the ones
    that aren't set and prints the settings lines to add. Plan IDs aren't secrets."""
    failed = 0
    with razorpay.Client(settings) as client:
        for product, name, setting, current in (
            (
                "fund_month",
                "FinBoy Home Fund, monthly",
                "RAZORPAY_FUND_PLAN_ID",
                settings.razorpay_fund_plan_id,
            ),
            (
                "fund_year",
                "FinBoy Home Fund, yearly",
                "RAZORPAY_FUND_YEAR_PLAN_ID",
                settings.razorpay_fund_year_plan_id,
            ),
        ):
            sold = plans.PRODUCTS[product]
            try:
                if current:
                    client.require_plan(current, sold.price_minor, sold.period)
                    print(f"{setting} is right: ₹{sold.price_minor // 100:,} {sold.period}.")
                elif create:
                    made = client.create_plan(name, sold.price_minor, sold.period)
                    print(f"{setting}={made}")
                else:
                    print(f"{setting} isn't set. Add --create to make it.", file=sys.stderr)
                    failed += 1
            except razorpay.Unavailable:
                print(f"{setting} could not be verified.", file=sys.stderr)
                failed += 1
    return 2 if failed else 0


def _day(value: object) -> str | None:
    return None if value is None else f"{value.astimezone(IST):%Y-%m-%d}"  # type: ignore[attr-defined]


if __name__ == "__main__":
    raise SystemExit(main())
