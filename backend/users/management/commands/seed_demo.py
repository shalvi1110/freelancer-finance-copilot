"""
Management command: seed_demo

Creates one demo user + realistic sample data so the app looks great in a demo.
Usage: python manage.py seed_demo
"""
from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from datetime import date, timedelta
from decimal import Decimal
import random

User = get_user_model()


class Command(BaseCommand):
    help = 'Seed the database with demo data.'

    def handle(self, *args, **options):
        from clients.models import Client
        from invoices.models import Invoice, InvoiceItem
        from expenses.models import Expense
        from payments.models import Payment

        # --- User ---
        user, created = User.objects.get_or_create(
            username='demo',
            defaults={
                'email': 'demo@example.com',
                'business_name': 'Demo Freelancer',
                'currency': 'INR',
                'opening_balance': Decimal('50000'),
            }
        )
        if created:
            user.set_password('demo1234')
            user.save()
            self.stdout.write('Created demo user (username=demo, password=demo1234)')
        else:
            self.stdout.write('Demo user already exists, skipping user creation.')

        # --- Clients ---
        clients_data = [
            ('Acme Corp', 'acme@corp.com', '9876543210', 'reliable'),
            ('Beta Labs', 'beta@labs.in', '9123456780', 'slow'),
            ('Gamma Tech', 'gamma@tech.io', '9000000001', 'late'),
        ]
        clients = []
        for name, email, phone, archetype in clients_data:
            c, _ = Client.objects.get_or_create(
                user=user, name=name,
                defaults={'email': email, 'phone': phone}
            )
            clients.append((c, archetype))

        # --- Invoices + Payments ---
        inv_num = 1001
        today = date.today()
        for client, archetype in clients:
            for i in range(4):
                issue = today - timedelta(days=random.randint(10, 90))
                due = issue + timedelta(days=30)
                inv, _ = Invoice.objects.get_or_create(
                    user=user,
                    invoice_number=f'INV-{inv_num}',
                    defaults={
                        'client': client,
                        'issue_date': issue,
                        'due_date': due,
                        'status': 'sent',
                    }
                )
                InvoiceItem.objects.get_or_create(
                    invoice=inv, description='Freelance Services',
                    defaults={'quantity': 1, 'unit_price': Decimal(str(random.randint(10000, 80000)))}
                )
                inv_num += 1

                # Mark some as paid
                if archetype == 'reliable' or (archetype == 'slow' and i < 2):
                    delay = 2 if archetype == 'reliable' else 15
                    paid_dt = due + timedelta(days=delay)
                    if paid_dt <= today:
                        inv.status = 'paid'
                        inv.paid_date = paid_dt
                        inv.save()
                        Payment.objects.get_or_create(
                            user=user, invoice=inv,
                            defaults={
                                'amount': inv.total_amount,
                                'payment_date': paid_dt,
                                'payment_method': 'upi',
                            }
                        )

        # --- Expenses ---
        expense_samples = [
            ('AWS Monthly', Decimal('3200'), 'software', 'Amazon Web Services'),
            ('Figma License', Decimal('800'), 'software', 'Figma'),
            ('Uber to Client', Decimal('350'), 'travel', 'Uber'),
            ('Lunch with client', Decimal('1200'), 'food', 'Swiggy'),
            ('Keyboard', Decimal('4500'), 'equipment', 'Logitech'),
            ('Internet Bill', Decimal('999'), 'utilities', 'Airtel'),
            ('Google Ads', Decimal('5000'), 'marketing', 'Google Ads'),
            ('Stationery', Decimal('500'), 'office_supplies', 'Staples'),
        ]
        for title, amount, cat, vendor in expense_samples:
            Expense.objects.get_or_create(
                user=user, title=title,
                defaults={
                    'amount': amount,
                    'category': cat,
                    'expense_date': today - timedelta(days=random.randint(1, 60)),
                    'vendor': vendor,
                }
            )

        self.stdout.write(self.style.SUCCESS('Demo data seeded successfully!'))
