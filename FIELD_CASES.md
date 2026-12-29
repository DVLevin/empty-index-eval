# Which decision would change?

Both examples recreate failure patterns using invented museum information. All inputs, labels and code are visible in [one Python file](examples/field_cases.py). From the repository root, run `python3 -m examples.field_cases`. It reads no files and calls no services. The field observations are anonymized. The numbers below describe the reconstructed fixtures alone.

## A helpful search can still produce a poor answer

**What triggered this test.** In an offline document review, an answer missed required conditions even when the approved passage was available. A strict text comparison also penalized good paraphrases. We separated the search result from the reviewed meaning of the answer.

Imagine a visitor asks what to bring. The guide says “Bring ID and ticket.” The assistant says “Bring your ticket.” Search did its job. A customer who trusts the reply might still be denied admission.

| Check on ten requests | Count | Consequence |
| --- | ---: | --- |
| The approved passage was available | 9 | Giving credit for retrieval alone accepts three weak answers. |
| The answer copied the whole passage exactly | 2 | Requiring exact text rejects four correct paraphrases. |
| The reviewed answer was complete and supported | 6 | Two replies omitted a condition and one promised lunch without support. |

The remaining visitor received a safe “I cannot confirm this” after a search miss. Count it separately from a successful resolution. The six supported labels are a **manually specified reference** in the example. There is no automatic semantic judge in this calculation.

**Decision.** Review answers for missing requirements and invented promises before buying a new search system. Keep separate measures for evidence found, safe handling of unknowns and complete answers.

## A directory mentions the museum. Did the assistant cite the museum?

**What triggered this test.** A reporting check gave credit when the requested domain appeared inside a link to a different website. We reproduced the error with constructed links. Rechecking a saved sample found no change to the reported citation counts.

Three directory links contain `museum.example` in a path, query or lookalike hostname. A substring grader credits all three. Comparing the parsed hostname with the museum domain and its subdomains rejects the decoys while preserving the two real links.

**Decision.** Recalculate source credit before telling a publisher that its pages are being cited. Verify separately whether a cited page actually supports the statement. The example uses well-formed URLs and makes no claim about the trustworthiness of a host or the content of a page.

## Continue the investigation

- [Trace a memory from a source to the final answer](MEMORY.md) when the answer survives a swapped index.
- [Require each link of a graph explanation](GRAPH.md) when the final name is right but the path contains expired evidence.
- [Reconcile customer outcomes](OUTCOMES.md) when the assistant marks a case resolved.
- [Test your own evaluator](SUITE.md) with one real example and a plausible near miss.
