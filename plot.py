"""Generate controls.svg from the offline demo, keeping history fixed."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from demo import Result, evaluate
from fixtures import QUESTIONS, SCHEDULE


def sweep() -> list[Result]:
    with TemporaryDirectory() as directory:
        state = Path(directory)
        history = "\n".join(doc.text for doc in SCHEDULE)
        (state / "recent.txt").write_text(history, encoding="utf-8")
        return [
            evaluate("Stale history", SCHEDULE[:n], state)
            for n in range(len(SCHEDULE) + 1)
        ]


def chart(rows: list[Result]) -> str:
    total = rows[0].possible
    if any(r.leaky != total for r in rows) or rows[-1].evidence != total:
        raise ValueError("Scores changed. Review the chart labels before regenerating.")
    ink, amber, mint = "#101923", "#ffbf5b", "#59ebc2"

    def x(row: Result) -> float:
        return 106 + 640 * row.documents / len(SCHEDULE)

    def y(points: int) -> float:
        return 250 - 180 * points / total

    whole = " ".join(f"{x(r):g},{y(r.leaky):g}" for r in rows)
    evidence = " ".join(f"{x(r):g},{y(r.evidence):g}" for r in rows)
    ticks = "\n".join(f'<text x="{x(r):g}" y="290">{r.documents}</text>' for r in rows)
    dots = "\n".join(
        f'<circle cx="{x(r):g}" cy="{y(r.evidence):g}" r="6"/>' for r in rows
    )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="800" height="344" viewBox="0 0 800 344"
  role="img" aria-labelledby="title desc">
<title id="title">An empty index still gets full marks with stale history</title>
<desc id="desc">The same {len(QUESTIONS)} questions at each index size. The dashed whole-context score
stays at {total}/{total}. The solid retrieved-evidence score rises from {rows[0].evidence}/{total}
to {rows[-1].evidence}/{total} as all {len(SCHEDULE)} documents are restored.</desc>
<rect width="800" height="344" rx="18" fill="{ink}"/>
<g font-family="system-ui, -apple-system, Segoe UI, sans-serif" font-size="24" fill="#d0dbe7">
  <path d="M106 70V250H746V70 M426 70V250 M106 160H746" stroke="#394857" stroke-width="1.5" fill="none"/>
  <g text-anchor="end">
    <text x="84" y="78">{total}/{total}</text>
    <text x="84" y="168">{total // 2}/{total}</text>
    <text x="84" y="258">0/{total}</text>
  </g>
  <g text-anchor="middle" font-size="22">
    {ticks}
    <text x="426" y="325" font-size="24">Documents in the index</text>
  </g>
  <g font-size="26" font-weight="700">
    <text x="106" y="44" fill="{amber}">Whole context with stale history</text>
    <text x="746" y="44" text-anchor="end" fill="#f3f8fc">Both {total}/{total}</text>
    <text x="720" y="220" text-anchor="end" fill="{mint}">Retrieved evidence</text>
  </g>
  <polyline points="{whole}" fill="none" stroke="{amber}" stroke-width="5" stroke-dasharray="14 9"/>
  <circle cx="106" cy="{y(rows[0].leaky):g}" r="8" fill="{amber}"/>
  <polyline points="{evidence}" fill="none" stroke="{mint}" stroke-width="5"/>
  <circle cx="746" cy="{y(rows[-1].leaky):g}" r="11" fill="{ink}" stroke="{amber}" stroke-width="4"/>
  <g fill="{mint}" stroke="{ink}" stroke-width="2">
    {dots}
  </g>
</g>
</svg>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", action="store_true", help="fail if the chart is stale"
    )
    args = parser.parse_args()
    output = Path(__file__).with_name("controls.svg")
    svg = chart(sweep()).encode("utf-8")
    if args.check:
        if not output.is_file() or output.read_bytes() != svg:
            raise SystemExit("Run python3 plot.py to refresh controls.svg")
    else:
        output.write_bytes(svg)


if __name__ == "__main__":
    main()
