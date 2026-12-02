"""
receipts/tasks.py – Fixed OCR task.

Bug fixed: `needs_review` is a Python bool, which is not JSON serializable
when stored directly in JSONField without conversion. Convert to Python bool
explicitly (bool() call), and all other extracted fields must also be safe
JSON types.
"""
from celery import shared_task
import logging

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3)
def process_receipt_ocr(self, receipt_id):
    """
    Run OCR on a receipt image and extract vendor/date/amount.
    Marks the receipt as needs_review on success, failed on error.
    """
    from .models import Receipt
    from expenses.ocr import extract_receipt_data

    try:
        receipt = Receipt.objects.get(id=receipt_id)
        receipt.status = 'processing'
        receipt.save(update_fields=['status'])

        # Run OCR
        extracted = extract_receipt_data(receipt.file.path)

        # Suggest category for the extracted vendor/text
        suggested_category = _suggest_category(
            str(extracted.get('vendor') or ''),
            str(extracted.get('raw_text') or ''),
        )

        # ---- FIX: ensure all values are JSON-safe primitives ----
        vendor = extracted.get('vendor')
        date = extracted.get('date')
        amount = extracted.get('amount')
        confidence = extracted.get('confidence')
        needs_review = extracted.get('needs_review', True)

        receipt.raw_text = str(extracted.get('raw_text') or '')
        receipt.extracted_json = {
            'vendor':             str(vendor) if vendor is not None else None,
            'date':               str(date) if date is not None else None,
            'amount':             float(amount) if amount is not None else None,
            'confidence':         float(confidence) if confidence is not None else 0.0,
            'needs_review':       bool(needs_review),   # bool is JSON-safe
            'suggested_category': str(suggested_category),
        }
        receipt.status = 'needs_review'
        receipt.save(update_fields=['status', 'raw_text', 'extracted_json'])

        logger.info(f"OCR complete for receipt {receipt_id}")

    except Receipt.DoesNotExist:
        logger.error(f"Receipt {receipt_id} not found")
    except Exception as exc:
        logger.exception(f"OCR failed for receipt {receipt_id}: {exc}")
        try:
            receipt = Receipt.objects.get(id=receipt_id)
            receipt.status = 'failed'
            receipt.error = str(exc)
            receipt.save(update_fields=['status', 'error'])
        except Exception:
            pass
        raise self.retry(exc=exc, countdown=30)


def _suggest_category(vendor: str, text: str) -> str:
    """Keyword-based category suggestion (fast, no ML needed)."""
    try:
        from ml.categorizer import suggest_category
        return suggest_category(vendor, text)
    except Exception:
        return 'other'
