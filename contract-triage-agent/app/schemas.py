from __future__ import annotations

from pydantic import BaseModel, Field
from typing import List, Literal, Optional, Dict, Any


ContractFamily = Literal[
    "prestacao_servicos",
    "outsourcing",
    "licenciamento_on_prem",
    "licenciamento_saas",
    "resellers",
    "other",
]


TriageMode = Literal["quick", "critical", "full"]


class TriageRequest(BaseModel):
    contract_text: str = Field(..., description="Texto completo do contrato em plain-text (UTF-8).")
    contract_family: Optional[ContractFamily] = Field(
        None,
        description="Se omitido, o sistema tenta detetar automaticamente.",
    )
    contains_ai: Optional[bool] = Field(
        None,
        description="Se omitido, o sistema tenta detetar automaticamente.",
    )
    mode: TriageMode = Field("critical", description="Nível de profundidade.")
    language: str = Field("pt-PT", description="Idioma preferencial do relatório.")


class PlaybookClause(BaseModel):
    id: str
    contract_family: str
    clause_name: str
    importance: Optional[str] = None
    company_position: Optional[str] = None
    standard_clause: Optional[str] = None
    fallback_clause: Optional[str] = None
    negotiation_points: Optional[str] = None
    redflags: Optional[str] = None
    # AI-only
    high_risk_clause: Optional[str] = None
    base_clause: Optional[str] = None


class Finding(BaseModel):
    clause_id: Optional[str] = None
    clause_name: str
    status: Literal["OK", "FALLBACK_OK", "MISSING", "MISALIGNED", "REDFLAG", "UNCLEAR"]
    risk_level: int = Field(..., ge=1, le=5)
    excerpt: Optional[str] = None
    recommendation: str
    rationale: str


class TriageSummary(BaseModel):
    headline_risk: Literal["baixo", "medio", "alto", "critico"]
    top_issues: List[str]
    quick_wins: List[str]
    escalation_needed: bool
    missing_critical_clauses: List[str] = []


class TriageResponse(BaseModel):
    run_id: str
    detected_contract_family: ContractFamily
    contains_ai: bool
    mode: TriageMode
    summary: TriageSummary
    findings: List[Finding]


class AgentCallRequest(BaseModel):
    task: str
    payload: Dict[str, Any] = Field(default_factory=dict)


class AgentCallResponse(BaseModel):
    task: str
    result: Dict[str, Any]
