"""Build results/manifest.json: the claimed metrics, and one row per model run with its raw path.

Every directory under results/raw/ is one run. Its cached replies carry the model snapshot, token
counts and cost, so the totals here are measured, not estimated. Runs whose answers were rejected
for the final judge are listed too, because the budget covers every run.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

RAW = Path("results/raw")


def _replies(run_dir):
    for path in sorted(run_dir.glob("*.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        reply = record.get("reply")
        if not isinstance(reply, dict):
            continue
        usage = reply.get("usage")
        if isinstance(usage, dict):  # the systemone endpoint nests its token counts
            reply = {**reply, **usage}
        yield reply


def _run_row(run_dir, root):
    replies = list(_replies(run_dir))
    if not replies:
        return None
    models = sorted({r.get("model") for r in replies if r.get("model")})
    snapshots = sorted({r.get("snapshot") for r in replies if r.get("snapshot")})
    costs = [r.get("cost") for r in replies if r.get("cost") is not None]
    return {
        "run_id": run_dir.name,
        "status": "completed",
        "model": models[0] if len(models) == 1 else models,
        "snapshot": snapshots[0] if len(snapshots) == 1 else snapshots,
        "trajectories": len(replies),
        "input_tokens": sum(r["input_tokens"] for r in replies),
        "output_tokens": sum(r["output_tokens"] for r in replies),
        "cost_usd": round(sum(costs), 6) if costs else None,
        "raw_path": str(run_dir.relative_to(root)).replace("\\", "/"),
    }


def _sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_manifest(root, claimed, prediction_files=(), input_files=()):
    root = Path(root)
    notes_file = root / RAW / "notes.json"
    notes = json.loads(notes_file.read_text(encoding="utf-8")) if notes_file.exists() else {}
    runs = []
    raw_root = root / RAW
    for run_dir in sorted(p for p in raw_root.iterdir() if p.is_dir()) if raw_root.exists() else []:
        row = _run_row(run_dir, root)
        if row:
            if run_dir.name in notes:
                row["note"] = notes[run_dir.name]
            runs.append(row)
    manifest = {"claimed": claimed, "runs": runs}
    predictions = {}
    for path in prediction_files:
        path = Path(path)
        if path.exists():
            predictions[str(path.relative_to(root)).replace("\\", "/")] = {
                "lines": sum(1 for line in path.read_text(encoding="utf-8").splitlines() if line.strip()),
                "sha256": _sha256(path),
            }
    if predictions:
        manifest["predictions"] = predictions
    inputs = {Path(p).name: _sha256(Path(p)) for p in input_files if Path(p).exists()}
    if inputs:
        manifest["inputs_sha256"] = inputs
    return manifest


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--claimed", required=True, help="JSON file with the claimed metrics")
    parser.add_argument("--output", default=str(REPO / "results" / "manifest.json"))
    args = parser.parse_args()
    claimed = json.loads(Path(args.claimed).read_text(encoding="utf-8"))
    board = REPO.parent / "Deployment.inc-Hiring-Problems" / "references" / "OP-04"
    manifest = build_manifest(REPO, claimed, prediction_files=[
        REPO / "results" / "heldout_predictions.jsonl",
        REPO / "results" / "dev_predictions.jsonl",
    ], input_files=[board / "dev.jsonl", board / "heldout.jsonl"])
    Path(args.output).write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")
    total = sum(r["cost_usd"] or 0 for r in manifest["runs"])
    print(f"{len(manifest['runs'])} runs, total measured spend ${total:.4f} -> {args.output}")


if __name__ == "__main__":
    main()
