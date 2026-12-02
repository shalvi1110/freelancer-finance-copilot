"""
Celery tasks for invoices app:
  - score_invoice_risk: run risk model after invoice save
  - mark_overdue_invoices: Celery Beat job, runs nightly
"""
from celery import shared_task
import logging

logger = logging.getLogger(__name__)


@shared_task
def score_invoice_risk(invoice_id: int):
    """Score an invoice and persist risk fields."""
    from .models import Invoice
    from ml.risk_model import score_invoice

    try:
        invoice = Invoice.objects.select_related('client').get(id=invoice_id)
        score_invoice(invoice)
    except Invoice.DoesNotExist:
        logger.warning(f"Invoice {invoice_id} not found for risk scoring.")
    except Exception as e:
        logger.exception(f"Risk scoring failed for invoice {invoice_id}: {e}")


@shared_task
def mark_overdue_invoices():
    """
    Nightly Celery Beat job: change status to 'overdue' for
    invoices past due_date that are still 'sent'.
    """
    from datetime import date
    from .models import Invoice

    today = date.today()
    updated = Invoice.objects.filter(
        status='sent',
        due_date__lt=today,
    ).update(status='overdue')

    logger.info(f"Marked {updated} invoices as overdue.")
    return updated
