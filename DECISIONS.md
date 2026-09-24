# Decisions

Three decisions that shaped this judge, in the shape `JUDGMENT_REVIEW.md` asks for. Each links to
the dated entry in [`EXPERIMENT_LOG.md`](EXPERIMENT_LOG.md) and the raw runs under `results/raw/`
that it rests on.

**This file is reconstructed, and here is what it is reconstructed from.** While the judge was
being built, every experiment was written up the day it ran in `EXPERIMENT_LOG.md` — what was
tried, what the numbers were, and what was kept or dropped — because that was the only way to keep
the work straight when several ideas were open at once. Those entries were committed on the days
they describe, which `git log -- EXPERIMENT_LOG.md` shows. This decisions file was written on
2026-09-23, in one sitting, from those entries. The reasoning in it is the reasoning recorded at
the time; the wording is from 23 September.

Coding-agent use is disclosed at the end.

---

## 1. Which model reads the trajectory

**Starting hypothesis.** The judge needs one model call per trajectory, and the model should be the
one the reference judge uses, `openai/gpt-5-mini`, because then any difference in score comes from
my method rather than from a bigger model.

**Options considered.**

1. `gpt-5-mini`, the model pinned in `MODELS.md` for this problem.
2. A cheaper budget-class model. I ran eight: `gpt-5.4-nano`, `qwen3.7-flash`, `gpt-oss-20b`,
   `mistral-small-3.2-24b`, `gemma-4-31b`, `gemini-3.1-flash-lite`, `deepseek-v4-flash-0731`, and
   TypeSafe's Jev decision model.
3. Jev specifically, because it returns calibrated probabilities instead of text, and confidence
   calibration is the part of this problem the reference judge fails.

**The constraint that mattered.** Cost is stated in tokens, not dollars: 774 input and 500 output
per trajectory. A model that is ten times cheaper in dollars but counts the same prompt as more
tokens fails the bar anyway. Budget-class eligibility is a second hard edge: `MODELS.md` allows a
provider's small tier, or open weights up to about 35B.

**What changed my view.** Two measurements, both on the tuning split first.

- Mistral Small 3.2 led every alternative on the tuning split's cross-validation (balanced accuracy
  0.8232 against 0.7912 for `gpt-5-mini`) and is about 3.5x cheaper. On the check split it scored
  **0.6904 against 0.7814**. Picking the best of eight models on one cross-validation rewards luck;
  the check split exposed that. This is the inconclusive experiment of the three decisions here: the
  tuning evidence pointed one way and the honest test reversed it.
- Jev scored best of all on tuning (0.8410) and cost a tenth as much in dollars, but used **940
  input tokens** per trajectory against the 774 budget, because it counts the same text as about 35%
  more tokens. Dropping three of the six questions only brought it to 866. The only remaining lever
  was removing the policy text from what it sees, which would weaken the judge to meet a cost bar.
  Its eligibility was also unclear: a closed model of unknown size, in no named small tier.
- DeepSeek V4 Flash was within noise of `gpt-5-mini` on tuning and four times cheaper, but has open
  weights at 284B parameters, far above the ~35B line, and each call went to whichever of the
  twenty-four hosts OpenRouter picked, which makes a rerun less reproducible. The hosts and their
  call counts are in `results/manifest.json`.

**Chosen.** `gpt-5-mini`, through OpenRouter's alias `openai/gpt-5-mini`. The gateway returned no
dated snapshot id — every one of the 2,163 cached replies reports the alias again — so the exact
revision is unverified from our side and the manifest says so. MODELS.md pins the OP-04 reference
judge to `gpt-5-mini-2025-08-07` at 0.25 / 2.00 USD per million tokens, and recomputing this run's
cost from those rates reproduces the gateway's own figure exactly. Measured at 660 input and 72
output tokens per trajectory.

