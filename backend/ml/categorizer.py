"""
ml/categorizer.py – Expense categorizer.

Stage 1: Keyword rules (always available, no training needed).
Stage 2: TF-IDF + Logistic Regression trained on user-corrected rows.
         Falls back to keyword rules when the model artifact does not exist.
"""
import os
import re
import logging

logger = logging.getLogger(__name__)

ARTIFACTS_DIR = os.path.join(os.path.dirname(__file__), 'artifacts')
MODEL_PATH = os.path.join(ARTIFACTS_DIR, 'categorizer.joblib')

# ---------------------------------------------------------------------------
# Keyword rules  (vendor / description → category slug)
# ---------------------------------------------------------------------------

KEYWORD_RULES = [
    # Software & SaaS
    (['aws', 'amazon web', 'gcp', 'google cloud', 'azure', 'digitalocean',
      'heroku', 'vercel', 'netlify', 'github', 'gitlab', 'jira', 'notion',
      'slack', 'zoom', 'adobe', 'figma', 'canva', 'gsuite', 'microsoft 365',
      'dropbox', 'sketch', 'linear', 'postman', 'sentry', 'datadog'],
     'software'),

    # Equipment & Hardware
    (['apple', 'dell', 'hp', 'lenovo', 'samsung', 'logitech', 'boat',
      'monitor', 'keyboard', 'mouse', 'hard disk', 'ssd', 'webcam',
      'printer', 'scanner', 'router', 'croma', 'vijay sales', 'reliance digital'],
     'equipment'),

    # Travel
    (['uber', 'ola', 'rapido', 'swiggy genie', 'irctc', 'indian railways',
      'indigo', 'spicejet', 'airindia', 'makemytrip', 'yatra',
      'goibibo', 'redbus', 'petrol', 'diesel', 'fuel', 'toll',
      'airport', 'taxi', 'auto', 'metro'],
     'travel'),

    # Food & Dining
    (['swiggy', 'zomato', 'dunzo', 'blinkit', 'zepto', 'starbucks',
      'cafe coffee day', 'mcdonald', 'kfc', 'domino', 'pizza hut',
      'restaurant', 'hotel food', 'canteen', 'mess', 'lunch', 'dinner'],
     'food'),

    # Utilities
    ['electricity', 'bescom', 'mseb', 'tata power', 'adani electricity',
     'broadband', 'airtel', 'jio', 'bsnl', 'vodafone', 'vi',
     'water bill', 'gas bill', 'lpg', 'internet'],

    # Marketing
    (['facebook ads', 'google ads', 'instagram ads', 'twitter ads',
      'linkedin ads', 'mailchimp', 'hubspot', 'semrush', 'ahrefs',
      'advertising', 'promotion', 'flyer', 'banner'],
     'marketing'),

    # Office Supplies
    (['staples', 'paper', 'pen', 'notebook', 'stationery', 'cartridge',
      'toner', 'envelope', 'binder', 'whiteboard'],
     'office_supplies'),
]

# Flatten to list of (pattern, category) for easy matching
_RULES: list[tuple[re.Pattern, str]] = []
for entry in KEYWORD_RULES:
    if isinstance(entry, list):
        keywords, category = entry, 'utilities'
    else:
        keywords, category = entry
    pattern = re.compile(
        r'\b(' + '|'.join(re.escape(k) for k in keywords) + r')\b',
        re.IGNORECASE,
    )
    _RULES.append((pattern, category))


def suggest_category(vendor: str, description: str = '') -> str:
    """
    Return a category slug for a given vendor / description.
    Uses keyword rules first, falls back to ML model if available.
    """
    text = f"{vendor} {description}".lower()

    # 1. Keyword rules
    for pattern, category in _RULES:
        if pattern.search(text):
            return category

    # 2. ML model fallback
    try:
        model = _load_model()
        if model is not None:
            return model.predict([text])[0]
    except Exception as e:
        logger.warning(f"Categorizer ML model failed: {e}")

    return 'other'


# ---------------------------------------------------------------------------
# ML model  (TF-IDF + Logistic Regression)
# ---------------------------------------------------------------------------

_cached_model = None


def _load_model():
    """Load and cache the trained model from disk."""
    global _cached_model
    if _cached_model is not None:
        return _cached_model
    if not os.path.exists(MODEL_PATH):
        return None
    try:
        import joblib
        _cached_model = joblib.load(MODEL_PATH)
        logger.info("Categorizer model loaded from disk.")
        return _cached_model
    except Exception as e:
        logger.error(f"Could not load categorizer model: {e}")
        return None


def train_categorizer():
    """
    Train (or retrain) TF-IDF + LR on user-corrected expense rows.
    Call this from a management command or Celery task.
    """
    import joblib
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import Pipeline
    from sklearn.model_selection import train_test_split
    from sklearn.metrics import accuracy_score, f1_score

    # Import here to avoid circular imports at module load time
    import django
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
    django.setup()

    from expenses.models import Expense

    rows = Expense.objects.filter(user_corrected=True).values_list(
        'vendor', 'description', 'category'
    )
    if not rows:
        logger.warning("No corrected rows available for training categorizer.")
        return None

    texts = [f"{v} {d}" for v, d, _ in rows]
    labels = [c for _, _, c in rows]

    if len(set(labels)) < 2:
        logger.warning("Need at least 2 categories to train.")
        return None

    X_train, X_test, y_train, y_test = train_test_split(
        texts, labels, test_size=0.2, random_state=42
    )

    pipeline = Pipeline([
        ('tfidf', TfidfVectorizer(ngram_range=(1, 2), min_df=1)),
        ('clf', LogisticRegression(max_iter=1000, C=1.0)),
    ])
    pipeline.fit(X_train, y_train)

    y_pred = pipeline.predict(X_test)
    acc = accuracy_score(y_test, y_pred)
    f1 = f1_score(y_test, y_pred, average='macro', zero_division=0)
    logger.info(f"Categorizer trained — accuracy={acc:.3f}, macro-F1={f1:.3f}")

    os.makedirs(ARTIFACTS_DIR, exist_ok=True)
    joblib.dump(pipeline, MODEL_PATH)

    global _cached_model
    _cached_model = pipeline
    return {'accuracy': acc, 'f1_macro': f1}
