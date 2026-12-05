"""Check the two required C5 latency samples without rounding their timings."""

from collections import Counter
import math


def latency_evidence(matrix, follow_up):
    """Summarize the original matrix and the size-aware second presses."""
    phases = Counter(row["phase"] for row in matrix)
    complete_matrix = phases == {
        "first-after-start": 3,
        "after-hide": 21,
        "before-mid-morph": 3,
        "mid-morph": 3,
    }
    primary_ms = [row.get("popup_ms") for row in matrix]
    second_ms = [row.get("moving_bar_ms") for row in follow_up if row["phase"] == "mid-morph"]

    def within_bound(milliseconds):
        return milliseconds is not None and math.isfinite(milliseconds) and 0 <= milliseconds <= 150

    return {
        "matrix_samples_ms": primary_ms,
        "matrix_pass": complete_matrix and all(map(within_bound, primary_ms)),
        "follow_up_samples_ms": second_ms,
        "follow_up_pass": len(second_ms) == 3 and all(map(within_bound, second_ms)),
    }
