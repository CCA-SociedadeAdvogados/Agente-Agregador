from __future__ import annotations

import json
from pathlib import Path
from typing import List, Optional
from cachetools import TTLCache

from .settings import settings
from .supabase_client import get_supabase
from .schemas import PlaybookClause

_cache = TTLCache(maxsize=8, ttl=300)  # 5 min


def _load_seed() -> List[PlaybookClause]:
    seed_path = Path(settings.playbook_seed_path)
    if not seed_path.is_file():
        # fallback to repo root
        seed_path = Path(__file__).resolve().parent.parent / settings.playbook_seed_path

    data = json.loads(seed_path.read_text(encoding="utf-8"))
    clauses = []
    for row in data:
        clauses.append(PlaybookClause(
            id=row.get("id"),
            contract_family=row.get("contract_family"),
            clause_name=row.get("clause_name"),
            importance=row.get("importance"),
            company_position=row.get("company_position"),
            standard_clause=row.get("standard_clause"),
            fallback_clause=row.get("fallback_clause"),
            negotiation_points=row.get("negotiation_points"),
            redflags=row.get("redflags"),
            high_risk_clause=row.get("high_risk_clause"),
            base_clause=row.get("base_clause"),
        ))
    return clauses


def get_playbook(contract_family: Optional[str] = None) -> List[PlaybookClause]:
    key = contract_family or "__all__"
    if key in _cache:
        return _cache[key]

    clauses: List[PlaybookClause] = []
    try:
        sb = get_supabase()
        q = sb.table("playbook_clauses").select("*")
        if contract_family:
            q = q.eq("contract_family", contract_family)
        res = q.execute()
        rows = res.data if hasattr(res, "data") else res.get("data", [])
        for r in rows:
            clauses.append(PlaybookClause(
                id=str(r.get("id")),
                contract_family=r.get("contract_family"),
                clause_name=r.get("clause_name"),
                importance=r.get("importance"),
                company_position=r.get("company_position"),
                standard_clause=r.get("standard_clause"),
                fallback_clause=r.get("fallback_clause"),
                negotiation_points=r.get("negotiation_points"),
                redflags=r.get("redflags"),
                high_risk_clause=r.get("high_risk_clause"),
                base_clause=r.get("base_clause"),
            ))
    except Exception:
        clauses = []

    if not clauses:
        clauses = _load_seed()
        if contract_family:
            clauses = [c for c in clauses if c.contract_family == contract_family]

    _cache[key] = clauses
    return clauses
