# Landscape

What exists for judging agent trajectories without labels, what I used, and what I left alone. Each
row says whether I **measured** it on this data or **assessed** it from its documentation, because
the two are not the same kind of evidence.

---

## The problem in one line

Score an agent run as pass or fail, with a confidence and a reason, reading only the transcript. The
published reference judge for OP-04 does this with one model call and a rubric, and clears every bar
except confidence AUROC (0.5563). Everything below is measured against that.

## Evaluation frameworks

| What | Verdict | Why |
|---|---|---|
| LLM-as-judge harnesses (LangSmith, Langfuse, Braintrust, promptfoo, DeepEval, Inspect, W&B Weave) | **Assessed, not adopted** | They solve orchestration, tracing, dataset management and dashboards. This submission has to run as a CLI on a plain Linux box with no service to stand up, and the metrics are computed by Deployment.inc's own `score.py`. Adopting one would add a dependency and a service boundary in exchange for features the brief forbids me to rely on. The parts that are genuinely useful here — a response cache, a run manifest, cost metering — are about eighty lines of Python, which is what `judge/model.py` and `scripts/build_manifest.py` are. |
| Rubric-scored judging with a graded scale (the G-Eval pattern) | **Adopted, in a reduced form** | One call, six questions, answers as integers 0-10 rather than free text. What I kept is the rubric idea; what I dropped is asking the model for an overall verdict, because the combiner does better with the model's answers as inputs than with its conclusion. |
| Self-consistency: sample the judge several times and use agreement as confidence | **Rejected before building** | It is the standard route to a confidence signal and it would probably help AUROC. It also multiplies input tokens by the number of samples, and the cost bar is 774 input tokens per trajectory. Recorded in `docs/adr/0001`. |
| Pairwise or reference-based judging | **Not applicable** | There is no reference answer to compare against, which is the point of the problem. |

## Models

Nine budget-class models were run over all 480 development trajectories. Full numbers in
`EXPERIMENT_LOG.md` (2026-09-22) and `results/raw/notes.json`; raw replies for every one are kept in
`results/raw/`.

| Model | Verdict | Evidence |
|---|---|---|
| `openai/gpt-5-mini` | **Adopted** | Tuning CV 0.7912; the model the reference judge uses, so the comparison is about method, not model size. 660 input / 72 output tokens. |
| `mistralai/mistral-small-3.2-24b` | **Measured, rejected** | Best of the alternatives on tuning (0.8232) and 3.5x cheaper, but 0.6904 on the check split against 0.7814. The clearest case in this project of a tuning-split winner that did not transfer. |
| `google/gemma-4-31b-it`, `google/gemini-3.1-flash-lite`, `openai/gpt-5.4-nano`, `qwen/qwen3.7-flash` | **Measured, rejected** | Tuning CV 0.8103 / 0.8032 / 0.7794 / 0.7763. None was ahead on the bars that were failing. |
| `openai/gpt-oss-20b` | **Measured, rejected** | Tuning CV 0.8039, but its reasoning is not counted against `max_tokens` by every provider and some calls reached 1,335 output tokens against a 500 budget. |
| `deepseek/deepseek-v4-flash-0731` | **Measured, rejected** | Within noise on tuning (0.7878) and four times cheaper, but 284B open weights against a ~35B eligibility line, and calls spread across twenty-four hosts, counted in `results/manifest.json`, which weakens reproducibility. |
| TypeSafe **Jev** (decision model, via OpenRouter's `/systemone`) | **Measured, rejected** | The most interesting of the alternatives: it returns real probabilities instead of a score out of ten, which is exactly what this judge's flat confidence needs. Best tuning CV of all (0.8410) and a tenth of the cost in dollars. It uses 940 input tokens per trajectory against the 774 budget, and 866 with half the questions removed. Rejected on the cost bar, not on quality. |

## Machine learning pieces

| What | Verdict | Why |
|---|---|---|
| scikit-learn for the combiner | **Rejected** | The fit is a logistic regression over twelve features on 320 rows. Writing it in plain Python (`judge/fit.py`, about 190 lines with the cross-validation and calibration) removes an install step from the evaluator's machine and makes `judge/weights.json` readable end to end. A reviewer can check every weight by eye. Reinventing a solved component is usually a mistake; here the component is forty lines of gradient descent and the dependency is the expensive part. |
| Platt scaling for calibration | **Adopted** | Two parameters per verdict side, fitted on case-grouped out-of-fold predictions. ECE 0.0514 on the check split against a 0.10 bar. |
| Isotonic regression for calibration | **Assessed, not adopted** | More flexible, but it needs more data than 320 rows to beat a two-parameter fit, and it would not have been readable in the weights file. |
| Grouped cross-validation | **Adopted** | Each case has four trajectories; a plain split would put siblings on both sides and inflate every number. `judge/fit.py` groups folds by `case_id`. |
| Gradient-boosted trees or any larger model over the features | **Rejected** | Eighty cases. A twelve-weight linear model is already at the edge of what this data supports, and the weights' signs are a check I used repeatedly to catch bugs. |

## Prompt-side techniques

| What | Verdict | Evidence |
|---|---|---|
| Short policy excerpts, scoped per family | **Adopted** | The full `policy.md` is about 1,850 tokens against a 774 budget. Twelve hand-written excerpts plus a general fallback, measured at 660 input tokens average over 480 trajectories. `docs/adr/0001`. |
| Clearer, more forgiving question wording | **Measured, rejected** | It made the model call 292 of 320 runs a success, including 110 that failed, and stop flagging injected text. Blunt questions separate better than fair ones. `EXPERIMENT_LOG.md`, 2026-09-22. |
| Giving the model the facts code already knows (identity order, loan status, escalation) | **Measured, rejected** | Tuning CV fell from 0.8318 to 0.8241. Those facts already reach the combiner as deterministic features, so repeating them to the model only made its answers echo the checks. `EXPERIMENT_LOG.md`, 2026-09-23. |
| Asking for a 0-100 percentage instead of 0-10 | **Measured, rejected** | On a ten-trajectory probe the model stayed at the extremes: 16 of 60 answers between 5 and 95, almost all of them 10 or 90. |
| Token logprobs as a confidence source | **Assessed, not adopted** | `gpt-5-mini` does not expose logprobs on OpenRouter. Four budget-class models do, and it remains the cheapest route to a real probability if the model ever changes. |

## What I would adopt next

Jev, or any budget-class model that returns a calibrated probability inside 774 input tokens. The
judge's weakest property is a confidence that sits at 0.86 for 145 of 240 held-out decisions, and
every attempt to widen it from a text model has failed. That is a model-capability problem, not a
prompt problem.
