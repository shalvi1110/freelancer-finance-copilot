"""
ml/risk_model.py – Late-payment risk model.

Features:
  - client_avg_delay_days
  - client_late_ratio
  - client_invoices_paid_count
  - invoice_amount
  - amount_vs_client_avg (ratio)
  - payment_terms_days (due_date - issue_date)
  - issue_month

Models trained: Logistic Regression (baseline) + Gradient Boosting.
Best is saved to artifacts/risk_model.joblib.
"""
import os
import logging
import numpy as np

logger = logging.getLogger(__name__)

ARTIFACTS_DIR = os.path.join(os.path.dirname(__file__), 'artifacts')
MODEL_PATH = os.path.join(ARTIFACTS_DIR, 'risk_model.joblib')

COLD_START_THRESHOLD = 3  # Minimum paid invoices before we trust the score


def build_features(invoice) -> np.ndarray | None:
    """
    Build feature vector for a single Invoice instance.
    Returns None if the client has too few paid invoices (cold start).
    """
    client = invoice.client
    if client.invoices_paid_count < COLD_START_THRESHOLD:
        return None

    client_avg = float(invoice.total_amount) if client.invoices_paid_count == 0 else None
    amount = float(invoice.total_amount)

    # Avoid division by zero for avg
    if client.invoices_paid_count > 0 and client_avg is not None:
        amount_vs_avg = amount / max(client_avg, 1.0)
    else:
        amount_vs_avg = 1.0

    terms = (invoice.due_date - invoice.issue_date).days

    return np.array([[
        float(client.avg_delay_days),
        float(client.late_ratio),
        float(client.invoices_paid_count),
        amount,
        amount_vs_avg,
        terms,
        invoice.issue_date.month,
    ]])


def score_invoice(invoice):
    """
    Score an invoice and update its risk_score, risk_label, predicted_pay_date.
    Call after invoice save (via Celery task).
    """
    from datetime import timedelta

    features = build_features(invoice)
    if features is None:
        invoice.risk_score = None
        invoice.risk_label = None
        invoice.predicted_pay_date = None
        invoice.save(update_fields=['risk_score', 'risk_label', 'predicted_pay_date'])
        return

    model = _load_model()
    if model is None:
        return

    try:
        prob = float(model.predict_proba(features)[0][1])
    except Exception as e:
        logger.error(f"Risk model scoring failed: {e}")
        return

    label = 'low' if prob < 0.33 else ('medium' if prob < 0.66 else 'high')
    median_delay = int(invoice.client.avg_delay_days)
    predicted_pay = invoice.due_date + timedelta(days=median_delay)

    invoice.risk_score = prob
    invoice.risk_label = label
    invoice.predicted_pay_date = predicted_pay
    invoice.save(update_fields=['risk_score', 'risk_label', 'predicted_pay_date'])


_cached_model = None


def _load_model():
    global _cached_model
    if _cached_model is not None:
        return _cached_model
    if not os.path.exists(MODEL_PATH):
        return None
    try:
        import joblib
        _cached_model = joblib.load(MODEL_PATH)
        logger.info("Risk model loaded from disk.")
        return _cached_model
    except Exception as e:
        logger.error(f"Could not load risk model: {e}")
        return None
