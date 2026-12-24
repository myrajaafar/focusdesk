"""Random Forest component for FocusDesk.

The model predicts the recommended focus state (Focus / Break / Idle)
from four context features. Labels are produced by a rule-derived
labeling function, so the model learns to reproduce that logic; the
evaluation therefore measures *concordance* with the rules, not accuracy
on real user data (stated honestly in the report's limitations).

    python train_model.py        # trains and saves models/focusdesk_rf.joblib
"""

import os
import time

import joblib
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
from sklearn.model_selection import train_test_split

FEATURES = ["session_min", "noise", "presence", "next_block_min"]
CLASSES = ["Focus", "Break", "Idle"]
MODEL_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)),
                          "models", "focusdesk_rf.joblib")


def label(session_min, noise, presence, next_block_min):
    """Rule-derived labeling function -> one of CLASSES."""
    if presence is None or presence <= 0:
        return "Idle"
    if session_min > 45 or noise > 70 or next_block_min < 10:
        return "Break"
    return "Focus"


def generate_dataset(n=1000, seed=42):
    """Synthetic context samples with rule-derived labels."""
    rng = np.random.default_rng(seed)
    rows, y = [], []
    for _ in range(n):
        session = round(rng.uniform(0, 180), 1)
        noise = round(rng.uniform(30, 100), 1)
        presence = 0 if rng.random() < 0.2 else int(rng.integers(1, 9))
        next_block = round(rng.uniform(0, 240), 1)
        rows.append([session, noise, presence, next_block])
        y.append(label(session, noise, presence, next_block))
    return np.array(rows, dtype=float), np.array(y)


def train_and_save(path=MODEL_PATH, n=1000, seed=42):
    X, y = generate_dataset(n, seed)
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.3, random_state=seed, stratify=y)

    clf = RandomForestClassifier(n_estimators=100, random_state=seed)
    t0 = time.perf_counter()
    clf.fit(X_train, y_train)
    train_s = time.perf_counter() - t0

    y_pred = clf.predict(X_test)
    cm = confusion_matrix(y_test, y_pred, labels=CLASSES)

    # Concordance on fresh scenarios never seen during training.
    X_fresh, y_fresh = generate_dataset(400, seed=seed + 1)
    agree = float(np.mean(clf.predict(X_fresh) == y_fresh))

    bundle = {
        "model": clf,
        "features": FEATURES,
        "classes": CLASSES,
        "metrics": {
            "n_samples": int(n),
            "n_train": int(len(y_train)),
            "n_test": int(len(y_test)),
            "accuracy": round(float(accuracy_score(y_test, y_pred)), 4),
            "macro_f1": round(float(f1_score(y_test, y_pred, average="macro")), 4),
            "confusion_matrix": cm.tolist(),
            "agreement_fresh": round(agree, 4),
            "n_fresh": int(len(y_fresh)),
            "train_seconds": round(train_s, 4),
            "seed": seed,
        },
        "importances": dict(zip(FEATURES,
                                [round(float(v), 4) for v in clf.feature_importances_])),
    }
    os.makedirs(os.path.dirname(path), exist_ok=True)
    joblib.dump(bundle, path)
    return bundle


def load(path=MODEL_PATH):
    if not os.path.exists(path):
        return None
    return joblib.load(path)
