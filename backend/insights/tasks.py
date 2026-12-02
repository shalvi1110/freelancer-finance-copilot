"""
Celery tasks for insights app:
  - generate_forecast_for_user
  - nightly_forecasts (Beat job)
  - create_shortfall_alert
"""
from celery import shared_task
import logging

logger = logging.getLogger(__name__)


@shared_task
def generate_forecast_for_user(user_id: int, horizon_days: int = 60):
    """Regenerate the forecast for a single user and persist it."""
    from django.contrib.auth import get_user_model
    from .models import Forecast, Alert
    from ml.forecast import build_forecast

    User = get_user_model()

    try:
        user = User.objects.get(id=user_id)
    except User.DoesNotExist:
        logger.warning(f"User {user_id} not found for forecast.")
        return

    try:
        result = build_forecast(user, horizon_days=horizon_days)

        forecast = Forecast.objects.create(
            user=user,
            horizon_days=horizon_days,
            data=result['data'],
            shortfall_expected=result['shortfall_expected'],
            min_balance=result['min_balance'],
            min_balance_date=result['min_balance_date'],
        )

        if result['shortfall_expected']:
            Alert.objects.create(
                user=user,
                type='shortfall',
                message=(
                    f"⚠️ Cash shortfall predicted. "
                    f"Minimum balance: ₹{result['min_balance']:.2f} "
                    f"on {result['min_balance_date']}."
                ),
            )

        logger.info(f"Forecast generated for user {user_id}: id={forecast.id}")
        return forecast.id

    except Exception as e:
        logger.exception(f"Forecast generation failed for user {user_id}: {e}")


@shared_task
def nightly_forecasts():
    """Celery Beat job – regenerate forecasts for all active users."""
    from django.contrib.auth import get_user_model
    User = get_user_model()
    ids = list(User.objects.filter(is_active=True).values_list('id', flat=True))
    for uid in ids:
        generate_forecast_for_user.delay(uid)
    logger.info(f"Enqueued nightly forecasts for {len(ids)} users.")


@shared_task
def create_due_alerts():
    """
    Nightly Beat job – create alerts for invoices due in <= 3 days
    that don't already have an alert.
    """
    from datetime import date, timedelta
    from invoices.models import Invoice
    from .models import Alert

    soon = date.today() + timedelta(days=3)
    invoices = Invoice.objects.filter(
        status__in=['sent', 'draft'],
        due_date__lte=soon,
        due_date__gte=date.today(),
    ).select_related('user')

    for inv in invoices:
        exists = Alert.objects.filter(
            user=inv.user,
            type='invoice_due',
            invoice=inv,
        ).exists()
        if not exists:
            Alert.objects.create(
                user=inv.user,
                type='invoice_due',
                invoice=inv,
                message=f"Invoice {inv.invoice_number} is due on {inv.due_date}.",
            )
