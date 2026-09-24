"""Check that the public board checkout beside this repo is byte-for-byte what was published.

Every file listed in the board's own RELEASE_MANIFEST.json is hashed and compared. A Windows clone
stores text files with CRLF, so a file also passes when the digest matches the same content with
line endings normalised; binary files only ever match raw.
"""
import argparse
import hashlib
import json
from pathlib import Path

DEFAULT_BOARD = Path(__file__).resolve().parent.parent.parent / "Deployment.inc-Hiring-Problems"


def check(board):
    board = Path(board)
    release = board / "RELEASE_MANIFEST.json"
    if not release.exists():
        raise SystemExit(f"no RELEASE_MANIFEST.json under {board}")
    files = json.loads(release.read_text(encoding="utf-8"))["files"]
    raw_ok, normalised_ok, modified, absent = 0, 0, [], 0
    for name, published in files.items():
        path = board / name
        if not path.exists():
            absent += 1
            continue
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() == published:
            raw_ok += 1
        elif hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest() == published:
            normalised_ok += 1
        else:
            modified.append(name)
    return raw_ok, normalised_ok, modified, absent


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--board", default=str(DEFAULT_BOARD))
    args = parser.parse_args()
    raw_ok, normalised_ok, modified, absent = check(args.board)
    print(f"{raw_ok + normalised_ok + len(modified)} files checked, {len(modified)} modified")
    print(f"  identical bytes:           {raw_ok}")
    print(f"  identical after CRLF->LF:  {normalised_ok}")
    if absent:
        print(f"  listed but not in this checkout: {absent}")
    for name in modified:
        print(f"  MODIFIED {name}")
    raise SystemExit(1 if modified else 0)


if __name__ == "__main__":
    main()
