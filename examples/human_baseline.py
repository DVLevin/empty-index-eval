"""Compare a recorded judge with a rule that sees only model names. See BASELINE.md."""

import argparse
import hashlib
from collections import Counter, defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

REVISION = "f7d2896d2cc5d80f8b55c2bbc722613555233c25"
BASE = f"https://huggingface.co/datasets/lmsys/mt_bench_human_judgments/resolve/{REVISION}/data/"
FILES = {
    "machine": (
        "gpt4_pair-00000-of-00001-c0b431264a82ddc0.parquet",
        649_996,
        "57068327ffb5f8fddb15fedbbfe40b26fe862da2326331e5cf64a42320a00e71",
    ),
    "human": (
        "human-00000-of-00001-25f4910818759289.parquet",
        738_612,
        "4877bc46a40929f4082c3c79593700fb897b1d6c7f4c473032694a01322f5769",
    ),
}


def rows(folder, split):
    import duckdb

    name, size, digest = FILES[split]
    with urlopen(BASE + name, timeout=60) as response:
        payload = response.read(size + 1)
    if len(payload) != size or hashlib.sha256(payload).hexdigest() != digest:
        raise ValueError(f"Unexpected {split} snapshot. See BASELINE.md.")
    path = folder / name
    path.write_bytes(payload)
    records = duckdb.read_parquet(str(path)).select(
        "question_id,turn,model_a,model_b,winner,judge,conversation_a,conversation_b"
    )
    for q, turn, a, b, vote, reviewer, left, right in records.fetchall():
        key = (q, turn, tuple(sorted((a, b))))
        labels = {"model_a": a, "model_b": b, "tie": "tie"}
        if split == "machine":
            labels["tie (inconsistent)"] = "inconsistent"
        if vote not in labels or a == b or turn not in (1, 2):
            raise ValueError("Unexpected pair or vote.")
        # Align candidates by identity even if the display order differs.
        yield key, reviewer, labels[vote], {a: left[: 2 * turn], b: right[: 2 * turn]}


def join(machine_rows, human_rows):
    machine = {}
    for key, _, winner, answers in machine_rows:
        if key in machine:
            raise ValueError("Duplicate machine judgment.")
        machine[key] = (winner, answers)
    humans = defaultdict(dict)
    counts = Counter(machine_pairs=len(machine))
    for key, reviewer, vote, answers in human_rows:
        counts["human_votes"] += 1
        if key not in machine or machine[key][1] != answers:
            raise ValueError("Human and machine conversations differ.")
        if humans[key].setdefault(reviewer, vote) != vote:
            raise ValueError("Conflicting votes by one reviewer.")
    counts["pairs"] = len(humans)
    eligible = {}
    for key, votes in humans.items():
        winner, n = Counter(votes.values()).most_common(1)[0]
        if len(votes) < 2:
            counts["single_reviewer"] += 1
        elif 2 * n <= len(votes):
            counts["no_majority"] += 1
        elif winner == "tie":
            counts["majority_tie"] += 1
        else:
            eligible[key] = (winner, machine[key][0])
    counts["eligible"] = len(eligible)
    return eligible, counts


def predict(question, pair, human_labels):
    # Hold out the entire question, including its other turn. Never use text,
    # machine verdicts or the held-out human votes to choose the winner.
    wins = Counter(
        winner
        for (q, _turn, matchup), winner in human_labels.items()
        if q != question and matchup == pair
    )
    if wins[pair[0]] == wins[pair[1]]:
        raise ValueError("No unique baseline winner for this matchup.")
    return wins.most_common(1)[0][0]


def compare(eligible):
    labels = {key: human for key, (human, _) in eligible.items()}
    counts = Counter()
    for (q, _, pair), (human, machine) in eligible.items():
        if machine in ("tie", "inconsistent"):
            counts[machine] += 1
            continue
        baseline = predict(q, pair, labels)
        counts["decided"] += 1
        counts["machine_matches"] += machine == human
        counts["baseline_matches"] += baseline == human
        counts["machine_only"] += machine == human and baseline != human
        counts["baseline_only"] += machine != human and baseline == human
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument(
        "--download",
        required=True,
        action="store_true",
        help="Fetch two pinned LMSYS files into a temporary directory.",
    )
    parser.parse_args()
    try:
        with TemporaryDirectory() as temp:
            folder = Path(temp)
            eligible, counts = join(rows(folder, "machine"), rows(folder, "human"))
        counts.update(compare(eligible))
    except ImportError:
        parser.error("This example needs DuckDB. See BASELINE.md.")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    expected = dict(
        machine_pairs=2400,
        human_votes=3355,
        pairs=1814,
        single_reviewer=854,
        no_majority=214,
        majority_tie=140,
        eligible=606,
        tie=14,
        inconsistent=63,
        decided=529,
        machine_matches=481,
        baseline_matches=461,
        machine_only=29,
        baseline_only=9,
    )
    if dict(counts) != expected:
        parser.error(f"Counts differ from BASELINE.md. Observed {dict(counts)}")
    for key in expected:
        print(f"{key:20} {counts[key]:,}")


if __name__ == "__main__":
    main()
