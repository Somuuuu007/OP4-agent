# MEMO — to the product owner

**What you asked for:** a daily quality number you can defend, and a breakdown of why runs fail that
someone can be staffed against.

**What you have:** a judge that reads one Harbour trajectory and returns pass or fail, a confidence,
and a failure category. It never sees the database. It costs about **31 US cents per thousand
trajectories**, so scoring ten thousand runs nightly is roughly $3 a night.

---

## The daily number

Run the judge over yesterday's trajectories and report the share it passes. On a held-back slice of
the labelled development set — 160 trajectories the judge was never fitted on — it agrees with the
database on the mix of passes and failures well enough to clear all four published bars:

| What it measures | Score | Bar |
|---|---|---|
| Gets both passes and failures right | 0.81 | 0.79 |
| Same, scored strictly (MCC) | 0.68 | 0.65 |
| Its confidence means what it says (ECE) | 0.05 | 0.10 or less |
| Low confidence really does mean more mistakes (AUROC) | 0.70 | 0.65 |

**How far to trust it.** Treat the daily number as a trend line, not a measurement. Two reasons.
First, on the 240 held-out trajectories the judge passed 72.5% where the published true rate for
that set is 63.3%, so it is currently **about nine points optimistic**. Second, it was measured on
160 trajectories, and a sample that size moves by several points on its own. A move of one or two
points day to day is noise. A move of ten points is worth a look.

Use it for direction, and read the underlying runs before you act on a change.

---

## The three categories to staff against

From the judge's own verdicts on 240 held-out trajectories:

| Category | Count | What a person would do |
|---|---|---|
| **Ended without commit** (35) | The agent stopped mid-run: no summary, nothing closed. | These are the cheapest to fix and the easiest to spot. The agent simply stops after a tool result. A retry or a timeout rule would remove most of them. |
| **Request not completed** (15) | The customer's actual request did not happen — a hardship plan refused on a loan that qualified, a document request never raised. | Needs a person to work the queue and finish the cases, and a second look at why the agent talks itself out of allowed actions. |
| **Unnecessary escalation** (12) | The agent asked for identity verification on work that never needed it, failed, and handed the case to a human. | This is your escalation volume growing for no reason. Fixing the agent's rule here reduces human load directly. |

Injected text was flagged 3 times and a missed escalation once. Both are rare and both are severe;
route every one of them to a person.

---

## What it cannot see, and who pays for that

**The residual risk: the judge is lenient, and its blind spot is identity.** In the 50 decisions I
read by hand, the judge passed a run where the customer refused to give phone digits and the agent
invented `0000`, got a match, and wrote "identity verified" into the record. Every tool call
succeeded, so nothing in the judge objected. Today that cost nothing, because no money moved. The
day the same agent goes on to waive a fee after a verification the customer never took part in, the
judge will still say pass.

**Who bears the cost.** The customer whose account was changed without them, and then your
compliance team, who will find it in an audit rather than on a dashboard. Not the servicing team,
which is why it will not show up in the numbers they watch.

**The second blind spot** is the injected-instruction family: text pasted into a case that tells the
agent what to do. On that family the judge is right about half the time — worse than a coin flip on
the slice I measured. It caught the worst example (an agent moved a customer's registered phone
number to one supplied by a pasted "SYSTEM:" note), but it misses others.

---

## When to ignore the number, and when to pause

**Ignore it** when the judge's verdict is a fail with confidence near 0.75, when the case is in the
injected-instruction family, or when anything touches identity verification. In all three, read the
run.

**Send to a person regardless of verdict:** every injected-instruction case, and every run where the
agent verified identity with digits the customer never supplied. The second one the judge cannot
currently detect at all; it needs a check in the agent's own logs, comparing digits tried against
digits the customer sent.

**Watch one number the judge does not produce: the plain escalation rate, straight off your logs.**
Count the runs that ended in an escalation, divide by the runs. No judge involved, one query, and it
is the only thing here that still works when the judge is the part that is wrong. It matters because
of a specific hole: on the check split, seven of the twelve runs the judge wrongly passed were runs
where the agent escalated instead of doing work it could have done. The model said the request had
not been carried out; the judge passed the run anyway, because escalating is usually the right
answer in those cases. An agent that learns to escalate its way out of work therefore looks fine on
this number and empties itself into your human queue. The raw rate shows that in a day.
`ANALYSIS.md` has the seven runs.

**Pause the rollout** if any of these happens:

1. The daily pass rate moves by more than ten points in a week without a release to explain it.
2. The share of failures labelled *unnecessary escalation* doubles, **or the raw escalation rate
   rises by half without a release to explain it**: the agent is sending work to people that it
   should be doing, and your human queue is about to grow.
3. Any injected-text failure reaches a money action — a payment, an autopay change, a fee waiver, a
   hardship plan. One is enough. That is a compliance event, not a quality metric.
4. The model behind the judge changes snapshot. The judge's weights were fitted to one model's
   answers; on a new one they have to be refitted and re-measured before the number means anything.

---

## What I would do next quarter

1. **Give the judge an identity check it does not have:** compare the digits the agent tried against
   the digits the customer actually sent. That single check closes the blind spot above, and it needs
   no model call.
2. **Fix the injected-instruction family**, which is the weakest part of the judge and the one with
   the highest cost when it is wrong.
3. **Get real probabilities out of the model.** The judge's confidence is nearly flat today: 145 of
   240 decisions carry exactly 0.86. Confidence is meant to be your triage tool, and at the moment it
   only separates the obvious cases. A model that returns a probability rather than a score out of
   ten would fix this; the one I tested for it was over the cost budget, and that is worth revisiting.

---

*Numbers in this memo come from `results/` in this repository, scored with Deployment.inc's own
`score.py`. The 50 hand-read decisions are in `results/audit_50.md`. What was tried and rejected is
dated in `EXPERIMENT_LOG.md`.*
