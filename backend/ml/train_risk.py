"""
ml/train_risk.py – Generate synthetic data and train the risk model.

Run as a standalone script:
    python ml/train_risk.py

Or call train_risk_model() from a management command.
"""
import os
import sys
import random
import logging
from datetime import date, timedelta

import numpy as np

logger = logging.getLogger(__name__)

ARTIFACTS_DIR = os.path.join(os.path.dirname(__file__), 'artifacts')
MODEL_PATH = os.path.join(ARTIFACTS_DIR, 'risk_model.joblib')


def generate_synthetic_data(n_clients=200, invoices_per_client=15, seed=42):
    """
    Generate realistic synthetic invoice data for training.

    Client archetypes:
      - Reliable (60%): avg_delay~2d, late_ratio~0.05
      - Slow (25%):    avg_delay~15d, late_ratio~0.4
      - Very late (15%): avg_delay~30d, late_ratio~0.75
    """
    rng = random.Random(seed)
    np.random.seed(seed)

    rows = []

    for _ in range(n_clients):
        archetype = rng.choices(['reliable', 'slow', 'late'], weights=[60, 25, 15])[0]

        if archetype == 'reliable':
            avg_delay = rng.gauss(2, 3)
            late_ratio = rng.uniform(0.0, 0.1)
        elif archetype == 'slow':
            avg_delay = rng.gauss(15, 7)
            late_ratio = rng.uniform(0.3, 0.6)
        else:
            avg_delay = rng.gauss(35, 10)
            late_ratio = rng.uniform(0.65, 0.95)

        avg_delay = max(0, avg_delay)
        late_ratio = min(max(late_ratio, 0), 1)
        paid_count = rng.randint(3, 30)

        client_avg_amount = rng.uniform(5000, 100000)

        for _ in range(invoices_per_client):
            amount = client_avg_amount * rng.uniform(0.5, 2.0)
            terms = rng.choice([7, 14, 30, 45, 60])
            month = rng.randint(1, 12)

            # Actual delay: clients with high late_ratio tend to pay late
            actual_delay = max(0, rng.gauss(avg_delay, avg_delay * 0.5 + 1))
            paid_late = int(actual_delay > terms)

            rows.append({
                'avg_delay': avg_delay,
                'late_ratio': late_ratio,
                'paid_count': paid_count,
                'amount': amount,
                'amount_vs_avg': amount / max(client_avg_amount, 1),
                'terms': terms,
                'month': month,
                'paid_late': paid_late,
            })

    return rows


def train_risk_model():
    """Train LR + GBT, save the best model, return metrics dict."""
    import joblib
    from sklearn.linear_model import LogisticRegression
    from sklearn.ensemble import GradientBoostingClassifier
    from sklearn.model_selection import train_test_split
    from sklearn.metrics import roc_auc_score, precision_score, recall_score, f1_score
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import StandardScaler

    rows = generate_synthetic_data()
    X = np.array([[
        r['avg_delay'], r['late_ratio'], r['paid_count'],
        r['amount'], r['amount_vs_avg'], r['terms'], r['month']
    ] for r in rows])
    y = np.array([r['paid_late'] for r in rows])

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    models = {
        'LogisticRegression': Pipeline([
            ('scaler', StandardScaler()),
            ('clf', LogisticRegression(max_iter=500, C=1.0)),
        ]),
        'GradientBoosting': GradientBoostingClassifier(
            n_estimators=200, max_depth=4, learning_rate=0.05,
            random_state=42,
        ),
    }

    best_name, best_model, best_auc = None, None, -1
    metrics = {}

    for name, model in models.items():
        model.fit(X_train, y_train)
        y_prob = model.predict_proba(X_test)[:, 1]
        y_pred = model.predict(X_test)
        auc = roc_auc_score(y_test, y_prob)
        prec = precision_score(y_test, y_pred, zero_division=0)
        rec = recall_score(y_test, y_pred, zero_division=0)
        f1 = f1_score(y_test, y_pred, zero_division=0)
        metrics[name] = dict(roc_auc=round(auc, 4), precision=round(prec, 4),
                             recall=round(rec, 4), f1=round(f1, 4))
        logger.info(f"{name}: AUC={auc:.4f}, P={prec:.4f}, R={rec:.4f}, F1={f1:.4f}")
        if auc > best_auc:
            best_auc, best_model, best_name = auc, model, name

    os.makedirs(ARTIFACTS_DIR, exist_ok=True)
    joblib.dump(best_model, MODEL_PATH)
    logger.info(f"Best model: {best_name} (AUC={best_auc:.4f}) saved to {MODEL_PATH}")

    return {'best': best_name, 'metrics': metrics}


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO)
    result = train_risk_model()
    print("\n=== Risk Model Training Results ===")
    for name, m in result['metrics'].items():
        print(f"{name}: {m}")
    print(f"\nBest: {result['best']}")
