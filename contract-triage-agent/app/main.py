from __future__ import annotations

from fastapi import Depends, FastAPI, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from typing import Optional

from .settings import settings
from .security import authenticate
from .schemas import (
    TriageRequest, TriageResponse, AgentCallRequest, AgentCallResponse,
    ContractFamily
)
from .playbook_loader import get_playbook
from .triage_pipeline import run_triage
from .utils.text_extract import extract_text_from_upload


app = FastAPI(title="Contract Triage Agent", version="0.1.0")

# CORS
if settings.cors_allow_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_allow_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )


@app.get("/health")
async def health():
    return {"ok": True, "env": settings.environment}


@app.get("/v1/playbook")
async def playbook(
    contract_family: Optional[str] = None,
    auth=Depends(authenticate),
):
    clauses = get_playbook(contract_family)
    return {"count": len(clauses), "clauses": [c.model_dump() for c in clauses]}


@app.post("/v1/triage", response_model=TriageResponse)
async def triage(
    req: TriageRequest,
    auth=Depends(authenticate),
):
    user_id, _mode = auth
    run_id, detected_family, detected_ai, out = run_triage(
        contract_text=req.contract_text,
        contract_family=req.contract_family,
        contains_ai=req.contains_ai,
        mode=req.mode,
        language=req.language,
        user_id=user_id,
    )
    # Make sure clause_id is present in each finding (coming from LLM)
    findings = []
    for f in out.findings:
        findings.append(f)
    return TriageResponse(
        run_id=run_id,
        detected_contract_family=detected_family,
        contains_ai=detected_ai,
        mode=req.mode,
        summary=out.summary,
        findings=findings,
    )


@app.post("/v1/triage/file", response_model=TriageResponse)
async def triage_file(
    file: UploadFile = File(...),
    contract_family: Optional[str] = Form(None),
    contains_ai: Optional[bool] = Form(None),
    mode: str = Form("critical"),
    language: str = Form("pt-PT"),
    auth=Depends(authenticate),
):
    user_id, _mode = auth
    text = await extract_text_from_upload(file)

    run_id, detected_family, detected_ai, out = run_triage(
        contract_text=text,
        contract_family=contract_family if contract_family else None,
        contains_ai=contains_ai,
        mode=mode,  # type: ignore
        language=language,
        user_id=user_id,
    )
    return TriageResponse(
        run_id=run_id,
        detected_contract_family=detected_family,
        contains_ai=detected_ai,
        mode=mode,  # type: ignore
        summary=out.summary,
        findings=out.findings,
    )


@app.post("/v1/agent/call", response_model=AgentCallResponse)
async def agent_call(
    req: AgentCallRequest,
    auth=Depends(authenticate),
):
    """Orquestrador/Agregador (extensível)."""
    user_id, _ = auth

    if req.task == "contract_triage":
        payload = req.payload
        contract_text = payload.get("contract_text", "")
        mode = payload.get("mode", "critical")
        contract_family = payload.get("contract_family")
        contains_ai = payload.get("contains_ai")
        language = payload.get("language", "pt-PT")

        run_id, detected_family, detected_ai, out = run_triage(
            contract_text=contract_text,
            contract_family=contract_family,
            contains_ai=contains_ai,
            mode=mode,
            language=language,
            user_id=user_id,
        )
        return AgentCallResponse(
            task=req.task,
            result={
                "run_id": run_id,
                "detected_contract_family": detected_family,
                "contains_ai": detected_ai,
                "summary": out.summary.model_dump(),
                "findings": [f.model_dump() for f in out.findings],
            },
        )

    # placeholder for future technical agents
    return AgentCallResponse(task=req.task, result={"error": "Unknown task"})
