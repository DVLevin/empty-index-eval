# Search found nothing. The test still scored 15/20.

**We would hold a rollout based on this score alone.** In two related internal evaluation scripts, 14 points out of 20 qualified for a limited launch. Both scored 15 with zero search hits. The grader was awarding points for the question itself.

This is an anonymized engineering case study. We ran real scoring code and its installed output formatters offline with controlled search responses. The [public reproduction](examples/query_echo.py) uses a fictional trail guide collection. No private queries, documents or logs are included.

## The answer was hiding in the heading

Consider a test that asks search to find the Juniper trail guide. It awards two points if the output contains “Juniper.” A failed search prints one helpful line.

```text
No results for: Find the Juniper trail guide
```

The grader sees “Juniper” and awards both points. Search returned no documents.

We found this while testing whether an existing evaluation could distinguish an empty result from a successful lookup. We had previously seen [old chat history earn points](RETRIEVAL.md). Here the search commands had no chat history. Their own display text supplied the match.

## What we measured

We kept each original question set, expected terms, formatter and scoring loop. We substituted controlled responses below the formatter. Then we changed one thing in the rendered output, removing the question text from the heading. Both scripts produced the same totals.

| Controlled search response | Original output | Question removed |
| --- | ---: | ---: |
| Zero hits | **15/20** | **0/20** |
| Five unrelated hits per query | 15/20 | 0/20 |
| One hit containing the expected term | 20/20 | 20/20 |

With empty results, each grader found seven complete matches and one partial match across ten questions. The two other questions earned zero. The positive control matters. A grader that always returned zero would have passed the empty test too.

The scripts share a design, so these are two instances of one defect. We did not rerun live search, establish that a bad release went out or determine the accuracy of any previous manual review. Subtracting 15 points from an old benchmark would be unjustified.

## A quick fix still let bad evidence through

Removing the question solved the empty test. Both scripts still gave **20/20** to a draft and to an obsolete copy containing the expected terms. We added those stricter source requirements as diagnostic tests. The old scoring rule only checked text.

A second experiment exposed another way to get points. We deliberately added an unrelated status line to the error stream while search returned nothing. One script reached **19/20**. The other stayed at 15. The extra four points came from a number matching part of a larger number and a decimal point interpreted as a wildcard. We constructed the diagnostic to test that possibility. We have no evidence it occurred during an earlier run.

We also saw the opposite problem. With the correct answer in fifth place, making the first four results longer pushed it beyond the display cutoff. Both scripts dropped from 20 to 15. The ranked results had stayed in the same order.

## Reproduce the mechanism in a minute

From a checkout with Python 3.10 or later, run the following. Both commands work offline with the standard library.

```sh
python3 -m examples.query_echo
python3 -m unittest -v test_query_echo
```

The example deliberately gives seven questions their lookup key, one a partial key and two no key. For the numeric test it uses the fictional diagnostic `Queue 8/20, payload 2500 bytes`. A regular expression for `8.20` matches `8/20`. A substring search for `250` matches `2500`.

| Public example | Grade the display | Hide the query | Grade the record |
| --- | ---: | ---: | ---: |
| Empty | 15 | 0 | **0** |
| Five unrelated hits | 15 | 0 | **0** |
| Empty with the diagnostic | 19 | 4 | **0** |
| Draft with matching text | 20 | 20 | **0** |
| Old revision with matching text | 20 | 20 | **0** |
| Approved current hit | 20 | 20 | **20** |

The last column is a reference implementation. The source ID, revision and literal term must all match **in the same returned record**. The grader never reads headings, diagnostics or line-limited previews. The [tests](test_query_echo.py) also put the correct source ID on one hit and the right answer on another. Combining the two would invent evidence.

Empty Index Eval supplies the empty, correct, decoy and outdated controls through [`audit`](RETRIEVAL.md). We report only fresh trials because these commands have no chat input. The unrelated hits, diagnostic and long previews are additional probes. The library identified an unexpected score. Masking the heading and replaying the other controls isolated its cause.

## Before trusting a search score

1. Ask the owner which returned sources count and how to identify the current revision. Freeze that reference separately from the results.
2. Keep the question intact and return zero hits. Require zero credit. A failed search request should stop the evaluation or leave evidence missing.
3. Return a valid match, then an identical copy from the wrong source. Only the valid record should earn credit.
4. Change the diagnostic output and the amount of text displayed. Neither should affect the score.

A valid source can still contain a wrong answer or be quoted out of context. Test answer quality separately. [Run the team exercise](ADOPTION.md) or [connect an existing scorer](RETRIEVAL.md).
