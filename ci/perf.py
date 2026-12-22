"""Time a fixed workload and flag results that are unusually slow (median and MAD)."""
from __future__ import annotations

import json
import random
import sys
import time
from pathlib import Path
from statistics import median

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from detector.engine import analyze  # noqa: E402

FILES, WORDS, RUNS, MIN_HISTORY, KEEP = 50, 2000, 5, 5, 30
HARD_LIMIT = 30.0  # seconds (REQ-09)


def ceiling(history: list[float]) -> float:
    """Slowest acceptable time, from earlier accepted runs."""
    if len(history) < MIN_HISTORY:
        return HARD_LIMIT
    middle = median(history)
    mad = median(abs(x - middle) for x in history)
    # 1.4826 * MAD estimates one standard deviation.
    return min(HARD_LIMIT, middle + max(0.25 * middle, 3 * 1.4826 * mad))


def measure() -> float:
    rng = random.Random(42)
    vocabulary = [f"w{i}" for i in range(3000)]
    items = [(f"{n}.txt", " ".join(rng.choices(vocabulary, k=WORDS))) for n in range(FILES)]
    times = []
    for _ in range(RUNS):
        start = time.perf_counter()
        analyze(items)
        times.append(time.perf_counter() - start)
    return median(times)


def main(path: Path) -> int:
    history = json.loads(path.read_text()) if path.exists() else []
    result, limit = measure(), ceiling(history)
    failed = result > limit
    print(f"Median of {RUNS} runs: {result:.3f} s. Limit: {limit:.3f} s. "
          f"Earlier runs: {len(history)}. {'ANOMALY' if failed else 'OK'}")
    if not failed:  # slow results must not move the baseline
        history.append(round(result, 4))
    path.write_text(json.dumps(history[-KEEP:]))
    return int(failed)


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1] if len(sys.argv) > 1 else "perf-history.json")))
