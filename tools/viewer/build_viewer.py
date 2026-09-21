"""Chat Viewer banata hai: dev.jsonl + heldout.jsonl padh ke ek viewer.html likhta hai.

Chalane ka tarika (op04-judge folder se):
    python tools/viewer/build_viewer.py
Phir tools/viewer/viewer.html ko browser mein kholo.

Data company ki repo se aata hai, jo op04-judge ke bagal mein clone hai:
    OP04-Judge/Deployment.inc-Hiring-Problems/references/OP-04/
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]  # op04-judge/
DATA_DIR = REPO_ROOT.parent / "Deployment.inc-Hiring-Problems" / "references" / "OP-04"
TEMPLATE = HERE / "template.html"
OUTPUT = HERE / "viewer.html"


def load(path, split):
    # dono files mein "split" field "public" hi hai, isliye split file ke naam se dete hain
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            t = r["trajectory"]
            rows.append({
                "id": r["id"],
                "model": r["agent_model"],
                "split": split,
                "family": r.get("family", t["case"].get("family", "")),
                "difficulty": r.get("difficulty", t["case"].get("difficulty", "")),
                "label": r.get("label"),  # heldout mein None hoga
                "case": t["case"],
                "turns": t["turns"],
                "calls": t["audited_tool_calls"],
            })
    return rows


def main():
    rows = load(DATA_DIR / "dev.jsonl", "dev") + load(DATA_DIR / "heldout.jsonl", "heldout")
    tools = json.loads((DATA_DIR / "tool_schemas.json").read_text(encoding="utf-8"))
    payload = {"rows": rows, "tools": {t["name"]: t["description"] for t in tools}}
    data = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    html = TEMPLATE.read_text(encoding="utf-8").replace("__DATA__", data)
    OUTPUT.write_text(html, encoding="utf-8")
    print(f"{len(rows)} chats ke saath {OUTPUT} ban gaya")


if __name__ == "__main__":
    main()
