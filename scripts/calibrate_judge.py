import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LABELS_PATH = ROOT / "datasets" / "human_labels.json"


def safe_divide(numerator: float, denominator: float) -> float:
    return numerator / denominator if denominator else 0.0


def cohens_kappa(rater_a: list[int], rater_b: list[int]) -> float:
    n = len(rater_a)
    if n == 0:
        return 0.0
    po = sum(1 for a, b in zip(rater_a, rater_b) if a == b) / n
    p_a1 = sum(rater_a) / n
    p_b1 = sum(rater_b) / n
    pe = (p_a1 * p_b1) + ((1 - p_a1) * (1 - p_b1))
    return safe_divide(po - pe, 1.0 - pe)


def main():
    labels = json.loads(LABELS_PATH.read_text(encoding="utf-8"))
    tp = fp = tn = fn = 0
    humans, judges = [], []

    for row in labels:
        human = int(row["human_pass"])
        judge = int(row["judge_pass"])
        if human not in (0, 1) or judge not in (0, 1):
            raise ValueError(f"Labels must be binary: {row['id']}")
        humans.append(human)
        judges.append(judge)
        if human == 1 and judge == 1:
            tp += 1
        elif human == 0 and judge == 1:
            fp += 1
        elif human == 0 and judge == 0:
            tn += 1
        else:
            fn += 1

    total = len(labels)
    agreement = safe_divide(tp + tn, total)
    precision = safe_divide(tp, tp + fp)
    recall = safe_divide(tp, tp + fn)
    specificity = safe_divide(tn, tn + fp)
    fpr = safe_divide(fp, fp + tn)
    fnr = safe_divide(fn, fn + tp)
    kappa = cohens_kappa(humans, judges)

    print(f"Examples:        {total}")
    print(f"Agreement:       {agreement:.1%}")
    print(f"Precision:       {precision:.1%}")
    print(f"Recall (TPR):    {recall:.1%}")
    print(f"Specificity:     {specificity:.1%}")
    print(f"False Pos Rate:  {fpr:.1%}")
    print(f"False Neg Rate:  {fnr:.1%}")
    print(f"Cohen's kappa:   {kappa:.3f}")
    print(f"Confusion:       TP={tp} FP={fp} FN={fn} TN={tn}")


if __name__ == "__main__":
    main()
