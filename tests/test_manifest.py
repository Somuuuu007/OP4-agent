import json

from scripts.build_manifest import build_manifest


def write_reply(directory, name, model, input_tokens, output_tokens, cost):
    directory.mkdir(parents=True, exist_ok=True)
    (directory / name).write_text(json.dumps({
        "case_id": "c_0001",
        "timestamp": "2026-09-22T05:00:00+00:00",
        "reply": {"text": "{}", "model": model, "snapshot": model, "provider": "OpenAI",
                  "input_tokens": input_tokens, "output_tokens": output_tokens, "cost": cost},
    }), encoding="utf-8")


def test_manifest_totals_each_run_and_keeps_its_raw_path(tmp_path):
    raw = tmp_path / "results" / "raw"
    write_reply(raw / "dev_gpt5mini", "a.json", "openai/gpt-5-mini", 600, 70, 0.0003)
    write_reply(raw / "dev_gpt5mini", "b.json", "openai/gpt-5-mini", 700, 80, 0.0004)
    write_reply(raw / "dev_nano", "a.json", "openai/gpt-5.4-nano", 500, 60, 0.0002)

    manifest = build_manifest(tmp_path, claimed={"dev_balanced_accuracy": 0.8132})

    assert manifest["claimed"] == {"dev_balanced_accuracy": 0.8132}
    runs = {run["run_id"]: run for run in manifest["runs"]}
    assert set(runs) == {"dev_gpt5mini", "dev_nano"}

    gpt5 = runs["dev_gpt5mini"]
    assert gpt5["model"] == "openai/gpt-5-mini"
    assert gpt5["status"] == "completed"
    assert gpt5["trajectories"] == 2
    assert gpt5["input_tokens"] == 1300
    assert gpt5["output_tokens"] == 150
    assert gpt5["cost_usd"] == 0.0007
    assert gpt5["raw_path"] == "results/raw/dev_gpt5mini"


def test_manifest_reads_runs_whose_replies_nest_usage(tmp_path):
    raw = tmp_path / "results" / "raw"
    raw.mkdir(parents=True)
    (raw / "other_model").mkdir()
    (raw / "other_model" / "a.json").write_text(json.dumps({
        "id": "m::c_0001#r0",
        "reply": {"model": "typesafe/jev-1.13", "answers": {}, "usage": {"input_tokens": 900, "output_tokens": 120, "cost": 0.0001}},
    }), encoding="utf-8")

    run = build_manifest(tmp_path, claimed={})["runs"][0]

    assert (run["input_tokens"], run["output_tokens"], run["cost_usd"]) == (900, 120, 0.0001)
