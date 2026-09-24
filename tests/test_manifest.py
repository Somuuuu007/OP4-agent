import json

from scripts.build_manifest import build_manifest


def write_reply(directory, name, model, input_tokens, output_tokens, cost,
                timestamp="2026-09-22T05:00:00+00:00"):
    directory.mkdir(parents=True, exist_ok=True)
    (directory / name).write_text(json.dumps({
        "case_id": "c_0001",
        "timestamp": timestamp,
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


def test_manifest_lifts_the_claimed_note_out_of_claimed(tmp_path):
    raw = tmp_path / "results" / "raw"
    write_reply(raw / "dev_gpt5mini", "a.json", "openai/gpt-5-mini", 600, 70, 0.0003)

    manifest = build_manifest(tmp_path, claimed={
        "dev_mcc": 0.7261,
        "claimed_note": "320 of the 480 rows are in-sample.",
    })

    assert manifest["claimed"] == {"dev_mcc": 0.7261}
    assert manifest["claimed_note"] == "320 of the 480 rows are in-sample."


def test_manifest_derives_provider_snapshot_and_timestamps_from_the_replies(tmp_path):
    raw = tmp_path / "results" / "raw"
    write_reply(raw / "dev_gpt5mini", "a.json", "openai/gpt-5-mini", 600, 70, 0.0003,
                timestamp="2026-09-22T12:18:35+00:00")
    write_reply(raw / "dev_gpt5mini", "b.json", "openai/gpt-5-mini", 700, 80, 0.0004,
                timestamp="2026-09-22T12:20:25+00:00")

    run = build_manifest(tmp_path, claimed={})["runs"][0]

    assert run["snapshot_reported_by_gateway"] == "openai/gpt-5-mini"
    assert run["provider"] == "OpenAI"
    assert run["timestamps"] == {"first": "2026-09-22T12:18:35+00:00",
                                 "last": "2026-09-22T12:20:25+00:00"}


def test_manifest_counts_the_hosts_when_a_run_was_spread_over_several(tmp_path):
    raw = tmp_path / "results" / "raw"
    directory = raw / "dev_spread"
    directory.mkdir(parents=True)
    for name, provider in [("a.json", "Venice"), ("b.json", "Venice"), ("c.json", "DeepInfra")]:
        (directory / name).write_text(json.dumps({
            "case_id": "c_0001",
            "timestamp": "2026-09-22T05:00:00+00:00",
            "reply": {"model": "m", "snapshot": "m", "provider": provider,
                      "input_tokens": 1, "output_tokens": 1, "cost": 0.0},
        }), encoding="utf-8")

    run = build_manifest(tmp_path, claimed={})["runs"][0]

    assert run["provider"] == {"Venice": 2, "DeepInfra": 1}


def test_manifest_falls_back_to_the_model_field_when_no_snapshot_is_reported(tmp_path):
    raw = tmp_path / "results" / "raw"
    raw.mkdir(parents=True)
    (raw / "jev_dev").mkdir()
    (raw / "jev_dev" / "a.json").write_text(json.dumps({
        "id": "m::c_0001#r0",
        "reply": {"model": "typesafe/jev-1.13-20260917", "provider": "TypeSafe", "answers": {},
                  "usage": {"input_tokens": 900, "output_tokens": 120, "cost": 0.0001}},
    }), encoding="utf-8")

    run = build_manifest(tmp_path, claimed={})["runs"][0]

    assert run["snapshot_reported_by_gateway"] == "typesafe/jev-1.13-20260917"
    assert run["timestamps"] is None


def test_manifest_merges_the_hand_written_run_meta(tmp_path):
    raw = tmp_path / "results" / "raw"
    write_reply(raw / "dev_gpt5mini", "a.json", "openai/gpt-5-mini", 600, 70, 0.0003)
    (raw / "run_meta.json").write_text(json.dumps({
        "dev_gpt5mini": {"config": {"reasoning_effort": "minimal", "max_output_tokens": 500},
                         "seed": None},
    }), encoding="utf-8")

    run = build_manifest(tmp_path, claimed={})["runs"][0]

    assert run["config"] == {"reasoning_effort": "minimal", "max_output_tokens": 500}
    assert run["seed"] is None


def test_manifest_splits_one_cache_directory_into_a_row_per_run(tmp_path):
    raw = tmp_path / "results" / "raw"
    write_reply(raw / "gpt5mini", "a.json", "openai/gpt-5-mini", 600, 70, 0.0003,
                timestamp="2026-09-22T05:27:00+00:00")
    write_reply(raw / "gpt5mini", "b.json", "openai/gpt-5-mini", 700, 80, 0.0004,
                timestamp="2026-09-22T12:18:35+00:00")
    write_reply(raw / "gpt5mini", "c.json", "openai/gpt-5-mini", 900, 90, 0.0005,
                timestamp="2026-09-22T12:20:25+00:00")
    (raw / "run_splits.json").write_text(json.dumps({"gpt5mini": [
        {"run_id": "gpt5mini_dev_prompt_v1",
         "timestamp_from": "2026-09-22T05:00:00+00:00", "timestamp_to": "2026-09-22T06:00:00+00:00"},
        {"run_id": "gpt5mini_dev_final",
         "timestamp_from": "2026-09-22T12:18:00+00:00", "timestamp_to": "2026-09-22T12:21:00+00:00"},
    ]}), encoding="utf-8")

    runs = {run["run_id"]: run for run in build_manifest(tmp_path, claimed={})["runs"]}

    assert set(runs) == {"gpt5mini_dev_prompt_v1", "gpt5mini_dev_final"}
    final = runs["gpt5mini_dev_final"]
    assert final["trajectories"] == 2
    assert final["input_tokens"] == 1600
    assert final["avg_input_tokens"] == 800.0
    assert final["avg_output_tokens"] == 85.0
    assert final["raw_path"] == "results/raw/gpt5mini"
    assert final["selector"] == {"timestamp_from": "2026-09-22T12:18:00+00:00",
                                 "timestamp_to": "2026-09-22T12:21:00+00:00"}


def test_manifest_refuses_a_split_that_leaves_replies_out(tmp_path):
    raw = tmp_path / "results" / "raw"
    write_reply(raw / "gpt5mini", "a.json", "openai/gpt-5-mini", 600, 70, 0.0003,
                timestamp="2026-09-22T05:27:00+00:00")
    write_reply(raw / "gpt5mini", "b.json", "openai/gpt-5-mini", 700, 80, 0.0004,
                timestamp="2026-09-22T12:18:35+00:00")
    (raw / "run_splits.json").write_text(json.dumps({"gpt5mini": [
        {"run_id": "gpt5mini_dev_prompt_v1",
         "timestamp_from": "2026-09-22T05:00:00+00:00", "timestamp_to": "2026-09-22T06:00:00+00:00"},
    ]}), encoding="utf-8")

    try:
        build_manifest(tmp_path, claimed={})
    except ValueError as error:
        assert "1 of 2" in str(error)
    else:
        raise AssertionError("a split that drops replies must not build a manifest")


def test_manifest_hashes_inputs_by_content_not_by_line_ending(tmp_path):
    raw = tmp_path / "results" / "raw"
    write_reply(raw / "dev_gpt5mini", "a.json", "openai/gpt-5-mini", 600, 70, 0.0003)
    lf = tmp_path / "dev_lf.jsonl"
    crlf = tmp_path / "dev_crlf.jsonl"
    lf.write_bytes(b'{"id": "a"}\n{"id": "b"}\n')
    crlf.write_bytes(b'{"id": "a"}\r\n{"id": "b"}\r\n')

    on_linux = build_manifest(tmp_path, claimed={}, input_files=[lf])["inputs_sha256"]["dev_lf.jsonl"]
    on_windows = build_manifest(tmp_path, claimed={}, input_files=[crlf])["inputs_sha256"]["dev_crlf.jsonl"]

    assert on_windows == on_linux


def test_manifest_records_where_the_data_came_from(tmp_path):
    raw = tmp_path / "results" / "raw"
    write_reply(raw / "dev_gpt5mini", "a.json", "openai/gpt-5-mini", 600, 70, 0.0003)

    manifest = build_manifest(tmp_path, claimed={}, data={"commit": "d87699b"})

    assert manifest["data"] == {"commit": "d87699b"}
