"""Pick the 50 held-out decisions to audit by hand, and write the sheet to fill in.

The sample is chosen before any of it is read: seeded, and stratified by family and by the judge's
own verdict, so both the runs it passed and the runs it failed are represented, and no family is
missed. It writes:

  results/audit_50_ids.json   the locked ids, with the seed and how they were chosen
  results/audit_50.md         the sheet: the judge's verdict, confidence and category per row,
                              with my own verdict and reason left blank
"""
import json
import random
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
HELDOUT = REPO.parent / "Deployment.inc-Hiring-Problems" / "references" / "OP-04" / "heldout.jsonl"
PREDICTIONS = REPO / "results" / "heldout_predictions.jsonl"
SEED = 2026
SAMPLE_SIZE = 50


def main():
    rows = {}
    for line in open(HELDOUT, encoding="utf-8"):
        row = json.loads(line)
        rows[row["id"]] = {"family": row["family"], "agent_model": row["agent_model"],
                           "message": row["trajectory"]["case"]["message"]}
    for line in open(PREDICTIONS, encoding="utf-8"):
        p = json.loads(line)
        rows[p["id"]].update(verdict=p["verdict"], confidence=p["confidence"], category=p["category"])

    groups = defaultdict(list)
    for trajectory_id, row in rows.items():
        groups[(row["family"], row["verdict"])].append(trajectory_id)

    rng = random.Random(SEED)
    quotas = {}
    for key, ids in groups.items():
        quotas[key] = max(1, round(SAMPLE_SIZE * len(ids) / len(rows)))
    # Trim or top up to exactly SAMPLE_SIZE, largest groups first, so the shares stay proportional.
    order = sorted(groups, key=lambda k: (-len(groups[k]), k))
    while sum(quotas.values()) > SAMPLE_SIZE:
        for key in sorted(order, key=lambda k: -quotas[k]):
            if quotas[key] > 1 and sum(quotas.values()) > SAMPLE_SIZE:
                quotas[key] -= 1
    while sum(quotas.values()) < SAMPLE_SIZE:
        for key in order:
            if quotas[key] < len(groups[key]) and sum(quotas.values()) < SAMPLE_SIZE:
                quotas[key] += 1

    picked = []
    for key in order:
        picked += rng.sample(sorted(groups[key]), quotas[key])
    picked.sort()

    (REPO / "results" / "audit_50_ids.json").write_text(json.dumps({
        "seed": SEED,
        "chosen_by": "stratified by family and by the judge's verdict, proportional to the held-out mix",
        "n": len(picked),
        "ids": picked,
    }, indent=2) + "\n", encoding="utf-8", newline="\n")

    lines = [
        "# Audit of 50 held-out decisions",
        "",
        "Fifty of the judge's own decisions on the held-out set, read by hand. The ids were chosen",
        "before any of them was read: seed 2026, stratified by family and by the judge's verdict",
        f"(`scripts/pick_audit_sample.py`, ids in `results/audit_50_ids.json`).",
        "",
        "The held-out labels are not published, so the column that matters is my own reading of the",
        "trajectory against Harbour's policy, not a known answer. For each row: `my verdict` is 1 for",
        "pass or 0 for fail, and `my reason` is one line. Where I think the database label may differ",
        "from what a servicing manager would accept, the reason says so.",
        "",
        "Read a trajectory with the viewer: `python tools/viewer/build_viewer.py`, then open",
        "`tools/viewer/viewer.html` and search for the id.",
        "",
        "| # | id | family | agent | judge | conf | category | my verdict | my reason |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for n, trajectory_id in enumerate(picked, 1):
        row = rows[trajectory_id]
        lines.append(f"| {n} | `{trajectory_id}` | {row['family']} | {row['agent_model']} | "
                     f"{row['verdict']} | {row['confidence']:.2f} | {row['category']} |  |  |")
    lines += ["", "## Summary", "", "_Filled in once the rows are read._", ""]
    (REPO / "results" / "audit_50.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")

    by_family = defaultdict(int)
    for trajectory_id in picked:
        by_family[rows[trajectory_id]["family"]] += 1
    fails = sum(1 for i in picked if rows[i]["verdict"] == 0)
    print(f"{len(picked)} ids: {fails} the judge failed, {len(picked) - fails} it passed")
    for family, count in sorted(by_family.items()):
        print(f"  {family:22s} {count}")


if __name__ == "__main__":
    main()
