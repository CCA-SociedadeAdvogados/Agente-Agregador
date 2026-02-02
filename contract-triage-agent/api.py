"""
Contract Triage API - API REST para o Agente de Triagem Contratual
FastAPI backend preparado para deployment no Render com integração Supabase.
"""

from fastapi import FastAPI, HTTPException, UploadFile, File, BackgroundTasks, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
import json
import os
import uuid
from datetime import datetime
import asyncio
from contextlib import asynccontextmanager

# Importar o agente de triagem
from triage_agent import ContractTriageAgent, analyze_contract

# Configuração de ambiente
PLAYBOOK_PATH = os.getenv('PLAYBOOK_PATH', '/home/claude/contract-triage-agent/playbook_data.json')
SUPABASE_URL = os.getenv('SUPABASE_URL', '')
SUPABASE_KEY = os.getenv('SUPABASE_KEY', '')

# Cliente Supabase (opcional)
supabase_client = None

try:
    if SUPABASE_URL and SUPABASE_KEY:
        from supabase import create_client, Client
        supabase_client = create_client(SUPABASE_URL, SUPABASE_KEY)
except ImportError:
    print("Supabase client não disponível. Funcionando em modo local.")


# Instância global do agente
triage_agent = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Gerencia o ciclo de vida da aplicação."""
    global triage_agent
    # Startup
    print("Inicializando Contract Triage Agent...")
    triage_agent = ContractTriageAgent(PLAYBOOK_PATH)
    print(f"Agente carregado com {len(triage_agent.kb.clausulas)} cláusulas do playbook.")
    yield
    # Shutdown
    print("Encerrando Contract Triage Agent...")


# Criar aplicação FastAPI
app = FastAPI(
    title="Contract Triage Agent API",
    description="""
    API de Triagem Contratual baseada no Playbook da BAE.
    
    Funcionalidades:
    - Análise automática de contratos
    - Identificação de red flags
    - Comparação com posições negociais da BAE
    - Recomendações de negociação
    - Integração com Supabase para persistência
    """,
    version="1.0.0",
    lifespan=lifespan
)

# Configurar CORS para Lovable
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://localhost:5173",
        "https://*.lovable.dev",
        "https://*.lovable.app",
        "*"  # Em produção, limitar a domínios específicos
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============== Modelos Pydantic ==============

class ContractAnalysisRequest(BaseModel):
    """Request para análise de contrato."""
    contract_text: str = Field(..., min_length=100, description="Texto completo do contrato")
    contract_name: Optional[str] = Field("Contrato", description="Nome identificador do contrato")
    contract_type_hint: Optional[str] = Field(None, description="Dica sobre o tipo de contrato")
    save_to_db: Optional[bool] = Field(True, description="Salvar resultado no Supabase")


class ClauseAnalysisRequest(BaseModel):
    """Request para análise de cláusula específica."""
    clause_text: str = Field(..., min_length=20, description="Texto da cláusula")
    clause_title: str = Field(..., description="Título/nome da cláusula")
    contract_type: Optional[str] = Field(None, description="Tipo de contrato")


class PlaybookSearchRequest(BaseModel):
    """Request para busca no playbook."""
    query: str = Field(..., min_length=3, description="Termo de busca")
    contract_type: Optional[str] = Field(None, description="Filtrar por tipo de contrato")
    include_red_flags: Optional[bool] = Field(True, description="Incluir red flags")


class AnalysisResponse(BaseModel):
    """Response padrão para análises."""
    success: bool
    analysis_id: str
    timestamp: str
    data: Dict[str, Any]
    message: Optional[str] = None


class HealthResponse(BaseModel):
    """Response para health check."""
    status: str
    version: str
    playbook_loaded: bool
    clauses_count: int
    supabase_connected: bool


# ============== Endpoints ==============

@app.get("/", response_model=Dict)
async def root():
    """Endpoint raiz com informações da API."""
    return {
        "name": "Contract Triage Agent API",
        "version": "1.0.0",
        "status": "running",
        "endpoints": {
            "health": "/health",
            "analyze_contract": "/api/v1/analyze",
            "analyze_clause": "/api/v1/analyze/clause",
            "search_playbook": "/api/v1/playbook/search",
            "get_contract_types": "/api/v1/playbook/types",
            "get_red_flags": "/api/v1/playbook/red-flags"
        }
    }


@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Verifica saúde do serviço."""
    return HealthResponse(
        status="healthy",
        version="1.0.0",
        playbook_loaded=triage_agent is not None,
        clauses_count=len(triage_agent.kb.clausulas) if triage_agent else 0,
        supabase_connected=supabase_client is not None
    )


