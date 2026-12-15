"""Re-score any complete replication using the pre-registered evaluator. No solver execution."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from assess import load_records, rows, summarize
from publish import table
from trials import HERE, put


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--records", type=Path, default=HERE / "records")
    parser.add_argument("--replay", type=Path, default=HERE / "replay.json")
    parser.add_argument("--save", type=Path, help="Write full statistics to a new JSON file")
    args = parser.parse_args()
    if args.save and args.save.exists():
        parser.error("Choose a new file for the statistics")
    data = summarize(rows(load_records(args.records), json.loads(args.replay.read_bytes())))
    print(table(data))
    if args.save:
        put(args.save, json.dumps(data, sort_keys=True, indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
