from __future__ import annotations

import hashlib
import math
import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from openai import OpenAI
from pydantic import BaseModel, Field
from uuid import uuid4

from .settings import settings
from .schemas import ContractFamily, TriageMode, PlaybookClause, Finding, TriageSummary
from .playbook_loader import get_playbook
from .supabase_client import get_supabase


client = OpenAI(api_key=settings.openai_api_key)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def detect_ai_fast(text: str) -> bool:
    pat = r"\b(intelig[eê]ncia\s+artificial|machine\s+learning|modelo\s+generativ|genai|llm|deep\s+learning|ai\s+act)\b"
    return re.search(pat, text, flags=re.IGNORECASE) is not None


class _ContractTypeOut(BaseModel):
    contract_family: ContractFamily
    confidence: float = Field(..., ge=0, le=1)
    rationale: str


def detect_contract_family_llm(text: str) -> Tuple[ContractFamily, float, str]:
    # Keep prompt compact: only first N chars
    sample = text[:25_000]

    resp = client.responses.parse(
        model=settings.openai_model,
        input=[
            {"role": "system", "content": (
                "Classifica o contrato numa tipologia. "
                "Escolhe exatamente uma das opções: "
                "prestacao_servicos, outsourcing, licenciamento_saas, licenciamento_on_prem, resellers, other. "
                "Devolve um objeto estruturado."
            )},
            {"role": "user", "content": sample},
        ],
        text_format=_ContractTypeOut,
    )
    out: _ContractTypeOut = resp.output_parsed
    return out.contract_family, out.confidence, out.rationale


def _importance_score(importance_text: Optional[str]) -> int:
    if not importance_text:
        return 2
    t = importance_text.lower()
    high_words = ["essencial", "fundamental", "crítica", "critica", "indispens", "linha vermelha", "redflag", "não devem ser aceites"]
    if any(w in t for w in high_words):
        return 5
    med_words = ["estrutural", "relevante", "importante"]
    if any(w in t for w in med_words):
        return 4
    return 3


def _select_clauses(clauses: List[PlaybookClause], mode: TriageMode) -> List[PlaybookClause]:
    if mode == "full":
        return clauses

    # Sort by importance heuristic (desc), then by clause_name
    ranked = sorted(clauses, key=lambda c: (_importance_score(c.importance), c.clause_name), reverse=True)

    if mode == "critical":
        return ranked[: min(len(ranked), settings.max_clauses_per_request)]
    # quick
    return ranked[: min(len(ranked), 12)]


def _chunk_text(text: str, max_chars: int = 2400, overlap: int = 250) -> List[str]:
    text = text.strip()
    if not text:
        return []
    chunks = []
    i = 0
    while i < len(text):
        chunk = text[i:i+max_chars]
        chunks.append(chunk)
        i += max_chars - overlap
    return chunks


def _cos_sim(a: List[float], b: List[float]) -> float:
    # cosine similarity
    dot = 0.0
    na = 0.0
    nb = 0.0
    for x, y in zip(a, b):
        dot += x * y
        na += x * x
        nb += y * y
    if na == 0 or nb == 0:
        return 0.0
    return dot / (math.sqrt(na) * math.sqrt(nb))


def _embed_texts(texts: List[str]) -> List[List[float]]:
    if not texts:
        return []
    emb = client.embeddings.create(model=settings.openai_embedding_model, input=texts)
    return [d.embedding for d in emb.data]


def _build_clause_query(c: PlaybookClause) -> str:
    parts = [c.clause_name]
    if c.standard_clause:
        parts.append(c.standard_clause[:800])
    if c.redflags:
        parts.append("REDFLAG: " + c.redflags[:500])
    if c.base_clause:
        parts.append(c.base_clause[:800])
    if c.high_risk_clause:
        parts.append("ALTO RISCO: " + c.high_risk_clause[:800])
    return "\n".join([p for p in parts if p])


def _retrieve_evidence(contract_text: str, clauses: List[PlaybookClause], top_k: int = 3) -> Dict[str, List[str]]:
    chunks = _chunk_text(contract_text)
    if not chunks:
        return {c.id: [] for c in clauses}

    chunk_embs = _embed_texts(chunks)
    clause_queries = [_build_clause_query(c) for c in clauses]
    clause_embs = _embed_texts(clause_queries)

    out: Dict[str, List[str]] = {}
    for c, ce in zip(clauses, clause_embs):
        sims = [(_cos_sim(ce, te), idx) for idx, te in enumerate(chunk_embs)]
        sims.sort(reverse=True, key=lambda x: x[0])
        picked = []
        for sim, idx in sims[:top_k]:
            if sim <= 0:
                continue
            picked.append(chunks[idx])
        out[c.id] = picked
    return out