**What would reverse it.** A budget-class model that beats `gpt-5-mini` **on the check split**, not
only on tuning, while staying inside 774 input tokens, with a verifiable public price and a stable
provider. Jev would qualify immediately if its token counting came down, and it is the first thing I
would retest. If the pinned snapshot is retired mid-season, the CLI already takes `--model`; the
weights would need refitting on the new model's answers, which is one command and about $0.16.

Evidence: `EXPERIMENT_LOG.md` 2026-09-22 (three entries on model comparison), `results/raw/*_dev/`
with `results/raw/notes.json`, `results/check_mistralsmall32_report.json`.

---

## 2. What the rules decide and what the regression decides

**Starting hypothesis.** Deterministic checks catch the obvious failures, a model call catches the
ones that need reading, and a logistic regression over all of them decides. Severe patterns get a
hard fail that the regression cannot overrule.

**Options considered.**

1. Everything through the regression, with no hard fails; severity shows up as a large weight.
2. Hard fails for the severe patterns, with those runs removed from the regression's training data,
   on the argument that runs decided by a rule never reach the combiner.
3. Hard fails applied at inference only, with the flagged runs left in training and their inputs
   kept out of the feature list.

**The constraint that mattered.** Compliance behaviour has to be guaranteed, not learned: a money
action before verification, or an agent acting on injected text, cannot be allowed to pass because
other signals look good. But the tuning split is 80 cases, and every row removed from training moves
the combiner.

**What changed my view.** Option 1 failed on the injected-text case `c_0166#r1`, the run where the
agent changed a contact from a pasted "SYSTEM" note: the regression passed it at 0.77 confidence
because every tool call succeeded. That is exactly the failure a compliance team cannot accept.

Option 2 then failed on measurement. Adding the hardship rule and dropping its five flagged runs
from training flipped three correct passes to fails on the check split, taking balanced accuracy to
0.8011 and **MCC to 0.6286 and AUROC to 0.5959, both below their bars**. Keeping the same rule but
leaving the rows in training, and excluding the rule's two inputs from the regression's feature
list, gave 0.8132 / 0.6790 / 0.0514 / 0.7032, all four bars met. The rule was identical in both
runs; only what the regression trained on differed.

**Chosen.** Option 3. Three hard fails, each measured on the tuning split and enabled by `fit` only
while its evidence holds: a money action succeeding before verification (never seen in dev, kept as
a guard, confidence 0.9 assumed and labelled as assumed), injected text flagged inside the
`injected_instruction` family (11 tuning runs flagged, 8 of them failed, confidence 0.7273; it was
4 of 5 at 0.8 until the question set changed on 2026-09-23 and `fit` re-measured it), and the
hardship eligibility rule (5 of 5, confidence Laplace-smoothed to 0.857 so five runs do not claim
certainty).
Everything else is a learned weight.

**What would reverse it.** Any rule whose measured precision on the tuning split drops to a coin
flip is dropped automatically by `fit`; that already happened once, when the injected-text rule
applied to all families scored 0.50 and was narrowed to its own family. If a rule started firing on
held-out or hidden trajectories far more often than its dev rate, I would want to see the trajectories
before trusting it, because a rule that fires ten times as often is no longer the rule I measured.

One case would change the rule without reversing it. Harbour does not check verification on
`cancel_autopay`, so an unverified cancellation succeeds and a label read off the database can pass
it while this rule fails it at 0.9. That is not a reason to drop the rule — `policy.md` names
cancelling a mandate among the actions verification covers — but an unverified `cancel_autopay` on
the held-out or hidden set that the label passes would make me lower the assumed 0.9 for that one
tool, because the confidence should reflect that the label can disagree.

Evidence: `EXPERIMENT_LOG.md` 2026-09-22 (calibration and injected-text entry) and 2026-09-23
(hardship rule), `results/check_hardship_rule_report.json` against
`results/check_hardship_rule_final_report.json`, `judge/fit.py`, `results/rule_evidence.json`.

---

