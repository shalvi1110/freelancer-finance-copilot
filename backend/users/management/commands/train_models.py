"""
Management command: train_models

Trains the risk model (and optionally the categorizer).

Usage:
    python manage.py train_models
    python manage.py train_models --categorizer
"""
import logging
from django.core.management.base import BaseCommand

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Train ML models: risk model (always) and categorizer (optional).'

    def add_arguments(self, parser):
        parser.add_argument(
            '--categorizer',
            action='store_true',
            help='Also train the expense categorizer (requires corrected expense rows).',
        )

    def handle(self, *args, **options):
        self.stdout.write('Training risk model...')
        try:
            from ml.train_risk import train_risk_model
            result = train_risk_model()
            self.stdout.write(self.style.SUCCESS(f"Risk model trained. Best: {result['best']}"))
            for name, m in result['metrics'].items():
                self.stdout.write(f"  {name}: {m}")
        except Exception as e:
            self.stderr.write(self.style.ERROR(f"Risk model training failed: {e}"))

        if options['categorizer']:
            self.stdout.write('Training categorizer...')
            try:
                from ml.categorizer import train_categorizer
                result = train_categorizer()
                if result:
                    self.stdout.write(self.style.SUCCESS(f"Categorizer trained: {result}"))
                else:
                    self.stdout.write(self.style.WARNING('Not enough data to train categorizer.'))
            except Exception as e:
                self.stderr.write(self.style.ERROR(f"Categorizer training failed: {e}"))
