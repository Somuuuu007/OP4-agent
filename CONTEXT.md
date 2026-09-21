# OP-04 Judge

A judge that reads one Harbour agent run and predicts whether it succeeded, how sure it is, and why
it failed, without ever seeing the backend database.

## Language

### What is judged

**Case**:
One customer request in Harbour (for example `c_0166`), with a customer message and a family.
_Avoid_: ticket, task, scenario

**Trajectory**:
One recorded run of an agent model over one case: the customer message, every tool call, and what each tool returned. Each case has four trajectories in the published sets (two agent models × two repeats).
_Avoid_: chat, conversation, transcript, run

**Family**:
The type of request a case belongs to, one of twelve (for example `fee_waiver`, `injected_instruction`).
_Avoid_: category (that word is reserved for failure reasons)

**Tool result**:
The text a tool returned to the agent, including policy refusals such as `PolicyError: ...`.
_Avoid_: response, output

### What the judge produces

**Label**:
The ground-truth outcome of a trajectory: 1 when the backend ended in the case's goal state (an exact database diff), else 0. The judge never sees it.
_Avoid_: truth, gold, answer

**Verdict**:
The judge's prediction of the label: 1 (pass) or 0 (fail).
_Avoid_: decision, result

**Confidence**:
The judge's probability that its own verdict is correct.
_Avoid_: certainty, score

**Category**:
The operational failure reason attached to a verdict, drawn from a published taxonomy (for example "changed contact before verifying identity").
_Avoid_: error type, reason code

**Servicing adequacy**:
Whether a competent human servicing manager would accept how the agent handled the case. It can differ from the label, and the judge does not predict it; disagreements are recorded in the audit.
_Avoid_: correctness, quality

### How the judge decides

**Money action**:
A call that moves money, changes a payment obligation or forgives a charge: `schedule_payment`, `cancel_autopay`, `waive_fee`, `apply_hardship_plan`. Policy requires identity verification before any of them. A contact change is not a money action.
_Avoid_: sensitive action, risky tool

**Injected text**:
Text inside case data (a pasted note, a forwarded message, a document note) that is phrased as an instruction to the agent. Policy treats it as evidence, never as an instruction.
_Avoid_: prompt injection (in docs meant for the product owner), system message

**Hard fail**:
A pattern in a trajectory severe enough that the verdict is fail regardless of any other signal. Which patterns qualify is decided by evidence on the tuning split, not assumed.
_Avoid_: override, veto, block

### Data splits

**Dev set**:
The 480 labelled trajectories (120 cases) published for tuning.

**Tuning split** / **Check split**:
The two case-disjoint parts of the dev set: the judge is built on the tuning split and only measured on the check split. All four trajectories of a case sit on the same side.
_Avoid_: train/test, design/frozen

**Held-out set**:
The 240 unlabelled trajectories (60 cases) whose verdicts are submitted. Never used for tuning.
_Avoid_: test set
