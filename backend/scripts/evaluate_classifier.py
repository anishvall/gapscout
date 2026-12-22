#!/usr/bin/env python3
"""Measure deterministic classifier metrics on the labeled holdout set.

Prints exact counts. Does not invent metrics.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.intelligence.provider import DeterministicNLPProvider  # noqa: E402

HOLDOUT = ROOT / "data" / "holdout_labeled.json"
OUT = ROOT / "data" / "evaluation_results.json"


def binary_metrics(y_true: list[bool], y_pred: list[bool]) -> dict:
    tp = sum(1 for t, p in zip(y_true, y_pred) if t and p)
    fp = sum(1 for t, p in zip(y_true, y_pred) if (not t) and p)
    fn = sum(1 for t, p in zip(y_true, y_pred) if t and (not p))
    tn = sum(1 for t, p in zip(y_true, y_pred) if (not t) and (not p))
    precision = tp / (tp + fp) if (tp + fp) else None
    recall = tp / (tp + fn) if (tp + fn) else None
    fpr = fp / (fp + tn) if (fp + tn) else None
    accuracy = (tp + tn) / max(len(y_true), 1)
    f1 = (
        2 * precision * recall / (precision + recall)
        if precision is not None and recall is not None and (precision + recall)
        else None
    )
    return {
        "n": len(y_true),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "precision": None if precision is None else round(precision, 4),
        "recall": None if recall is None else round(recall, 4),
        "false_positive_rate": None if fpr is None else round(fpr, 4),
        "accuracy": round(accuracy, 4),
        "f1": None if f1 is None else round(f1, 4),
    }


def main() -> None:
    payload = json.loads(HOLDOUT.read_text(encoding="utf-8"))
    provider = DeterministicNLPProvider()
    rows = []
    labels = ["complaint", "request", "wtp", "travel_gap", "negative"]
    y_true = {k: [] for k in labels}
    y_pred = {k: [] for k in labels}

    for ex in payload["examples"]:
        pred = provider.classify(ex["text"], rating=ex.get("rating"))
        predicted = {
            "complaint": bool(pred.get("complaints")),
            "request": bool(pred.get("requests")),
            "wtp": bool(pred.get("willingness_to_pay")),
            "travel_gap": bool((pred.get("travel_minutes") or 0) >= 20),
            "negative": pred.get("sentiment") == "negative",
        }
        rows.append({"id": ex["id"], "gold": ex["labels"], "pred": predicted, "raw": pred})
        for k in labels:
            y_true[k].append(bool(ex["labels"][k]))
            y_pred[k].append(predicted[k])

    metrics = {k: binary_metrics(y_true[k], y_pred[k]) for k in labels}
    result = {
        "holdout": payload["name"],
        "n_examples": len(payload["examples"]),
        "provider": provider.name,
        "is_synthetic_benchmark": True,
        "metrics": metrics,
        "examples": rows,
        "disclaimer": (
            "Measured on a small synthetic holdout. These numbers are not real-world accuracy."
        ),
    }
    OUT.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("holdout", "n_examples", "provider", "metrics", "disclaimer")}, indent=2))


if __name__ == "__main__":
    main()
