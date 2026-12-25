"""Suggest a category for a new challenge. The examples in categories.json are invented, so treat it as a hint.

After changing the examples, run `python -m app.ai.categorize` to train again. The result is kept in
category_model.json, so the running site needs neither the training time nor the memory of scikit-learn.
"""

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np

from app.ai.index import embed

SURE = 0.35  # Set with evals/categories.py. Below this the form suggests nothing.
EXAMPLES = Path(__file__).parent / "categories.json"
TRAINED = Path(__file__).parent / "category_model.json"


def train() -> dict[str, Any]:
    from sklearn.linear_model import LogisticRegression

    examples = json.loads(EXAMPLES.read_text("utf-8"))
    rows = [(text, category) for category, texts in examples.items() for text in texts]
    fitted = LogisticRegression(alpha=0.1, max_iter=1000).fit(embed([text for text, _ in rows]), [c for _, c in rows])
    return {"categories": fitted.classes_.tolist(), "weights": fitted.coef_.round(5).tolist(),
            "offsets": fitted.intercept_.round(5).tolist()}


@lru_cache(1)
def trained() -> dict[str, Any]:
    model: dict[str, Any] = json.loads(TRAINED.read_text("utf-8"))
    return model


def suggest(text: str) -> str | None:
    model = trained()
    scores = np.array(model["weights"]) @ embed([text])[0] + model["offsets"]
    probabilities = np.exp(scores - scores.max())
    probabilities /= probabilities.sum()
    best = int(probabilities.argmax())
    return str(model["categories"][best]) if probabilities[best] >= SURE else None


if __name__ == "__main__":
    TRAINED.write_text(json.dumps(train()) + "\n", "utf-8")
    print(f"Trained on {EXAMPLES.name}.")
