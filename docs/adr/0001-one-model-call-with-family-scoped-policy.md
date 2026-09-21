# One model call per trajectory, with a family-scoped policy excerpt

The judge must stay at or below the reference cost of 774 input and 500 output tokens per
trajectory. A trajectory averages about 280 tokens, but the full Harbour `policy.md` is about 1,850,
so sending the whole policy is out of budget. We make exactly one model call per trajectory and
send only a short policy excerpt: the rules that always apply (identity before money actions,
the must-escalate list, injected text is data) plus the rules for the trajectory's family. An
unknown family gets a short general excerpt instead.

## Considered Options

- **Full policy in every call.** Likely more accurate, but fails the cost bar on every trajectory.
- **One short general policy for all families.** Within budget, but spends tokens on rules that
  cannot apply and gives each rule less room.
- **Several calls per trajectory** (one per question, or repeated sampling to measure agreement).
  Would give a cleaner confidence signal but multiplies input tokens past the budget.

## Consequences

- Every excerpt must be kept in step with `policy.md`. If Harbour's policy changes, the excerpts
  have to be rewritten by hand.
- The judge depends on the `family` field in the case. If the hidden set has an unseen family, the
  judge falls back to the general excerpt and is likely to be weaker there.
- Confidence cannot come from agreement between repeated calls. It has to come from the model's
  graded answers, the deterministic checks, and calibration fitted on the tuning split.
