"""
ml/forecast.py – 30/60-day cash-flow forecast.

Inflow:  each unpaid invoice lands on its predicted_pay_date
         (falls back to due_date when model hasn't scored it yet).
Outflow: trailing 3-month average daily spend per category projected forward.
Balance: opening_balance + cumulative(inflow - outflow) day by day.
Shortfall: balance < 0 at any point.
"""
from __future__ import annotations

import logging
from datetime import date, timedelta
from decimal import Decimal
from collections import defaultdict

logger = logging.getLogger(__name__)


def build_forecast(user, horizon_days: int = 60) -> dict:
    """
    Returns a dict with keys:
      data            – list of {date, inflow, outflow, balance}
      shortfall_expected – bool
      min_balance     – Decimal
      min_balance_date – date | None
    """
    from invoices.models import Invoice
    from expenses.models import Expense
    from payments.models import Payment

    today = date.today()
    horizon_end = today + timedelta(days=horizon_days)

    # ---- Starting cash balance as of today ---------------------------------
    # opening_balance + payments collected up to today - expenses before today
    all_payments = Payment.objects.filter(user=user)
    collected_to_date = sum(
        (Decimal(str(p.amount)) for p in all_payments if p.payment_date <= today),
        Decimal('0'),
    )
    # Fallback for any paid invoices without Payment rows
    paid_without_payment = Invoice.objects.filter(
        user=user,
        status='paid',
    ).prefetch_related('items', 'payments')
    for inv in paid_without_payment:
        if inv.total_paid == 0:
            p_date = inv.paid_date or inv.issue_date
            if p_date <= today:
                collected_to_date += Decimal(str(inv.total_amount))

    expenses_before_today = sum(
        (Decimal(str(e.amount)) for e in Expense.objects.filter(user=user, expense_date__lt=today)),
        Decimal('0'),
    )

    # ---- Inflows (unpaid invoices) -----------------------------------------
    unpaid = Invoice.objects.filter(
        user=user,
        status__in=['sent', 'draft', 'overdue'],
    ).select_related('client').prefetch_related('items', 'payments')

    inflows: dict[date, Decimal] = defaultdict(Decimal)

    for inv in unpaid:
        pay_date = inv.predicted_pay_date or inv.due_date
        if today <= pay_date <= horizon_end:
            inflows[pay_date] += Decimal(str(inv.balance_due))

    # ---- Outflows -----------------------------------------------------------
    # 1. Trailing 3-month average daily spend from past expenses (< today)
    three_months_ago = today - timedelta(days=90)
    past_expenses = Expense.objects.filter(
        user=user,
        expense_date__gte=three_months_ago,
        expense_date__lt=today,
    )

    total_past_spend = sum(
        (Decimal(str(e.amount)) for e in past_expenses),
        Decimal('0'),
    )
    daily_avg_spend = total_past_spend / Decimal('90')  # constant daily baseline

    # 2. Direct outflows for expenses dated today through horizon_end
    upcoming_expenses = Expense.objects.filter(
        user=user,
        expense_date__gte=today,
        expense_date__lte=horizon_end,
    )
    scheduled_outflows: dict[date, Decimal] = defaultdict(Decimal)
    for exp in upcoming_expenses:
        scheduled_outflows[exp.expense_date] += Decimal(str(exp.amount))

    # ---- Build day-by-day projection ----------------------------------------
    balance = Decimal(str(user.opening_balance)) + collected_to_date - expenses_before_today

    rows = []
    min_balance = balance
    min_balance_date = None
    shortfall = False

    for offset in range(horizon_days):
        day = today + timedelta(days=offset)
        inflow = inflows.get(day, Decimal('0'))
        outflow = daily_avg_spend + scheduled_outflows.get(day, Decimal('0'))
        balance = balance + inflow - outflow

        rows.append({
            'date': day.isoformat(),
            'inflow': float(round(inflow, 2)),
            'outflow': float(round(outflow, 2)),
            'balance': float(round(balance, 2)),
        })

        if balance < min_balance:
            min_balance = balance
            min_balance_date = day

        if balance < 0:
            shortfall = True

    return {
        'data': rows,
        'shortfall_expected': shortfall,
        'min_balance': float(round(min_balance, 2)),
        'min_balance_date': min_balance_date.isoformat() if min_balance_date else None,
    }
