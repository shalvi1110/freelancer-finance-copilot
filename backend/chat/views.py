"""
chat/views.py – Natural-language query endpoint.

Flow:
  1. Rate-limit check (free: 20/month, pro: unlimited)
  2. Send question + schema to Gemini / OpenAI → get JSON filter
  3. Validate JSON against strict whitelist
  4. Run ORM query scoped to request.user
  5. Return templated answer + log audit row
"""
import json
import logging
import os
import re
from datetime import date, timedelta

from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status

from .models import ChatQueryLog, UsageCounter

logger = logging.getLogger(__name__)

# ─── Whitelist ───────────────────────────────────────────────────────────────

ALLOWED_ENTITIES = {'expenses', 'invoices', 'payments'}
ALLOWED_METRICS = {'sum', 'count', 'avg', 'list'}
ALLOWED_EXPENSE_FILTERS = {'category', 'date_from', 'date_to', 'vendor', 'min_amount', 'max_amount'}
ALLOWED_INVOICE_FILTERS = {'status', 'date_from', 'date_to', 'client_id', 'risk_label'}
ALLOWED_PAYMENT_FILTERS = {'date_from', 'date_to', 'payment_method', 'invoice_id'}

ALLOWED_FILTERS_BY_ENTITY = {
    'expenses': ALLOWED_EXPENSE_FILTERS,
    'invoices': ALLOWED_INVOICE_FILTERS,
    'payments': ALLOWED_PAYMENT_FILTERS,
}

FREE_MONTHLY_LIMIT = 20

# ─── LLM call ────────────────────────────────────────────────────────────────

SYSTEM_PROMPT = """
You are a JSON filter generator for a freelance finance app.
Given a user question, return ONLY a JSON object with these fields:
  entity   – one of: expenses, invoices, payments
  metric   – one of: sum, count, avg, list
  filters  – object with ONLY these allowed keys per entity:
    expenses:  category, date_from, date_to, vendor, min_amount, max_amount
    invoices:  status, date_from, date_to, client_id, risk_label
    payments:  date_from, date_to, payment_method, invoice_id
  Dates must be "YYYY-MM-DD". Do NOT include any other text, explanation, or code.
Example:
{"entity":"expenses","metric":"sum","filters":{"category":"software","date_from":"2026-07-01","date_to":"2026-09-30"}}
"""


def _call_llm(question: str) -> dict | None:
    """
    Call LLM API and return parsed JSON dict, or None on failure.
    Supports Google Gemini (via google-generativeai) or OpenAI.
    """
    # Try Gemini first
    try:
        import google.generativeai as genai
        api_key = os.environ.get('GEMINI_API_KEY')
        if api_key:
            genai.configure(api_key=api_key)
            model = genai.GenerativeModel('gemini-1.5-flash')
            resp = model.generate_content(
                f"{SYSTEM_PROMPT}\n\nQuestion: {question}"
            )
            raw = resp.text.strip()
            # Strip markdown code fences if present
            if raw.startswith('```'):
                raw = raw.split('```')[1]
                if raw.startswith('json'):
                    raw = raw[4:]
            return json.loads(raw)
    except Exception as e:
        logger.warning(f"Gemini call failed: {e}")

    # Fallback: OpenAI
    try:
        import openai
        api_key = os.environ.get('OPENAI_API_KEY')
        if api_key:
            client = openai.OpenAI(api_key=api_key)
            resp = client.chat.completions.create(
                model='gpt-4o-mini',
                messages=[
                    {'role': 'system', 'content': SYSTEM_PROMPT},
                    {'role': 'user', 'content': question},
                ],
                temperature=0,
            )
            return json.loads(resp.choices[0].message.content.strip())
    except Exception as e:
        logger.warning(f"OpenAI call failed: {e}")

    return None


