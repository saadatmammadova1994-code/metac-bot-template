"""Synthetic topic labels. A denial is relevant even if the outcome is unlikely."""
import csv
from pathlib import Path
import unittest

from research_sources import headline_related_to_question

FIXTURES = Path(__file__).parent / "fixtures" / "relevance.csv"


def evaluate():
    counts = {}
    errors = []
    seen = set()
    with FIXTURES.open(encoding="utf-8", newline="") as source:
        rows = csv.reader(source)
        if next(rows) != ["group", "question", "relevant", "headline"]:
            raise ValueError("Unexpected relevance columns")
        for group, question, label, title in rows:
            if not question or not title or (question, title) in seen:
                raise ValueError(f"Empty or duplicated pair: {question} / {title}")
            seen.add((question, title))
            expected = {"1": True, "0": False}[label]
            actual = headline_related_to_question(question, title)
            bucket = counts.setdefault(group, dict.fromkeys(("TP", "FP", "FN", "TN"), 0))
            code = ("T" if actual == expected else "F") + ("P" if actual else "N")
            bucket[code] += 1
            if expected != actual:
                errors.append(f"{code}: {question} / {title}")
    return counts, errors


class RelevanceTests(unittest.TestCase):
    def test_labeled_pairs(self):
        counts, errors = evaluate()
        self.assertEqual(set(counts), {"eu", "generic"})
        for group, result in counts.items():
            self.assertGreater(result["TP"] + result["FN"], 0, group)
            self.assertGreater(result["TN"] + result["FP"], 0, group)
        self.assertFalse(errors, "\n" + "\n".join(errors))


if __name__ == "__main__":
    counts, errors = evaluate()
    for group, result in counts.items():
        tp, fp, fn = result["TP"], result["FP"], result["FN"]
        precision = f"{tp / (tp + fp):.3f}" if tp + fp else "undefined"
        recall = f"{tp / (tp + fn):.3f}" if tp + fn else "undefined"
        print(group, result, f"precision={precision} recall={recall}")
    for error in errors:
        print(error)
    raise SystemExit(bool(errors))