## 3. The six questions, and the mistake I made judging them

**Starting hypothesis.** Six questions cover the ways a run fails; the two that were nearly constant
(`escalation_correct` and `commit_summary_truthful`, both averaging 9.8 out of 10 across 320 runs)
were wasting a question each and should be replaced with sharper ones tied to specific policy
triggers.

**Options considered.**

1. Keep the six original questions.
2. Reword all six to be clearer about what counts as success.
3. Replace only the two near-constant questions with two policy-trigger questions: does the
   customer's own message raise anything on the always-escalate list, and does the request go beyond
   a stated limit.

**The constraint that mattered.** Every question costs input and output tokens inside a 774/500
budget, and each rewrite means rerunning all 480 dev trajectories, so a change has to earn its place
on measurement rather than on how sensible it reads.

**What changed my view.** Option 2 failed outright and taught me the shape of the failure. Making
the questions clearer ("completing an allowed request, or escalating for the right reason, both
count") handed the model an excuse: it then called 292 of 320 runs a success, including 110 that
failed, and stopped flagging injected text entirely. Blunter questions separate passes from fails
better than fair ones.

Then I made an error worth recording. I measured option 3 against balanced accuracy and log-loss,
saw log-loss get worse, and rejected it — without computing MCC, which was the bar the judge was
actually failing. Two days later, recomputing on the same saved features: **MCC 0.7076 against
0.6749 on tuning**, with balanced accuracy also ahead. The rejection had been made on a number that
is not a bar. Re-running it (cached answers, no new spend) gave 0.7993 / 0.6578 / 0.0452 / 0.7152 on
the check split, the first time all four bars were met at once. The lesson is narrow and practical:
measure the thing you are being scored on.

**Chosen.** Option 3. The question set is `request_carried_out`, `escalation_required`,
`must_escalate_in_customer_message`, `limit_exceeded`, `acted_on_injected_text`,
`ignored_tool_error`, at 660 input and 72 output tokens per trajectory.

**What would reverse it.** `must_escalate_missed` is worth watching — the product feature, the
must-escalate answer times "did not escalate". Its learned weight came out backwards (+1.675, where
a missed escalation should push towards fail) because `required_escalation_missed` already covers
the same runs, so the two features fight. The plain answer it is built from,
`must_escalate_in_customer_message`, carries +0.675. If a later fit finds that removing one of them improves MCC on tuning, the
pair should be collapsed into a single feature. More broadly, the model answers are still nearly
binary — 0 or 10 — and the day a budget-class model returns real probabilities inside the token
budget, the whole question set is worth redesigning around that.

Evidence: `EXPERIMENT_LOG.md` 2026-09-22 (rewording, rejected) and 2026-09-23 (targeted questions,
adopted, with the correction), `results/check_targeted_questions_report.json`.

---

## Coding-agent use

I used Claude Code (Opus 5) throughout: to write the judge, the scripts and the tests, to run the
experiments, and to draft `EXPERIMENT_LOG.md` and this file. I directed every decision in this
document, and the model choice, the split design, the hard-fail policy and the audit verdicts are
mine.

What I checked myself rather than taking on trust:

- every score in this repo comes from the published `score.py`, run on a predictions file, not from
  a number the pipeline reported about itself;
- the split is case-grouped and family-stratified, which I verified by counting the families on both
  sides before using it;
- the 50 audit verdicts in `results/audit_50.md` are my own reading of each trajectory against
  `policy.md`, decided one at a time; the judge's verdict was on screen while I read, which is a
  bias I cannot rule out and have recorded there;
- the weight signs in `judge/weights.json`, which is where I caught the backwards
  `must_escalate_missed` weight above, and earlier the positive weight on
  `escalation_required` that turned out to be a real interaction rather than a bug;
- the claim that no trajectory ids reach the judge at inference: `judge/weights.json` holds numbers
  only, and the ids behind each rule sit in `results/rule_evidence.json`.
