"""
Contract Triage Agent - Agente de IA para triagem contratual
Este módulo implementa o agente agregador que analisa contratos usando o playbook da BAE.
Preparado para integração com Lovable, Render e Supabase.
"""

import json
import re
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
from enum import Enum
from datetime import datetime


class RiskLevel(Enum):
    """Níveis de risco para classificação de cláusulas."""
    CRITICO = "crítico"      # Red flag - posição inaceitável
    ALTO = "alto"            # Necessita negociação urgente
    MEDIO = "médio"          # Requer atenção/ajustes
    BAIXO = "baixo"          # Aceitável com pequenos ajustes
    CONFORME = "conforme"    # Alinhado com posição BAE


class ContractType(Enum):
    """Tipos de contrato suportados."""
    PRESTACAO_SERVICOS = "prestacao_servicos"
    OUTSOURCING = "outsourcing"
    LICENCIAMENTO_ONPREM = "licenciamento_onprem"
    SAAS = "saas"
    RESELLERS = "resellers"
    AI = "ai"
    MISTO = "misto"
    DESCONHECIDO = "desconhecido"


@dataclass
class ClauseAnalysis:
    """Resultado da análise de uma cláusula específica."""
    clausula_identificada: str
    clausula_playbook_ref: Optional[str]
    texto_original: str
    nivel_risco: str
    red_flags_encontrados: List[str]
    desvios_posicao_bae: List[str]
    recomendacoes: List[str]
    fallback_sugerido: Optional[str]
    pontos_negociacao: List[str]
    score_conformidade: float  # 0-100


@dataclass
class ContractTriageReport:
    """Relatório completo de triagem contratual."""
    id_analise: str
    data_analise: str
    tipo_contrato: str
    resumo_executivo: str
    score_global: float
    nivel_risco_global: str
    total_clausulas_analisadas: int
    clausulas_criticas: int
    clausulas_alto_risco: int
    clausulas_conformes: int
    analises_clausulas: List[Dict]
    red_flags_prioritarios: List[str]
    recomendacoes_globais: List[str]
    proximos_passos: List[str]


class PlaybookKnowledgeBase:
    """Base de conhecimento do playbook contratual."""
    
    def __init__(self, playbook_path: str):
        """Carrega o playbook processado."""
        with open(playbook_path, 'r', encoding='utf-8') as f:
            self.playbook = json.load(f)
        
        self.clausulas = self.playbook['todas_clausulas']
        self.clausulas_por_tipo = self.playbook['clausulas_por_tipo']
        self.red_flags_globais = self.playbook['red_flags_globais']
        self.keywords = self.playbook['keywords_por_clausula']
        
        # Criar índice invertido de keywords
        self._build_keyword_index()
    
    def _build_keyword_index(self):
        """Constrói índice invertido de keywords para busca rápida."""
        self.keyword_index = {}
        for clause_id, kws in self.keywords.items():
            for kw in kws:
                if kw not in self.keyword_index:
                    self.keyword_index[kw] = []
                self.keyword_index[kw].append(clause_id)
    
    def find_matching_clause(self, text: str, contract_type: str = None) -> Optional[Dict]:
        """Encontra a cláusula do playbook que melhor corresponde ao texto."""
        text_lower = text.lower()
        
        # Contar matches de keywords
        scores = {}
        for kw, clause_ids in self.keyword_index.items():
            if kw in text_lower:
                for cid in clause_ids:
                    scores[cid] = scores.get(cid, 0) + 1
        
        if not scores:
            return None
        
        # Filtrar por tipo de contrato se especificado
        if contract_type:
            scores = {k: v for k, v in scores.items() if contract_type in k}
        
        if not scores:
            return None
        
        # Retornar cláusula com maior score
        best_match = max(scores, key=scores.get)
        for clause in self.clausulas:
            if clause['id'] == best_match:
                return clause
        
        return None
    
    def get_clause_by_name(self, name: str) -> Optional[Dict]:
        """Busca cláusula por nome (busca fuzzy)."""
        name_lower = name.lower()
        for clause in self.clausulas:
            if name_lower in clause.get('nome', '').lower():
                return clause
        return None
    
    def get_clauses_by_type(self, contract_type: str) -> List[Dict]:
        """Retorna todas as cláusulas de um tipo de contrato."""
        return self.clausulas_por_tipo.get(contract_type, [])
    
    def get_red_flags_for_clause(self, clause_id: str) -> List[str]:
        """Retorna red flags específicos de uma cláusula."""
        for clause in self.clausulas:
            if clause['id'] == clause_id:
                return clause.get('red_flags_lista', [])
        return []