def _handle_conversational_or_profile(user, question: str) -> str | None:
    """
    Handle greetings, help, account/profile questions, and summary questions
    so the bot never blindly runs an unrelated expense query.
    """
    q = question.lower().strip()
    q_clean = re.sub(r'[^\w\s]', '', q).strip()

    # Greetings
    if q_clean in ('hi', 'hello', 'hey', 'hii', 'yo', 'hola', 'namaste', 'good morning', 'good afternoon', 'good evening'):
        name = user.first_name or user.business_name or user.username or 'there'
        return (
            f"Hi {name}! 👋 Ask me about your finances — for example:\n"
            "• \"How much did I spend on software this year?\"\n"
            "• \"How many overdue invoices do I have?\"\n"
            "• \"What is my total invoiced amount?\"\n"
            "• \"List my paid invoices\""
        )

    # Help / capabilities
    if any(p in q for p in ('what can you do', 'how do you work', 'help me')) or q_clean == 'help':
        return (
            "I can answer questions about your **expenses**, **invoices**, **payments**, **clients**, and **account** using whitelist-validated, user-scoped queries.\n"
            "Try asking about totals, averages, counts, or lists — e.g. \"List my travel expenses\", \"How many overdue invoices do I have?\", or \"How much have I collected this month?\"."
        )

    # Profile / user info
    if any(p in q for p in ('my name', 'who am i', 'my username')):
        full_name = f"{user.first_name} {user.last_name}".strip()
        display = full_name or user.username or user.email
        biz = f" (Business: {user.business_name})" if getattr(user, 'business_name', '') else ''
        return f"You're signed in as **{display}** ({user.email}){biz}."

    if 'my email' in q:
        return f"Your account email is {user.email}."

    if 'my plan' in q:
        return f"You're currently on the **{getattr(user, 'plan', 'free').title()}** plan."

    if 'opening balance' in q:
        return f"Your opening balance is ₹{getattr(user, 'opening_balance', 0):,.2f}."

    # Clients count / list
    if 'client' in q or 'clients' in q:
        from clients.models import Client
        clients = list(Client.objects.filter(user=user).order_by('name'))
        if any(w in q for w in ('how many', 'count', 'number of')):
            return f"You have {len(clients)} client{'s' if len(clients) != 1 else ''}."
        if not clients:
            return "You don't have any clients yet."
        lines = [f"• {c.name}" + (f" ({c.email})" if c.email else "") for c in clients[:20]]
        return f"Here are your {len(lines)} client{'s' if len(lines) != 1 else ''}:\n" + "\n".join(lines)

    return None


