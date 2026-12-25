"""Compare the TF-IDF baseline with embeddings, then test on the sample challenges: python -m evals.categories"""

import json
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.pipeline import make_pipeline

from app.ai.index import embed

APP = Path(__file__).parents[1] / "app"
examples = json.loads((APP / "ai/categories.json").read_text("utf-8"))
samples = json.loads((APP / "seed.json").read_text("utf-8"))
texts = [t for group in examples.values() for t in group]
labels = np.array([c for c, group in examples.items() for _ in group])
folds = StratifiedKFold(6, shuffle=True, random_state=0)
unseen = [f"{s['title']}. {s['problem_statement']}" for s in samples]
truth = np.array([s["category"] for s in samples])

runs = {
    "TF-IDF": (make_pipeline(TfidfVectorizer(stop_words="english", sublinear_tf=True),
                             LogisticRegression(alpha=0.1, max_iter=1000)), texts, unseen),
    "Embeddings": (LogisticRegression(alpha=0.1, max_iter=1000), np.array(embed(texts)), np.array(embed(unseen))),
}
for name, (classifier, known, new) in runs.items():
    p = cross_val_predict(classifier, known, labels, cv=folds, method="predict_proba")
    right = np.unique(labels)[p.argmax(1)] == labels
    fitted = classifier.fit(known, labels)
    print(f"{name}: cross-validation {right.mean():.0%}, sample challenges {(fitted.predict(new) == truth).mean():.0%}")
    for sure in (0.25, 0.35, 0.45, 0.55):
        kept = p.max(1) >= sure
        print(f"  at {sure}: suggests for {kept.mean():.0%}, right {right[kept].mean():.0%}")