class _LLMOutput(BaseModel):
    summary: TriageSummary
    findings: List[Finding]


def _analyze_with_llm(
    contract_family: ContractFamily,
    contains_ai: bool,
    mode: TriageMode,
    clauses: List[PlaybookClause],
    evidence: Dict[str, List[str]],
    language: str = "pt-PT",
) -> _LLMOutput:
    # Build prompt payload (avoid huge tokens)
    clause_payload = []
    for c in clauses:
        clause_payload.append({
            "clause_id": c.id,
            "clause_name": c.clause_name,
            "standard_clause": c.standard_clause or c.base_clause,
            "fallback_clause": c.fallback_clause,
            "redflags": c.redflags,
            "notes_company_position": c.company_position,
            "evidence": evidence.get(c.id, [])[:3],
        })

    system = (
        "És um agente jurídico interno que faz TRIAGEM de contratos de tecnologia/serviços. "
        "Segue o Playbook: a 'Cláusula padrão' é o objetivo, 'Fall-back' é aceitável, "
        "e qualquer termo na coluna REDFLAG deve ser sinalizado como 'REDFLAG' e escalado. "
        "Responde em português (pt-PT). "
        "NÃO dês aconselhamento jurídico externo; produz um relatório de triagem e pontos de negociação. "
        "Baseia-te apenas nas evidências fornecidas; se estiver insuficiente, marca como UNCLEAR e pede o trecho que falta."
    )

    user = {
        "contract_family": contract_family,
        "contains_ai": contains_ai,
        "mode": mode,
        "clauses": clause_payload,
        "output_requirements": {
            "risk_level_scale": "1=baixo, 5=crítico",
            "status_enum": ["OK","FALLBACK_OK","MISSING","MISALIGNED","REDFLAG","UNCLEAR"],
            "excerpt_policy": "Inclui sempre um excerto curto do contrato (até ~800 caracteres) quando houver evidência; caso contrário, null.",
        }
    }

    resp = client.responses.parse(
        model=settings.openai_model,
        input=[
            {"role": "system", "content": system},
            {"role": "user", "content": json_dumps(user)},
        ],
        text_format=_LLMOutput,
    )
    return resp.output_parsed


def json_dumps(obj) -> str:
    import json
    return json.dumps(obj, ensure_ascii=False, indent=2)


def run_triage(
    contract_text: str,
    contract_family: Optional[ContractFamily],
    contains_ai: Optional[bool],
    mode: TriageMode,
    language: str,
    user_id: Optional[str],
) -> Tuple[str, ContractFamily, bool, _LLMOutput]:
    if len(contract_text) > settings.max_contract_chars:
        contract_text = contract_text[: settings.max_contract_chars]

    # Auto-detect type if needed
    detected_family: ContractFamily
    if contract_family:
        detected_family = contract_family
    else:
        detected_family, conf, rationale = detect_contract_family_llm(contract_text)

    # AI detection
    detected_ai = contains_ai if contains_ai is not None else detect_ai_fast(contract_text)

    # Pull playbook clauses for family (+ AI)
    clauses = get_playbook(detected_family)
    if detected_ai:
        clauses += get_playbook("ai")

    clauses = _select_clauses(clauses, mode)

    # Evidence retrieval
    evidence = _retrieve_evidence(contract_text, clauses, top_k=3)

    # Analyze
    llm_out = _analyze_with_llm(
        contract_family=detected_family,
        contains_ai=detected_ai,
        mode=mode,
        clauses=clauses,
        evidence=evidence,
        language=language,
    )

    # Persist
    run_id = str(uuid4())
    try:
        sb = get_supabase()
        contract_hash = sha256_text(contract_text)
        sb.table("triage_runs").insert({
            "id": run_id,
            "user_id": user_id,
            "contract_family": detected_family,
            "contains_ai": detected_ai,
            "mode": mode,
            "contract_sha256": contract_hash,
            "meta": {"language": language},
            "summary": llm_out.summary.model_dump(),
            "contract_text": contract_text if settings.store_contract_text else None,
        }).execute()

        findings_rows = []
        for f in llm_out.findings:
            findings_rows.append({
                "triage_run_id": run_id,
                "clause_id": f.clause_id,
                "clause_name": f.clause_name,
                "status": f.status,
                "risk_level": f.risk_level,
                "excerpt": f.excerpt,
                "recommendation": f.recommendation,
                "rationale": f.rationale,
            })
        if findings_rows:
            sb.table("triage_findings").insert(findings_rows).execute()
    except Exception:
        # Don't fail the request just because DB is misconfigured
        pass

    return run_id, detected_family, detected_ai, llm_out