def _parse_question_fallback(question: str) -> dict | None:
    """
    Deterministic rule-based NLP fallback when no LLM API key is configured.
    Produces the same whitelist-validated JSON filter structure as the LLM,
    or returns None if the question does not match any finance intent.
    """
    q = question.lower().strip()
    today = date.today()
    filters = {}

    expense_keywords = (
        'expense', 'expenses', 'spend', 'spent', 'spending', 'cost', 'receipt',
        'software', 'equipment', 'travel', 'food', 'utilities', 'utility',
        'marketing', 'office',
    )
    invoice_keywords = ('invoice', 'invoices', 'billed', 'billing', 'overdue', 'draft', 'risk', 'unpaid')
    payment_keywords = ('payment', 'payments', 'collected', 'received', 'upi', 'bank transfer')

    # 1. Determine entity (require explicit finance intent)
    if any(w in q for w in invoice_keywords):
        entity = 'invoices'
    elif any(w in q for w in payment_keywords):
        entity = 'payments'
    elif any(w in q for w in expense_keywords):
        entity = 'expenses'
    else:
        return None

    # 2. Determine metric
    if any(w in q for w in ('how many', 'count', 'number of')):
        metric = 'count'
    elif any(w in q for w in ('average', 'avg', 'mean')):
        metric = 'avg'
    elif any(w in q for w in ('list', 'show', 'which', 'what are', 'display', 'all my', 'recent')):
        metric = 'list'
    else:
        metric = 'sum'

    # 3. Date range filters
    if 'today' in q:
        filters['date_from'] = today.isoformat()
        filters['date_to'] = today.isoformat()
    elif 'yesterday' in q:
        y = today - timedelta(days=1)
        filters['date_from'] = y.isoformat()
        filters['date_to'] = y.isoformat()
    elif 'last 7 days' in q or 'past 7 days' in q or 'this week' in q:
        filters['date_from'] = (today - timedelta(days=7)).isoformat()
        filters['date_to'] = today.isoformat()
    elif 'last 30 days' in q or 'past 30 days' in q:
        filters['date_from'] = (today - timedelta(days=30)).isoformat()
        filters['date_to'] = today.isoformat()
    elif 'this month' in q:
        filters['date_from'] = today.replace(day=1).isoformat()
        filters['date_to'] = today.isoformat()
    elif 'last month' in q:
        first_this = today.replace(day=1)
        last_prev = first_this - timedelta(days=1)
        filters['date_from'] = last_prev.replace(day=1).isoformat()
        filters['date_to'] = last_prev.isoformat()
    elif 'this quarter' in q:
        q_start_month = ((today.month - 1) // 3) * 3 + 1
        filters['date_from'] = date(today.year, q_start_month, 1).isoformat()
        filters['date_to'] = today.isoformat()
    elif 'last quarter' in q:
        q_start_month = ((today.month - 1) // 3) * 3 + 1
        first_this_q = date(today.year, q_start_month, 1)
        last_prev_q = first_this_q - timedelta(days=1)
        prev_q_start_month = ((last_prev_q.month - 1) // 3) * 3 + 1
        filters['date_from'] = date(last_prev_q.year, prev_q_start_month, 1).isoformat()
        filters['date_to'] = last_prev_q.isoformat()
    elif 'this year' in q:
        filters['date_from'] = date(today.year, 1, 1).isoformat()
        filters['date_to'] = today.isoformat()
    elif 'last year' in q:
        filters['date_from'] = date(today.year - 1, 1, 1).isoformat()
        filters['date_to'] = date(today.year - 1, 12, 31).isoformat()

    # 4. Entity-specific filters
    if entity == 'expenses':
        category_map = {
            'software': 'software',
            'equipment': 'equipment',
            'travel': 'travel',
            'food': 'food',
            'utilities': 'utilities',
            'utility': 'utilities',
            'marketing': 'marketing',
            'office supplies': 'office_supplies',
            'office_supplies': 'office_supplies',
            'office': 'office_supplies',
            'other': 'other',
        }
        for kw, cat in category_map.items():
            if kw in q:
                filters['category'] = cat
                break

        m_min = re.search(r'(?:over|above|more than|greater than|>=?)\s*₹?\s*(\d+(?:\.\d+)?)', q)
        if m_min:
            filters['min_amount'] = m_min.group(1)
        m_max = re.search(r'(?:under|below|less than|<=?)\s*₹?\s*(\d+(?:\.\d+)?)', q)
        if m_max:
            filters['max_amount'] = m_max.group(1)

    elif entity == 'invoices':
        for st in ('overdue', 'paid', 'sent', 'draft'):
            if re.search(rf'\b{st}\b', q):
                filters['status'] = st
                break
        if 'risk' in q:
            for rl in ('high', 'medium', 'low'):
                if re.search(rf'\b{rl}\b', q):
                    filters['risk_label'] = rl
                    break

    elif entity == 'payments':
        method_map = {
            'bank transfer': 'bank_transfer',
            'bank_transfer': 'bank_transfer',
            'upi': 'upi',
            'cash': 'cash',
            'card': 'card',
        }
        for kw, method in method_map.items():
            if kw in q:
                filters['payment_method'] = method
                break

    return {
        'entity': entity,
        'metric': metric,
        'filters': filters,
    }


# ─── Validation ──────────────────────────────────────────────────────────────

def _validate_filter(structured: dict) -> tuple[bool, str]:
    if not isinstance(structured, dict):
        return False, "Response is not a JSON object."
    entity = structured.get('entity')
    metric = structured.get('metric')
    filters = structured.get('filters', {})

    if entity not in ALLOWED_ENTITIES:
        return False, f"Invalid entity: {entity}"
    if metric not in ALLOWED_METRICS:
        return False, f"Invalid metric: {metric}"
    if not isinstance(filters, dict):
        return False, "filters must be a JSON object."

    allowed = ALLOWED_FILTERS_BY_ENTITY[entity]
    for key in filters:
        if key not in allowed:
            return False, f"Filter key '{key}' is not allowed for entity '{entity}'."

    # Date format validation
    for dk in ('date_from', 'date_to'):
        if dk in filters:
            try:
                date.fromisoformat(filters[dk])
            except ValueError:
                return False, f"'{dk}' must be YYYY-MM-DD."

    return True, ''


# ─── Query executor ──────────────────────────────────────────────────────────

def _execute_query(user, structured: dict) -> str:
    from expenses.models import Expense
    from invoices.models import Invoice
    from payments.models import Payment
    from django.db.models import Sum, Count, Avg

    entity = structured['entity']
    metric = structured['metric']
    filters = structured.get('filters', {})

    # --- Build queryset ---
    if entity == 'expenses':
        qs = Expense.objects.filter(user=user).order_by('-expense_date')
        if 'category' in filters:
            cat = str(filters['category']).strip().lower().replace(' ', '_')
            qs = qs.filter(category__iexact=cat)
        if 'vendor' in filters:
            qs = qs.filter(vendor__icontains=filters['vendor'])
        if 'date_from' in filters:
            qs = qs.filter(expense_date__gte=filters['date_from'])
        if 'date_to' in filters:
            qs = qs.filter(expense_date__lte=filters['date_to'])
        if 'min_amount' in filters:
            qs = qs.filter(amount__gte=filters['min_amount'])
        if 'max_amount' in filters:
            qs = qs.filter(amount__lte=filters['max_amount'])
        value_field = 'amount'
        label = 'expenses'

    elif entity == 'invoices':
        qs = Invoice.objects.filter(user=user).select_related('client').prefetch_related('items').order_by('-issue_date')
        if 'status' in filters:
            qs = qs.filter(status__iexact=filters['status'])
        if 'date_from' in filters:
            qs = qs.filter(issue_date__gte=filters['date_from'])
        if 'date_to' in filters:
            qs = qs.filter(issue_date__lte=filters['date_to'])
        if 'client_id' in filters:
            qs = qs.filter(client_id=filters['client_id'])
        if 'risk_label' in filters:
            qs = qs.filter(risk_label__iexact=filters['risk_label'])
        value_field = None
        label = 'invoices'

    else:  # payments
        qs = Payment.objects.filter(user=user).select_related('invoice').order_by('-payment_date')
        if 'date_from' in filters:
            qs = qs.filter(payment_date__gte=filters['date_from'])
        if 'date_to' in filters:
            qs = qs.filter(payment_date__lte=filters['date_to'])
        if 'payment_method' in filters:
            qs = qs.filter(payment_method__iexact=filters['payment_method'])
        if 'invoice_id' in filters:
            qs = qs.filter(invoice_id=filters['invoice_id'])
        value_field = 'amount'
        label = 'payments'

    # --- Aggregate ---
    if metric == 'count':
        result = qs.count()
        return f"Found {result} {label}."

    if metric == 'list':
        rows = list(qs[:20])
        if not rows:
            return f"No matching {label} found."
        if entity == 'expenses':
            lines = [
                f"• {r.title or r.vendor or 'Expense'} ({r.category}) — ₹{r.amount:,.2f} on {r.expense_date}"
                for r in rows
            ]
        elif entity == 'invoices':
            lines = [
                f"• {r.invoice_number} ({r.client.name}, {r.status}) — ₹{r.total_amount:,.2f} (due {r.due_date})"
                for r in rows
            ]
        else:
            lines = [
                f"• ₹{r.amount:,.2f} via {r.payment_method} on {r.payment_date} ({r.invoice.invoice_number})"
                for r in rows
            ]
        return f"Here are your {len(lines)} matching {label}:\n" + "\n".join(lines)

    if value_field is None:
        # For invoices, compute total/avg via Python (uses properties)
        invs = list(qs)
        if metric == 'sum':
            total = sum(inv.total_amount for inv in invs)
            return f"Total invoiced: ₹{total:,.2f} ({len(invs)} invoice{'s' if len(invs) != 1 else ''})."
        if metric == 'avg':
            avg_val = (sum(inv.total_amount for inv in invs) / len(invs)) if invs else 0
            return f"Average invoice amount: ₹{avg_val:,.2f}."
        return "Cannot compute that metric for invoices."

    if metric == 'sum':
        val = qs.aggregate(total=Sum(value_field))['total'] or 0
        return f"Total {label}: ₹{val:,.2f}"
    elif metric == 'avg':
        val = qs.aggregate(avg=Avg(value_field))['avg'] or 0
        return f"Average {label}: ₹{val:,.2f}"

    return "Could not compute the result."


# ─── Rate limiting ────────────────────────────────────────────────────────────

def _check_and_increment_usage(user) -> bool:
    """Returns True if the user is within limits."""
    if user.plan == 'pro':
        return True
    today = date.today().replace(day=1)
    counter, _ = UsageCounter.objects.get_or_create(user=user, month=today)
    if counter.chat_queries >= FREE_MONTHLY_LIMIT:
        return False
    counter.chat_queries += 1
    counter.save(update_fields=['chat_queries'])
    return True


# ─── View ─────────────────────────────────────────────────────────────────────

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def chat_query(request):
    question = (request.data.get('question') or '').strip()
    if not question:
        return Response({'error': 'question is required.'}, status=status.HTTP_400_BAD_REQUEST)

    if not _check_and_increment_usage(request.user):
        return Response(
            {'error': f'Monthly limit of {FREE_MONTHLY_LIMIT} queries reached. Upgrade to Pro.'},
            status=status.HTTP_429_TOO_MANY_REQUESTS
        )

    # Handle greetings, help, and account/client queries before LLM/filter pipeline
    direct_reply = _handle_conversational_or_profile(request.user, question)
    if direct_reply is not None:
        ChatQueryLog.objects.create(
            user=request.user,
            question=question,
            structured_filter=None,
            was_valid=True,
            answer=direct_reply,
        )
        return Response({'answer': direct_reply, 'structured_filter': None})

    structured = _call_llm(question)

    # Fallback to deterministic NLP parser when no LLM API key is configured
    if structured is None:
        structured = _parse_question_fallback(question)

    if structured is None:
        unmatched_answer = (
            "I couldn't map that to an expenses, invoices, or payments query. "
            "Try asking something like \"How much did I spend on software this year?\", "
            "\"How many overdue invoices do I have?\", or \"List my paid invoices\"."
        )
        ChatQueryLog.objects.create(
            user=request.user,
            question=question,
            structured_filter=None,
            was_valid=False,
            answer=unmatched_answer,
        )
        return Response({'answer': unmatched_answer, 'structured_filter': None})

    valid, err = _validate_filter(structured)

    answer = ''
    if valid:
        try:
            answer = _execute_query(request.user, structured)
        except Exception as e:
            logger.exception(f"Query execution error: {e}")
            answer = "An error occurred while fetching your data."
            valid = False

    ChatQueryLog.objects.create(
        user=request.user,
        question=question,
        structured_filter=structured,
        was_valid=valid,
        answer=answer,
    )

    if not valid:
        return Response({
            'answer': "Sorry, I couldn't understand that question. Please try rephrasing.",
            'error': err,
        }, status=status.HTTP_422_UNPROCESSABLE_ENTITY)

    return Response({'answer': answer, 'structured_filter': structured})
