"""Replay published MT-Bench pair judgments locally. See REPLAY.md."""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

from empty_index_eval.judges import compare_orders

SIZE = 48_043_462
SHA256 = "d662c0b7d1d297f0494fcb4cc09fe8f054fa22d75deb4754a483a921984bc585"

# LMSYS recorded model identities. Restore each presentation's local positions.
FIRST = {"model_1": "A", "model_2": "B", "tie": "tie"}
SWAPPED = {"model_1": "B", "model_2": "A", "tie": "tie"}


def classify(first: str, swapped: str) -> str:
    return compare_orders(FIRST.get(first), SWAPPED.get(swapped))


def replay(path: Path) -> Counter[str]:
    with path.open("rb") as source:
        payload = source.read(SIZE + 1)
    if len(payload) != SIZE or hashlib.sha256(payload).hexdigest() != SHA256:
        raise ValueError("Expected the pinned MT-Bench snapshot. See REPLAY.md.")
    counts: Counter[str] = Counter()
    for line in payload.splitlines():
        row = json.loads(line)
        counts[classify(row["g1_winner"], row["g2_winner"])] += 1
    return counts


def report(counts: Counter[str]) -> str:
    total = sum(counts.values())
    valid = total - counts["inconclusive"]
    changed = counts["reversal"] + counts["tie_change"]
    decisive = counts["stable"] + counts["reversal"]
    lines = [f"Published pairs    {total:,}"]
    for key in ("stable", "both_tie", "reversal", "tie_change", "inconclusive"):
        lines.append(f"{key:18}{counts[key]:,}")
    for label, top, bottom in (
        ("Changed among valid pairs", changed, valid),
        ("Reversed among decisive pairs", counts["reversal"], decisive),
    ):
        rate = f"{top:,}/{bottom:,} ({top / bottom:.1%})" if bottom else "undefined"
        lines.append(f"{label}    {rate}")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    try:
        counts = replay(parser.parse_args().snapshot)
    except OSError:
        parser.error("Cannot read the snapshot. See REPLAY.md.")
    except ValueError as exc:
        parser.error(str(exc))
    print(report(counts))


if __name__ == "__main__":
    main()