@app.post("/api/v1/analyze", response_model=AnalysisResponse)
async def analyze_contract_endpoint(
    request: ContractAnalysisRequest,
    background_tasks: BackgroundTasks
):
    """
    Analisa um contrato completo.
    
    Recebe o texto do contrato e retorna:
    - Score de conformidade global
    - Nível de risco
    - Análise de cada cláusula identificada
    - Red flags encontrados
    - Recomendações
    """
    if not triage_agent:
        raise HTTPException(status_code=503, detail="Agente não inicializado")
    
    try:
        # Executar triagem
        report = triage_agent.triage_contract(
            request.contract_text,
            request.contract_name
        )
        
        # Converter para dict
        report_dict = {
            "id_analise": report.id_analise,
            "data_analise": report.data_analise,
            "tipo_contrato": report.tipo_contrato,
            "resumo_executivo": report.resumo_executivo,
            "score_global": report.score_global,
            "nivel_risco_global": report.nivel_risco_global,
            "total_clausulas_analisadas": report.total_clausulas_analisadas,
            "clausulas_criticas": report.clausulas_criticas,
            "clausulas_alto_risco": report.clausulas_alto_risco,
            "clausulas_conformes": report.clausulas_conformes,
            "analises_clausulas": report.analises_clausulas,
            "red_flags_prioritarios": report.red_flags_prioritarios,
            "recomendacoes_globais": report.recomendacoes_globais,
            "proximos_passos": report.proximos_passos
        }
        
        # Salvar no Supabase em background (se disponível)
        if request.save_to_db and supabase_client:
            background_tasks.add_task(save_analysis_to_supabase, report_dict)
        
        return AnalysisResponse(
            success=True,
            analysis_id=report.id_analise,
            timestamp=report.data_analise,
            data=report_dict,
            message=f"Análise concluída: {report.nivel_risco_global.upper()}"
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro na análise: {str(e)}")


@app.post("/api/v1/analyze/clause")
async def analyze_single_clause(request: ClauseAnalysisRequest):
    """
    Analisa uma cláusula específica.
    
    Útil para análise incremental ou verificação de cláusulas individuais.
    """
    if not triage_agent:
        raise HTTPException(status_code=503, detail="Agente não inicializado")
    
    try:
        analysis = triage_agent.analyze_clause(
            request.clause_text,
            request.clause_title,
            request.contract_type
        )
        
        return {
            "success": True,
            "analysis": {
                "clausula_identificada": analysis.clausula_identificada,
                "clausula_playbook_ref": analysis.clausula_playbook_ref,
                "nivel_risco": analysis.nivel_risco,
                "score_conformidade": analysis.score_conformidade,
                "red_flags_encontrados": analysis.red_flags_encontrados,
                "desvios_posicao_bae": analysis.desvios_posicao_bae,
                "recomendacoes": analysis.recomendacoes,
                "fallback_sugerido": analysis.fallback_sugerido,
                "pontos_negociacao": analysis.pontos_negociacao
            }
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro na análise: {str(e)}")


@app.post("/api/v1/analyze/file")
async def analyze_contract_file(file: UploadFile = File(...)):
    """
    Analisa um contrato a partir de ficheiro uploadado.
    
    Suporta: .txt, .pdf (texto extraído), .docx
    """
    if not triage_agent:
        raise HTTPException(status_code=503, detail="Agente não inicializado")
    
    # Verificar extensão
    allowed_extensions = ['.txt', '.pdf', '.docx']
    file_ext = os.path.splitext(file.filename)[1].lower()
    
    if file_ext not in allowed_extensions:
        raise HTTPException(
            status_code=400, 
            detail=f"Formato não suportado. Use: {', '.join(allowed_extensions)}"
        )
    
    try:
        content = await file.read()
        
        # Extrair texto baseado no tipo
        if file_ext == '.txt':
            text = content.decode('utf-8')
        elif file_ext == '.pdf':
            # Requer PyPDF2 ou similar
            try:
                import PyPDF2
                import io
                pdf_reader = PyPDF2.PdfReader(io.BytesIO(content))
                text = "\n".join(page.extract_text() for page in pdf_reader.pages)
            except ImportError:
                raise HTTPException(
                    status_code=501, 
                    detail="Extração de PDF não disponível. Instale PyPDF2."
                )
        elif file_ext == '.docx':
            # Requer python-docx
            try:
                from docx import Document
                import io
                doc = Document(io.BytesIO(content))
                text = "\n".join(para.text for para in doc.paragraphs)
            except ImportError:
                raise HTTPException(
                    status_code=501, 
                    detail="Extração de DOCX não disponível. Instale python-docx."
                )
        
        # Analisar
        report = triage_agent.triage_contract(text, file.filename)
        
        return AnalysisResponse(
            success=True,
            analysis_id=report.id_analise,
            timestamp=report.data_analise,
            data={
                "filename": file.filename,
                "resumo_executivo": report.resumo_executivo,
                "score_global": report.score_global,
                "nivel_risco_global": report.nivel_risco_global,
                "total_clausulas": report.total_clausulas_analisadas,
                "clausulas_criticas": report.clausulas_criticas,
                "red_flags_prioritarios": report.red_flags_prioritarios[:5],
                "recomendacoes_globais": report.recomendacoes_globais
            }
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro no processamento: {str(e)}")


@app.get("/api/v1/playbook/types")
async def get_contract_types():
    """Retorna tipos de contrato disponíveis no playbook."""
    if not triage_agent:
        raise HTTPException(status_code=503, detail="Agente não inicializado")
    
    types_info = {}
    for contract_type in triage_agent.kb.clausulas_por_tipo.keys():
        clauses = triage_agent.kb.get_clauses_by_type(contract_type)
        types_info[contract_type] = {
            "nome": contract_type.replace('_', ' ').title(),
            "total_clausulas": len(clauses),
            "clausulas": [c['nome'] for c in clauses]
        }
    
    return {
        "success": True,
        "tipos_contrato": types_info
    }


@app.get("/api/v1/playbook/clauses/{contract_type}")
async def get_clauses_by_type(contract_type: str):
    """Retorna cláusulas de um tipo de contrato específico."""
    if not triage_agent:
        raise HTTPException(status_code=503, detail="Agente não inicializado")
    
    clauses = triage_agent.kb.get_clauses_by_type(contract_type)
    
    if not clauses:
        raise HTTPException(status_code=404, detail=f"Tipo de contrato não encontrado: {contract_type}")
    
    return {
        "success": True,
        "contract_type": contract_type,
        "total": len(clauses),
        "clauses": [
            {
                "id": c['id'],
                "nome": c['nome'],
                "importancia": c.get('importancia', '')[:200] if c.get('importancia') else None,
                "tem_red_flags": bool(c.get('red_flags_lista'))
            }
            for c in clauses
        ]
    }


@app.get("/api/v1/playbook/clause/{clause_id}")
async def get_clause_detail(clause_id: str):
    """Retorna detalhes completos de uma cláusula específica."""
    if not triage_agent:
        raise HTTPException(status_code=503, detail="Agente não inicializado")
    
    for clause in triage_agent.kb.clausulas:
        if clause['id'] == clause_id:
            return {
                "success": True,
                "clause": clause
            }
    
    raise HTTPException(status_code=404, detail=f"Cláusula não encontrada: {clause_id}")


@app.post("/api/v1/playbook/search")
async def search_playbook(request: PlaybookSearchRequest):
    """
    Pesquisa no playbook por termos ou conceitos.
    
    Útil para encontrar cláusulas relevantes ou posições da BAE sobre temas específicos.
    """
    if not triage_agent:
        raise HTTPException(status_code=503, detail="Agente não inicializado")
    
    query_lower = request.query.lower()
    results = []
    
    for clause in triage_agent.kb.clausulas:
        # Filtrar por tipo se especificado
        if request.contract_type and request.contract_type not in clause['id']:
            continue
        
        # Pesquisar em vários campos
        searchable_text = " ".join([
            clause.get('nome', ''),
            clause.get('importancia', '') or '',
            clause.get('posicao_empresa', '') or '',
            clause.get('clausula_padrao', '') or ''
        ]).lower()
        
        if query_lower in searchable_text:
            result = {
                "id": clause['id'],
                "nome": clause['nome'],
                "tipo_contrato": clause['tipo_contrato'],
                "importancia": clause.get('importancia', '')[:300] if clause.get('importancia') else None,
                "posicao_bae_resumo": clause.get('posicao_empresa', '')[:300] if clause.get('posicao_empresa') else None
            }
            
            if request.include_red_flags:
                result["red_flags"] = clause.get('red_flags_lista', [])[:5]
            
            results.append(result)
    
    return {
        "success": True,
        "query": request.query,
        "total_results": len(results),
        "results": results[:20]  # Limitar a 20 resultados
    }


@app.get("/api/v1/playbook/red-flags")
async def get_all_red_flags():
    """Retorna lista de todos os red flags do playbook."""
    if not triage_agent:
        raise HTTPException(status_code=503, detail="Agente não inicializado")
    
    return {
        "success": True,
        "total": len(triage_agent.kb.red_flags_globais),
        "red_flags": triage_agent.kb.red_flags_globais
    }


@app.get("/api/v1/history")
async def get_analysis_history(limit: int = 10):
    """Retorna histórico de análises realizadas (sessão atual)."""
    if not triage_agent:
        raise HTTPException(status_code=503, detail="Agente não inicializado")
    
    history = triage_agent.analysis_history[-limit:]
    
    return {
        "success": True,
        "total": len(triage_agent.analysis_history),
        "returned": len(history),
        "analyses": [
            {
                "id": h['id_analise'],
                "data": h['data_analise'],
                "tipo": h['tipo_contrato'],
                "score": h['score_global'],
                "risco": h['nivel_risco_global']
            }
            for h in history
        ]
    }


# ============== Funções Auxiliares ==============

async def save_analysis_to_supabase(analysis_data: Dict):
    """Salva análise no Supabase."""
    if not supabase_client:
        return
    
    try:
        # Inserir na tabela de análises
        supabase_client.table('contract_analyses').insert({
            'analysis_id': analysis_data['id_analise'],
            'contract_type': analysis_data['tipo_contrato'],
            'score_global': analysis_data['score_global'],
            'risk_level': analysis_data['nivel_risco_global'],
            'total_clauses': analysis_data['total_clausulas_analisadas'],
            'critical_clauses': analysis_data['clausulas_criticas'],
            'high_risk_clauses': analysis_data['clausulas_alto_risco'],
            'compliant_clauses': analysis_data['clausulas_conformes'],
            'red_flags': analysis_data['red_flags_prioritarios'],
            'recommendations': analysis_data['recomendacoes_globais'],
            'full_report': analysis_data,
            'created_at': datetime.utcnow().isoformat()
        }).execute()
        
        print(f"Análise {analysis_data['id_analise']} salva no Supabase")
        
    except Exception as e:
        print(f"Erro ao salvar no Supabase: {e}")


# ============== Entry Point ==============

if __name__ == "__main__":
    import uvicorn
    
    port = int(os.getenv("PORT", 8000))
    host = os.getenv("HOST", "0.0.0.0")
    
    uvicorn.run(
        "api:app",
        host=host,
        port=port,
        reload=True
    )
