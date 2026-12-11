#!/usr/bin/env python3
"""Open the committed Relate store and run the example queries. No Django, no server.

    python scripts/explore_graph.py                       # all queries in docs/example_queries.cypher
    python scripts/explore_graph.py "MATCH (n) RETURN count(n) AS n"
    RELATE_STORE_PATH=path/to/other.rl python scripts/explore_graph.py

Relate allows one writer per .rl file, so stop the app server first
(or copy the file and point RELATE_STORE_PATH at the copy).
"""

import os
import re
import sys
from pathlib import Path

import relate

ROOT = Path(__file__).resolve().parent.parent
STORE = Path(os.environ.get("RELATE_STORE_PATH", "data/kitchen.rl"))
if not STORE.is_absolute():
    STORE = ROOT / "backend" / STORE  # same rule as Django settings
QUERIES = ROOT / "docs" / "example_queries.cypher"


def load_queries():
    text = QUERIES.read_text(encoding="utf-8")
    blocks = re.split(r"^// == ", text, flags=re.MULTILINE)[1:]
    out = []
    for block in blocks:
        title, _, body = block.partition("\n")
        body = "\n".join(line for line in body.splitlines() if not line.strip().startswith("//"))
        out.append((title.strip(), body.strip().rstrip(";")))
    return out


def show(rows):
    if not rows:
        print("  (no rows)")
        return
    for row in rows:
        print("  " + " | ".join(f"{k}: {v}" for k, v in row.items()))


def main():
    if not STORE.exists():
        sys.exit(f"Store not found: {STORE}\nCreate it with: cd backend && python manage.py seed_graph")
    try:
        conn = relate.connect(str(STORE), read_only=True)
    except relate.Error as exc:
        sys.exit(f"Could not open {STORE}: {exc}\nIf the app server is running, stop it first (one writer per file).")
    print(f"Relate {relate.__version__} - single-file store: {STORE}\n")
    queries = [("custom query", sys.argv[1])] if len(sys.argv) > 1 else load_queries()
    for title, cypher in queries:
        print(f"== {title}")
        try:
            show([dict(row) for row in conn.execute(cypher)])
        except relate.Error as exc:
            print(f"  error: {exc}")
        print()
    conn.close()


if __name__ == "__main__":
    main()
