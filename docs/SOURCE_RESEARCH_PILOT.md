# Experimental headline research pilot — FutureEval (17 Nov 2026)

## Offline regression checks (15 December 2026)

Keep this PR in draft. The following commands use the Python standard library,
synthetic examples and stubbed providers. They need no secrets, model calls,
Metaculus data, or workflow dispatch.

```sh
PYTHONPATH=. python -m unittest discover -s tests -v
PYTHONPATH=. python tests/test_relevance.py
```

The CSV in `tests/fixtures/relevance.csv` contains 46 original question/title
pairs (21 relevant, 25 unrelated). A positive label means the headline is
worth reviewing for this question. A denial or rejected proposal can qualify.
These are development fixtures, including counterexamples used to adjust
the rules. They do not reconstruct the six titles from the November run.

| Version and group | True positive | False positive | False negative | True negative |
| --- | ---: | ---: | ---: | ---: |
| `bc33d6f` EU | 15 | 15 | 2 | 6 |
| Revised EU | 17 | 0 | 0 | 21 |
| Generic, both versions | 4 | 0 | 0 | 4 |

The same labels were applied to both versions. The second command lists
mismatches and computes topic precision and recall by group. These checks
cannot establish performance on unseen headlines or forecast accuracy.

For EU withdrawal questions, a single recognized country is included in the
query. Multi-country searches use event terms alone to avoid requiring every
country in one result. The GDELT query uses `european union withdrawal` and
RSS uses `leave eu`. These queries bypass the model planner. The title gate
checks named countries, exit phrases and country-specific abbreviations.
It only covers the six listed members. The nearest-country heuristic can
misread quotations or joint subjects, and paraphrases can be missed.

One GDELT request is followed by at most one RSS request if GDELT fails,
returns no usable titles or yields no topic candidates. The bot filters
the selected batch before formatting up to six titles. The printed counts
refer to this batch only. Earlier GDELT rejections are logged separately.
No match means insufficient evidence. The offline runner test checks the
test-area target and publication flags using a fake SDK.

### Remaining validation

1. Review a fresh, independently labeled sample of permitted titles. Record
   retrieval failures separately from relevance errors and verify candidate
   claims against primary sources before treating them as evidence.
2. Only with appropriate permission, compare paired baseline and research
   forecasts recorded before the same cutoff on subsequently resolved
   questions. Keep resolution dates and outcomes separate from model inputs.
   No historical API dataset or real forecast scores are included here.
3. Keep tournament schedules disabled and require a separate decision before
   merging or publishing. See the data restrictions below.

## November pilot history

- `MerryCreater-bot` posted a **single** binary test forecast on Metaculus
  test question #43327 from the repository's `main` branch.
- GitHub test run:
  https://github.com/saadatmammadova1994-code/metac-bot-template/actions/runs/44043334985
- This validates basic end-to-end connectivity, **not** predictive skill.

## Original pilot design
- `grounded_bot.py` (feature branch only) overrides `run_research`.
- The default `EXPERIMENTAL_NEWS_RESEARCH` setting is off. Only the **Test Bot**
  workflow in branch `feature/source-research-test` sets it to "1".
- In the original version, the model proposed one short query. `research_sources.py`
  queries the keyless GDELT DOC index at most once; if unavailable or empty,
  it tries Google News RSS at most once. It returns up to six recent, timestamped
  article headlines and URLs. Full article content is **not**
  retrieved or verified. On GDELT HTTP 429, timeout, malformed reply or zero matches,
  it tries the RSS fallback. If both fail or return no matches, it returns an
  explicit **no-evidence** message.
- The forecasting and parsing model remains Gemini 3.1 Flash-Lite. This
  experimental version consumes at least one additional model request.
- Headlines are untrusted leads, NOT confirmed evidence. Independent checks
  against original sources are still needed to establish factual accuracy.
- A source count alone is NOT proof of forecasting improvement.

## Safety and limits
- Keep the Google AI Studio project on **Free Tier**, with billing unlinked.
  Google Search grounding for Gemini 3.x is NOT supported in the free API tier.
- No API keys or user data are committed to GitHub; the existing
  `GEMINI_API_KEY` and `METACULUS_TOKEN` stay encrypted in Secrets.
- All production/tournament workflow schedules remain disabled on `main`.
- CI only runs offline tests and syntax checks. The November manual runs
  are recorded below.
- Do not merge, enable experimental research for live tournament questions,
  or claim a positive skill lift without real tests and source QA.
- GDELT and Google News RSS may impose rate limits; the integration makes
  at most one request per provider (two total), with no automatic retries.

## Real-data evaluation restrictions
Metaculus API documentation says data retrieved via the API must not be used
to train, evaluate or otherwise develop AI/ML models without prior written
permission. Do **not** download or backtest historical Metaculus data using
this repo until the appropriate permission/access is granted:
https://www.metaculus.com/api/

The official competition ranks weighted **Peer Scores**, not simply Brier or
log loss. That requires scored, compliant prospective results before any
claims about rank or prizes.

## Screenshot-based failure review (17 Nov 2026)

The first live source-aware test on #43327 succeeded at posting a forecast, but
the six retrieved headlines concerned unrelated topics (including geopolitics,
aviation, domestic politics, and transport). The private Research Summary itself
acknowledged that these were insufficient to address the EU-exit question.

**Mitigation added AFTER that test**:
- `filter_relevant_headlines` rejects titles lacking question-specific
  evidence terms before they reach the forecasting prompt.
- For the EU withdrawal question, a title must mention (a) one of the member
  countries named in the question, (b) an exit/withdrawal event term and
  (c) the EU/European Union or a specific exit term (e.g., Frexit).
- For other questions, a deliberately conservative lexical overlap heuristic
  screens titles. It is NOT a verified semantic relevance model.
- When no title survives, the bot explicitly reports no relevant headlines.
  Absence of matching headlines DOES NOT prove the event cannot occur.
- Test log now prints the indexed, accepted and rejected title counts;
  no article content is fetched or independently fact-checked.
- All **29 offline unit tests** passed on GitHub CI run:
  https://github.com/saadatmammadova1994-code/metac-bot-template/actions/runs/44047409082

## Safety change: future research checks are dry runs

After reviewing the private comment, repeated posts to test question #43327
were judged unhelpful. The feature-branch `Test Bot` now sets
`publish_reports_to_metaculus=False` whenever
`EXPERIMENTAL_NEWS_RESEARCH=1`. The source count and generated report can
still be inspected in GitHub job logs, but **no additional forecast is
submitted to Metaculus** from this research branch. The `main` baseline
remains unchanged.

## Actual relevance-filter smoke test — 17 November 2026

GitHub manual run: https://github.com/saadatmammadova1994-code/metac-bot-template/actions/runs/44047886422

- Workflow completed **successfully** on `feature/source-research-test`.
- Logs: `indexed=6, topic_candidates=0, off_topic_rejected=6`.
- Research code produced one forecast in **dry-run mode**.
- Log confirmed: `Research dry run complete; NO forecast was submitted.`
- This validates that the relevance gate rejects all six retrieved headlines
  for test question #43327 and the dry-run execution avoids posting.
- Important limitation: no manual ground-truth labeling of these six titles,
  no independent verification of retrieved articles, and no evidence of
  predictive performance improvement. A zero-candidate result can also be
  caused by an overly strict filter or poor keyword retrieval.
