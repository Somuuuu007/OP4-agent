"""Build results/manifest.json: the claimed metrics, and one row per model run with its raw path.

Every directory under results/raw/ is one run. Its cached replies carry the model snapshot, token
counts and cost, so the totals here are measured, not estimated. Runs whose answers were rejected
for the final judge are listed too, because the budget covers every run.
"""
import argparse
import collections
import hashlib
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

RAW = Path("results/raw")


def _records(run_dir):
    for path in sorted(run_dir.glob("*.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        reply = record.get("reply")
        if not isinstance(reply, dict):
            continue
        usage = reply.get("usage")
        if isinstance(usage, dict):  # the systemone endpoint nests its token counts
            reply = {**reply, **usage}
        yield record, reply


def _one_or_all(values):
    """A single value when every reply agreed, otherwise the sorted list of what they reported."""
    unique = sorted({v for v in values if v})
    return unique[0] if len(unique) == 1 else unique


def _row(run_id, records, run_dir, root, selector=None):
    replies = [reply for _, reply in records]
    models = sorted({r.get("model") for r in replies if r.get("model")})
    costs = [r.get("cost") for r in replies if r.get("cost") is not None]
    # What the gateway itself reported. Jev's replies carry the dated id in "model" and no
    # "snapshot" key at all, so fall back to it rather than reporting nothing.
    snapshot = _one_or_all(r.get("snapshot") or r.get("model") for r in replies)
    hosts = collections.Counter(r["provider"] for r in replies if r.get("provider"))
    stamps = sorted(rec["timestamp"] for rec, _ in records if rec.get("timestamp"))
    row = {
        "run_id": run_id,
        "status": "completed",
        "model": models[0] if len(models) == 1 else models,
        "snapshot_reported_by_gateway": snapshot,
        "provider": (next(iter(hosts)) if len(hosts) == 1
                     else dict(hosts.most_common()) if hosts else None),
        "timestamps": {"first": stamps[0], "last": stamps[-1]} if stamps else None,
        "trajectories": len(replies),
        "input_tokens": sum(r["input_tokens"] for r in replies),
        "output_tokens": sum(r["output_tokens"] for r in replies),
        "avg_input_tokens": round(sum(r["input_tokens"] for r in replies) / len(replies), 1),
        "avg_output_tokens": round(sum(r["output_tokens"] for r in replies) / len(replies), 1),
        "cost_usd": round(sum(costs), 6) if costs else None,
        "raw_path": str(run_dir.relative_to(root)).replace("\\", "/"),
    }
    if selector:
        # One cache directory can hold several runs: the files stay put (reproduce.sh reads them
        # as its cache) and the run is named by the window its replies were written in.
        row["selector"] = selector
    return row


def _run_rows(run_dir, root, splits):
    """One row per run in this directory: usually one, several when run_splits.json names them."""
    records = list(_records(run_dir))
    if not records:
        return []
    groups = splits.get(run_dir.name)
    if not groups:
        return [_row(run_dir.name, records, run_dir, root)]
    rows, counted = [], 0
    for group in groups:
        selector = {"timestamp_from": group["timestamp_from"], "timestamp_to": group["timestamp_to"]}
        chosen = [(rec, rep) for rec, rep in records
                  if selector["timestamp_from"] <= (rec.get("timestamp") or "") < selector["timestamp_to"]]
        if not chosen:
            raise ValueError(f"{run_dir.name}: {group['run_id']} selects no replies")
        counted += len(chosen)
        rows.append(_row(group["run_id"], chosen, run_dir, root, selector=selector))
    if counted != len(records):
        # Every reply is spend that has to appear somewhere, so a split that drops one is a bug.
        raise ValueError(f"{run_dir.name}: the split covers {counted} of {len(records)} replies")
    return rows


def _sha256(path):
    """Hash the content, not the checkout. A Windows clone stores the board's files with CRLF
    line endings; hashing those bytes gives a digest that matches nothing the board published."""
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def build_manifest(root, claimed, prediction_files=(), input_files=(), data=None):
    root = Path(root)
    notes_file = root / RAW / "notes.json"
    notes = json.loads(notes_file.read_text(encoding="utf-8")) if notes_file.exists() else {}
    meta_file = root / RAW / "run_meta.json"
    meta = json.loads(meta_file.read_text(encoding="utf-8")) if meta_file.exists() else {}
    splits_file = root / RAW / "run_splits.json"
    splits = json.loads(splits_file.read_text(encoding="utf-8")) if splits_file.exists() else {}
    runs = []
    raw_root = root / RAW
    for run_dir in sorted(p for p in raw_root.iterdir() if p.is_dir()) if raw_root.exists() else []:
        for row in _run_rows(run_dir, root, splits):
            if row["run_id"] in notes:
                row["note"] = notes[row["run_id"]]
            # Facts no reply carries: the price source, what we sent, the snapshot disclosure.
            row.update(meta.get(row["run_id"], {}))
            runs.append(row)
    claimed = dict(claimed)
    note = claimed.pop("claimed_note", None)  # a note about the claim is not part of the claim
    manifest = {"claimed": claimed}
    if note:
        manifest["claimed_note"] = note
    if data:
        manifest["data"] = data
    manifest["runs"] = runs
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


def _board(board_root):
    """Which checkout of the public board the trajectories came from, read from the board itself."""
    if not board_root.exists():
        return None
    data = {"repo": "https://github.com/Deployment-inc/Deployment.inc-Hiring-Problems"}
    head = subprocess.run(["git", "-C", str(board_root), "rev-parse", "HEAD"],
                          capture_output=True, text=True)
    if head.returncode == 0:
        data["commit"] = head.stdout.strip()
    release = board_root / "RELEASE_MANIFEST.json"
    if release.exists():
        files = json.loads(release.read_text(encoding="utf-8")).get("files", {})
        data["published_sha256"] = {name.rsplit("/", 1)[-1]: digest
                                    for name, digest in files.items()
                                    if name in ("references/OP-04/dev.jsonl",
                                                "references/OP-04/heldout.jsonl")}
    return data


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--claimed", required=True, help="JSON file with the claimed metrics")
    parser.add_argument("--output", default=str(REPO / "results" / "manifest.json"))
    args = parser.parse_args()
    claimed = json.loads(Path(args.claimed).read_text(encoding="utf-8"))
    board_root = REPO.parent / "Deployment.inc-Hiring-Problems"
    board = board_root / "references" / "OP-04"
    manifest = build_manifest(REPO, claimed, prediction_files=[
        REPO / "results" / "heldout_predictions.jsonl",
        REPO / "results" / "dev_predictions.jsonl",
    ], input_files=[board / "dev.jsonl", board / "heldout.jsonl"], data=_board(board_root))
    Path(args.output).write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")
    total = sum(r["cost_usd"] or 0 for r in manifest["runs"])
    print(f"{len(manifest['runs'])} runs, total measured spend ${total:.4f} -> {args.output}")


if __name__ == "__main__":
    main()