class ContractTriageAgent:
    """
    Agente de triagem contratual.
    Analisa contratos e identifica desvios, red flags e recomendações.
    """
    
    def __init__(self, playbook_path: str):
        """Inicializa o agente com a base de conhecimento."""
        self.kb = PlaybookKnowledgeBase(playbook_path)
        self.analysis_history = []
    
    def detect_contract_type(self, contract_text: str) -> ContractType:
        """Detecta o tipo de contrato baseado no conteúdo."""
        text_lower = contract_text.lower()
        
        type_indicators = {
            ContractType.SAAS: [
                'software as a service', 'saas', 'cloud', 'subscrição',
                'subscription', 'plataforma online', 'acesso remoto'
            ],
            ContractType.LICENCIAMENTO_ONPREM: [
                'licenciamento', 'on-premises', 'on premises', 'instalação local',
                'licença perpétua', 'licença de software'
            ],
            ContractType.OUTSOURCING: [
                'outsourcing', 'externalização', 'gestão de serviços',
                'managed services', 'operação continuada'
            ],
            ContractType.RESELLERS: [
                'reseller', 'revendedor', 'distribuidor', 'parceiro comercial',
                'revenda'
            ],
            ContractType.AI: [
                'inteligência artificial', 'machine learning', 'algoritmo',
                'modelo de ia', 'ai act', 'sistema de ia'
            ],
            ContractType.PRESTACAO_SERVICOS: [
                'prestação de serviços', 'consultoria', 'desenvolvimento',
                'implementação', 'projeto'
            ]
        }
        
        scores = {}
        for ctype, indicators in type_indicators.items():
            score = sum(1 for ind in indicators if ind in text_lower)
            if score > 0:
                scores[ctype] = score
        
        if not scores:
            return ContractType.DESCONHECIDO
        
        # Se detectar múltiplos tipos com scores similares
        max_score = max(scores.values())
        top_types = [t for t, s in scores.items() if s == max_score]
        
        if len(top_types) > 1:
            return ContractType.MISTO
        
        return top_types[0]
    
    def extract_clauses_from_text(self, contract_text: str) -> List[Dict]:
        """Extrai cláusulas individuais do texto do contrato."""
        clauses = []
        
        # Padrões comuns de início de cláusula
        patterns = [
            r'(?:Cláusula|CLÁUSULA)\s+(?:\d+|[IVXLC]+)[ªº]?\s*[-–:.]?\s*([^\n]+)',
            r'(?:Artigo|ARTIGO)\s+(?:\d+|[IVXLC]+)[ªº]?\s*[-–:.]?\s*([^\n]+)',
            r'(\d+)\.\s+([A-Z][^\n]{10,})',
            r'([IVXLC]+)\.\s+([A-Z][^\n]{10,})'
        ]
        
        # Dividir por padrões de cláusula
        for pattern in patterns:
            matches = re.finditer(pattern, contract_text, re.MULTILINE)
            for match in matches:
                start = match.start()
                title = match.group(0).strip()
                
                # Encontrar fim da cláusula (próxima cláusula ou fim do texto)
                next_match = re.search(pattern, contract_text[match.end():])
                if next_match:
                    end = match.end() + next_match.start()
                else:
                    end = len(contract_text)
                
                content = contract_text[start:end].strip()
                
                clauses.append({
                    'titulo': title,
                    'conteudo': content,
                    'posicao_inicio': start,
                    'posicao_fim': end
                })
        
        # Remover duplicatas e ordenar
        seen_positions = set()
        unique_clauses = []
        for clause in sorted(clauses, key=lambda x: x['posicao_inicio']):
            if clause['posicao_inicio'] not in seen_positions:
                seen_positions.add(clause['posicao_inicio'])
                unique_clauses.append(clause)
        
        return unique_clauses
    
    def analyze_clause(self, clause_text: str, clause_title: str, 
                       contract_type: str) -> ClauseAnalysis:
        """Analisa uma cláusula individual contra o playbook."""
        
        # Encontrar cláusula correspondente no playbook
        playbook_clause = self.kb.find_matching_clause(
            clause_title + " " + clause_text,
            contract_type
        )
        
        if not playbook_clause:
            playbook_clause = self.kb.get_clause_by_name(clause_title)
        
        # Análise de red flags
        red_flags_found = []
        if playbook_clause:
            playbook_red_flags = playbook_clause.get('red_flags_lista', [])
            red_flags_text = playbook_clause.get('red_flags', '') or ''
            
            # Verificar cada red flag
            for rf in playbook_red_flags:
                if self._check_red_flag(clause_text, rf):
                    red_flags_found.append(rf)
        
        # Análise de desvios
        desvios = self._analyze_deviations(clause_text, playbook_clause)
        
        # Calcular score de conformidade
        score = self._calculate_conformity_score(clause_text, playbook_clause, red_flags_found)
        
        # Determinar nível de risco
        risk_level = self._determine_risk_level(score, red_flags_found)
        
        # Gerar recomendações
        recommendations = self._generate_recommendations(
            clause_text, playbook_clause, desvios, red_flags_found
        )
        
        # Pontos de negociação
        negotiation_points = []
        if playbook_clause and playbook_clause.get('pontos_negociacao'):
            negotiation_points = self._extract_points(
                playbook_clause['pontos_negociacao']
            )
        
        # Fallback sugerido
        fallback = None
        if playbook_clause and playbook_clause.get('fallback'):
            fallback = playbook_clause['fallback']
        
        return ClauseAnalysis(
            clausula_identificada=clause_title,
            clausula_playbook_ref=playbook_clause['id'] if playbook_clause else None,
            texto_original=clause_text[:500] + "..." if len(clause_text) > 500 else clause_text,
            nivel_risco=risk_level,
            red_flags_encontrados=red_flags_found,
            desvios_posicao_bae=desvios,
            recomendacoes=recommendations,
            fallback_sugerido=fallback,
            pontos_negociacao=negotiation_points,
            score_conformidade=score
        )
    
    def _check_red_flag(self, clause_text: str, red_flag: str) -> bool:
        """Verifica se um red flag específico está presente na cláusula."""
        text_lower = clause_text.lower()
        
        # Extrair palavras-chave do red flag
        rf_keywords = re.findall(r'\b\w{4,}\b', red_flag.lower())
        
        # Verificar presença de palavras-chave
        matches = sum(1 for kw in rf_keywords if kw in text_lower)
        
        # Se mais de 50% das keywords estão presentes, considerar match
        if len(rf_keywords) > 0 and matches / len(rf_keywords) > 0.5:
            return True
        
        return False
    
    def _analyze_deviations(self, clause_text: str, playbook_clause: Optional[Dict]) -> List[str]:
        """Analisa desvios da posição da BAE."""
        desvios = []
        
        if not playbook_clause:
            return ["Cláusula não encontrada no playbook - requer análise manual"]
        
        text_lower = clause_text.lower()
        
        # Verificações específicas baseadas em padrões comuns
        deviation_patterns = {
            'renovação automática sem limite': (
                r'renova(?:r|ção).*autom[áa]tic',
                "Renovação automática detectada - verificar condições de saída"
            ),
            'prazo pagamento curto': (
                r'(?:pagamento|vencimento).*(?:\d+)\s*dias',
                "Verificar prazo de pagamento (posição BAE: mínimo 30 dias)"
            ),
            'limitação responsabilidade ampla': (
                r'(?:limita(?:ção|r)|exclu(?:ir|são)).*responsabilidade',
                "Limitação de responsabilidade detectada - verificar carve-outs"
            ),
            'propriedade intelectual cedida': (
                r'(?:transfer|ced|atribu).*(?:propriedade|direitos)',
                "Cláusula de PI - verificar titularidade de obras por encomenda"
            ),
            'penalidades ausentes': (
                r'(?:sem|isento|exclu).*(?:penalidad|multa|sanç)',
                "Possível ausência de penalidades - verificar mecanismos de enforcement"
            ),
            'subcontratação livre': (
                r'subcontrat.*(?:livr|sem.*autoriz)',
                "Subcontratação sem autorização prévia - posição BAE requer aprovação"
            ),
        }
        
        for pattern_name, (pattern, message) in deviation_patterns.items():
            if re.search(pattern, text_lower):
                desvios.append(message)
        
        return desvios
    
    def _calculate_conformity_score(self, clause_text: str, 
                                   playbook_clause: Optional[Dict],
                                   red_flags: List[str]) -> float:
        """Calcula score de conformidade (0-100)."""
        if not playbook_clause:
            return 50.0  # Score neutro para cláusulas não mapeadas
        
        score = 100.0
        
        # Penalizar por cada red flag encontrado
        score -= len(red_flags) * 20
        
        # Verificar presença de elementos da posição BAE
        posicao_bae = playbook_clause.get('posicao_empresa', '') or ''
        clausula_padrao = playbook_clause.get('clausula_padrao', '') or ''
        
        # Extrair elementos-chave da posição BAE
        key_elements = re.findall(r'\b\w{5,}\b', posicao_bae.lower())[:20]
        
        # Verificar presença no texto da cláusula
        text_lower = clause_text.lower()
        matches = sum(1 for elem in key_elements if elem in text_lower)
        
        if key_elements:
            conformity_ratio = matches / len(key_elements)
            score = score * (0.5 + conformity_ratio * 0.5)
        
        return max(0.0, min(100.0, score))
    
    def _determine_risk_level(self, score: float, red_flags: List[str]) -> str:
        """Determina nível de risco baseado no score e red flags."""
        if red_flags and len(red_flags) >= 2:
            return RiskLevel.CRITICO.value
        elif red_flags and len(red_flags) == 1:
            return RiskLevel.ALTO.value
        elif score < 40:
            return RiskLevel.ALTO.value
        elif score < 60:
            return RiskLevel.MEDIO.value
        elif score < 80:
            return RiskLevel.BAIXO.value
        else:
            return RiskLevel.CONFORME.value
    
    def _generate_recommendations(self, clause_text: str,
                                  playbook_clause: Optional[Dict],
                                  desvios: List[str],
                                  red_flags: List[str]) -> List[str]:
        """Gera recomendações de ação."""
        recommendations = []
        
        if red_flags:
            recommendations.append(
                f"URGENTE: Identificados {len(red_flags)} red flag(s). "
                "Renegociar antes de prosseguir."
            )
        
        if desvios:
            recommendations.append(
                f"Verificar {len(desvios)} ponto(s) de desvio da posição BAE."
            )
        
        if playbook_clause:
            if playbook_clause.get('fallback'):
                recommendations.append(
                    "Considerar proposta de fall-back do playbook como alternativa."
                )
            
            if playbook_clause.get('pontos_discussao'):
                recommendations.append(
                    "Consultar pontos de discussão do playbook para argumentação."
                )
        else:
            recommendations.append(
                "Cláusula não mapeada no playbook - solicitar revisão jurídica manual."
            )
        
        return recommendations
    
    def _extract_points(self, text: str) -> List[str]:
        """Extrai pontos de uma string formatada."""
        if not text:
            return []
        
        points = []
        # Procurar padrões (a), (b), etc.
        pattern = r'\([a-z]\)\s*([^(]+?)(?=\([a-z]\)|$)'
        matches = re.findall(pattern, text, re.DOTALL)
        
        for match in matches:
            point = match.strip()
            if point and len(point) > 10:
                points.append(point)
        
        if not points:
            # Dividir por quebras de linha
            lines = text.split('\n')
            for line in lines:
                line = line.strip()
                if line and len(line) > 15:
                    points.append(line)
        
        return points[:10]  # Limitar a 10 pontos
    
    def triage_contract(self, contract_text: str, 
                        contract_name: str = "Contrato") -> ContractTriageReport:
        """
        Executa triagem completa de um contrato.
        
        Args:
            contract_text: Texto completo do contrato
            contract_name: Nome identificador do contrato
            
        Returns:
            ContractTriageReport com análise completa
        """
        # Detectar tipo de contrato
        contract_type = self.detect_contract_type(contract_text)
        
        # Extrair cláusulas
        extracted_clauses = self.extract_clauses_from_text(contract_text)
        
        # Analisar cada cláusula
        clause_analyses = []
        critical_count = 0
        high_risk_count = 0
        compliant_count = 0
        all_red_flags = []
        
        for clause in extracted_clauses:
            analysis = self.analyze_clause(
                clause['conteudo'],
                clause['titulo'],
                contract_type.value if contract_type != ContractType.DESCONHECIDO else None
            )
            
            clause_analyses.append(asdict(analysis))
            
            # Contadores
            if analysis.nivel_risco == RiskLevel.CRITICO.value:
                critical_count += 1
            elif analysis.nivel_risco == RiskLevel.ALTO.value:
                high_risk_count += 1
            elif analysis.nivel_risco == RiskLevel.CONFORME.value:
                compliant_count += 1
            
            # Coletar red flags
            all_red_flags.extend(analysis.red_flags_encontrados)
        
        # Calcular score global
        if clause_analyses:
            global_score = sum(a['score_conformidade'] for a in clause_analyses) / len(clause_analyses)
        else:
            global_score = 50.0
        
        # Determinar risco global
        if critical_count > 0:
            global_risk = RiskLevel.CRITICO.value
        elif high_risk_count > 2:
            global_risk = RiskLevel.ALTO.value
        elif high_risk_count > 0:
            global_risk = RiskLevel.MEDIO.value
        elif global_score >= 80:
            global_risk = RiskLevel.CONFORME.value
        else:
            global_risk = RiskLevel.BAIXO.value
        
        # Gerar resumo executivo
        executive_summary = self._generate_executive_summary(
            contract_name, contract_type, len(extracted_clauses),
            critical_count, high_risk_count, compliant_count, global_score
        )
        
        # Gerar recomendações globais
        global_recommendations = self._generate_global_recommendations(
            critical_count, high_risk_count, all_red_flags
        )
        
        # Próximos passos
        next_steps = self._generate_next_steps(global_risk, critical_count)
        
        # Criar ID único para a análise
        analysis_id = f"triage_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        report = ContractTriageReport(
            id_analise=analysis_id,
            data_analise=datetime.now().isoformat(),
            tipo_contrato=contract_type.value,
            resumo_executivo=executive_summary,
            score_global=round(global_score, 2),
            nivel_risco_global=global_risk,
            total_clausulas_analisadas=len(clause_analyses),
            clausulas_criticas=critical_count,
            clausulas_alto_risco=high_risk_count,
            clausulas_conformes=compliant_count,
            analises_clausulas=clause_analyses,
            red_flags_prioritarios=list(set(all_red_flags))[:10],
            recomendacoes_globais=global_recommendations,
            proximos_passos=next_steps
        )
        
        # Guardar no histórico
        self.analysis_history.append(asdict(report))
        
        return report
    
    def _generate_executive_summary(self, contract_name: str, contract_type: ContractType,
                                    total_clauses: int, critical: int, high_risk: int,
                                    compliant: int, score: float) -> str:
        """Gera resumo executivo da análise."""
        risk_assessment = "FAVORÁVEL" if score >= 70 else "REQUER ATENÇÃO" if score >= 50 else "CRÍTICO"
        
        summary = (
            f"Análise do contrato '{contract_name}' ({contract_type.value}). "
            f"Foram identificadas {total_clauses} cláusulas. "
            f"Score de conformidade global: {score:.1f}/100 ({risk_assessment}). "
        )
        
        if critical > 0:
            summary += f"ATENÇÃO: {critical} cláusula(s) com risco crítico identificada(s). "
        
        if high_risk > 0:
            summary += f"{high_risk} cláusula(s) de alto risco requerem negociação. "
        
        if compliant > 0:
            summary += f"{compliant} cláusula(s) conforme(s) com a posição BAE. "
        
        return summary
    
    def _generate_global_recommendations(self, critical: int, high_risk: int,
                                        red_flags: List[str]) -> List[str]:
        """Gera recomendações globais."""
        recommendations = []
        
        if critical > 0:
            recommendations.append(
                "PRIORIDADE MÁXIMA: Existem cláusulas com posições inaceitáveis. "
                "Não avançar sem renegociação."
            )
        
        if high_risk > 0:
            recommendations.append(
                f"Agendar sessão de negociação para {high_risk} cláusula(s) de alto risco."
            )
        
        if red_flags:
            recommendations.append(
                f"Preparar argumentação para {len(set(red_flags))} red flag(s) identificados."
            )
        
        recommendations.append(
            "Consultar playbook contratual para posições de fall-back aceitáveis."
        )
        
        recommendations.append(
            "Envolver equipa jurídica para validação final antes de assinatura."
        )
        
        return recommendations
    
    def _generate_next_steps(self, global_risk: str, critical: int) -> List[str]:
        """Gera lista de próximos passos."""
        steps = []
        
        if critical > 0 or global_risk == RiskLevel.CRITICO.value:
            steps.extend([
                "1. Comunicar ao fornecedor os pontos inaceitáveis identificados",
                "2. Solicitar nova versão do contrato com alterações",
                "3. Re-executar triagem após receção de nova versão"
            ])
        elif global_risk == RiskLevel.ALTO.value:
            steps.extend([
                "1. Preparar lista de alterações necessárias",
                "2. Agendar reunião de negociação com fornecedor",
                "3. Propor cláusulas fall-back do playbook"
            ])
        elif global_risk == RiskLevel.MEDIO.value:
            steps.extend([
                "1. Documentar ajustes menores necessários",
                "2. Solicitar esclarecimentos ao fornecedor",
                "3. Validar versão final com jurídico"
            ])
        else:
            steps.extend([
                "1. Validar análise com gestor de contrato",
                "2. Obter aprovações internas necessárias",
                "3. Proceder à assinatura"
            ])
        
        return steps
    
    def export_report_json(self, report: ContractTriageReport) -> str:
        """Exporta relatório em formato JSON."""
        return json.dumps(asdict(report), ensure_ascii=False, indent=2)
    
    def export_report_summary(self, report: ContractTriageReport) -> str:
        """Exporta resumo do relatório em texto."""
        lines = [
            "=" * 60,
            "RELATÓRIO DE TRIAGEM CONTRATUAL",
            "=" * 60,
            f"ID: {report.id_analise}",
            f"Data: {report.data_analise}",
            f"Tipo de Contrato: {report.tipo_contrato}",
            "",
            "RESUMO EXECUTIVO:",
            report.resumo_executivo,
            "",
            f"Score Global: {report.score_global}/100",
            f"Nível de Risco: {report.nivel_risco_global.upper()}",
            "",
            "MÉTRICAS:",
            f"  - Cláusulas analisadas: {report.total_clausulas_analisadas}",
            f"  - Cláusulas críticas: {report.clausulas_criticas}",
            f"  - Cláusulas alto risco: {report.clausulas_alto_risco}",
            f"  - Cláusulas conformes: {report.clausulas_conformes}",
            "",
        ]
        
        if report.red_flags_prioritarios:
            lines.append("RED FLAGS PRIORITÁRIOS:")
            for rf in report.red_flags_prioritarios[:5]:
                lines.append(f"  ⚠ {rf[:100]}...")
            lines.append("")
        
        lines.append("RECOMENDAÇÕES:")
        for rec in report.recomendacoes_globais:
            lines.append(f"  → {rec}")
        lines.append("")
        
        lines.append("PRÓXIMOS PASSOS:")
        for step in report.proximos_passos:
            lines.append(f"  {step}")
        
        lines.append("=" * 60)
        
        return "\n".join(lines)


