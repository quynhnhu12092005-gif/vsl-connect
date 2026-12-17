"""Offline evaluation of pre-extracted camera sequences. Never save raw landmarks."""
from collections import Counter
import json
from math import ceil
from pathlib import Path
import sys
from time import perf_counter


def metrics(pairs):
    counts = Counter(pairs)
    total = sum(counts.values())
    if not total:
        raise ValueError('No samples')
    labels = sorted({actual for actual, _ in counts})
    matrix = {label: {pred: n for (actual, pred), n in counts.items() if actual == label}
              for label in labels}
    scores = {}
    for label in labels:
        support = sum(matrix[label].values())
        predicted = sum(row.get(label, 0) for row in matrix.values())
        tp = matrix[label].get(label, 0)
        scores[label] = dict(n=support, precision=tp / predicted if predicted else 0.0,
                             recall=tp / support, f1=2 * tp / (support + predicted))
    correct = sum(n for (a, p), n in counts.items() if a == p)
    return dict(n=total, correct=correct, accuracy=correct / total,
                rejected=sum(n for (_, p), n in counts.items() if p == '-1'),
                macro_f1=sum(s['f1'] for s in scores.values()) / len(scores),
                per_class=scores, confusion=matrix)


def evaluate(path):
    import numpy as np
    sys.path.insert(0, str(Path.cwd()))
    from app.gesture import classifier, process_camera_sequence

    shape = (classifier.seq_len, classifier.input_size)
    pairs, times = [], []
    with path.open(encoding='utf-8-sig') as source:
        for line_no, line in enumerate(source, 1):
            try:
                item = json.loads(line)
                label = str(item['expected'])
                data = np.asarray(item['sequence'], dtype=np.float32)
                if label not in classifier.labels or data.shape != shape or not np.isfinite(data).all():
                    raise ValueError()
            except (KeyError, TypeError, ValueError, OverflowError):
                raise ValueError(f'Invalid label or sequence at line {line_no}, expected {shape}') from None
            start = perf_counter()
            result = process_camera_sequence(data)[0]
            times.append(1000 * (perf_counter() - start))
            pairs.append((label, str(result['label_id'])))
    summary = metrics(pairs)
    summary['p95_ms'] = round(sorted(times)[ceil(len(times) * .95) - 1], 3)
    return summary


if __name__ == '__main__':
    result = evaluate(Path(sys.argv[1]))
    Path(sys.argv[2]).write_text(json.dumps(result), encoding='utf8')
