# My retrieval eval scored 20/20 with an empty index

Ten questions. Zero documents returned. Every answer marked correct.

The grader could still see recent messages from a previous run. Every answer was in those messages. **The quickest way to catch this bug was to give retrieval nothing to find.**

This is a small, synthetic reproduction of that failure. It uses a fictional planetarium schedule and runs offline on Python 3.10+ with the standard library.

## Reproduce it

```sh
git clone https://github.com/DVLevin/empty-index-eval.git
cd empty-index-eval
python3 demo.py
```

| Search index | History | Queries with a result | Whole context | Retrieved evidence |
| --- | --- | ---: | ---: | ---: |
| Empty | Stale | 0/10 | **20/20** | **0/20** |
| Empty | Fresh | 0/10 | 0/20 | 0/20 |
| 5 of 10 shows | Stale | 7/10 | 20/20 | 10/20 |
| All 10 shows | Fresh | 10/10 | 20/20 | 20/20 |

Each question asks for a room and a start time. Each correct field earns one point. Both graders see the same search result for each question.

## Follow one question

> Where and when is Amber Comet?

The demo writes the ten show listings into a temporary history file to simulate a previous ingestion. One line says `Amber Comet plays in A1 at 09:15.` The empty index returns nothing.

- The **whole-context grader** searches the combined history and retrieval result. It finds `A1` and `09:15` in history and awards **2/2**.
- The **evidence grader** accepts only the expected source returned from the current index. With no result it awards **0/2**.
- Restore the schedule and search again. The retriever returns document `s01`, which contains both facts. Now the **2/2** is earned.

With half the schedule available, seven queries return a result. Five are correct. Two find the wrong show because the titles share a word. For example, *Blue Comet* finds *Amber Comet*. Checking the source makes that distinction visible.

## Two checks I keep

1. **Start each evaluation in a fresh directory.** A previous run should never supply evidence to the next one.
2. **Leave the answers in history and remove the index.** Even if isolation breaks, the retrieval score must stay at zero. Then restore the index to catch a grader that always returns zero.

[The two scoring functions](demo.py) share the same token matcher. The difference is which text each grader accepts as evidence. [The regression tests](test_demo.py) also remove each document in turn, substitute an older version and put the correct facts in an unrelated document.

```sh
python3 -m unittest -v
python3 demo.py --json
```

## Scope

The [fixtures](fixtures.py) have one known source per question. Search picks the highest word overlap and abstains on ties. The grader checks exact tokens, so a sentence denying a fact could still contain the expected words. This experiment isolates retrieval attribution. It makes no claim about semantic correctness, embedding quality or the quality of a generated answer.