# Função de conveniência para uso direto
def analyze_contract(contract_text: str, 
                     playbook_path: str = '/home/claude/contract-triage-agent/playbook_data.json',
                     contract_name: str = "Contrato") -> Dict:
    """
    Função de conveniência para analisar um contrato.
    
    Args:
        contract_text: Texto do contrato a analisar
        playbook_path: Caminho para o playbook processado
        contract_name: Nome identificador do contrato
        
    Returns:
        Dicionário com o relatório de triagem
    """
    agent = ContractTriageAgent(playbook_path)
    report = agent.triage_contract(contract_text, contract_name)
    return asdict(report)


if __name__ == '__main__':
    # Teste básico
    test_contract = """
    CONTRATO DE PRESTAÇÃO DE SERVIÇOS DE SOFTWARE
    
    Cláusula 1ª - Objeto
    O presente contrato tem por objeto a prestação de serviços de desenvolvimento 
    de software pela Contratada à Contratante.
    
    Cláusula 2ª - Vigência
    O presente contrato terá a duração de 3 anos, renovando-se automaticamente 
    por períodos iguais e sucessivos.
    
    Cláusula 3ª - Preço e Pagamento
    O preço será de €50.000 anuais, a pagar em 15 dias após emissão de fatura.
    O preço será atualizado anualmente em 5%.
    
    Cláusula 4ª - Responsabilidade
    A responsabilidade da Contratada está limitada ao valor do contrato.
    """
    
    agent = ContractTriageAgent('/home/claude/contract-triage-agent/playbook_data.json')
    report = agent.triage_contract(test_contract, "Contrato de Teste")
    
    print(agent.export_report_summary(report))
