from __future__ import annotations

import argparse
import json
from pathlib import Path
from uuid import UUID, uuid5

from .excel_playbook_parser import parse_playbook_excel
from .supabase_client import get_supabase

NAMESPACE = UUID("d2a2e1f5-6b8a-4e73-8c54-9984510b82e2")


def stable_id(contract_family: str, clause_name: str) -> str:
    return str(uuid5(NAMESPACE, f"{contract_family}:{clause_name}"))


def main():
    parser = argparse.ArgumentParser(description="Ingest playbook clauses into Supabase.")
    parser.add_argument("--excel", required=True, help="Path to the Playbook Excel (.xlsx)")
    parser.add_argument("--out-seed-json", default=None, help="Optional path to write a seed JSON file")
    parser.add_argument("--wipe", action="store_true", help="Delete existing clauses before ingesting")

    args = parser.parse_args()
    path = args.excel

    rows = parse_playbook_excel(path)
    for r in rows:
        r["id"] = stable_id(r["contract_family"], r["clause_name"])

    if args.out_seed_json:
        Path(args.out_seed_json).write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")

    sb = get_supabase()

    if args.wipe:
        # wipe all rows (service role required)
        sb.table("playbook_clauses").delete().neq("contract_family", "").execute()

    # Upsert on (contract_family, clause_name) unique constraint
    sb.table("playbook_clauses").upsert(rows, on_conflict="contract_family,clause_name").execute()
    print(f"✅ Ingested {len(rows)} clauses.")


if __name__ == "__main__":
    main()
