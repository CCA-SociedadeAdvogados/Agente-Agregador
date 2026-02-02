"""
Playbook Processor - Extrai e estrutura o playbook contratual da BAE
Este módulo converte o ficheiro Excel do playbook em formato JSON estruturado
para ser usado pelo agente de triagem contratual.
"""

import pandas as pd
import json
import re
from pathlib import Path


def clean_text(text):
    """Limpa e normaliza texto das células do Excel."""
    if pd.isna(text):
        return None
    text = str(text).strip()
    # Remove quebras de linha excessivas
    text = re.sub(r'\n{3,}', '\n\n', text)
    # Remove espaços em branco excessivos
    text = re.sub(r' {2,}', ' ', text)
    return text if text else None


def extract_sheet_clauses(xlsx, sheet_name, contract_type):
    """Extrai cláusulas de uma folha específica do Excel."""
    try:
        # Ler com header na linha 1 (índice 1)
        df = pd.read_excel(xlsx, sheet_name=sheet_name, header=1)
        
        # Mapear nomes de colunas para nomes padronizados
        column_mapping = {
            'Cláusula': 'nome',
            'Importância da Cláusula ': 'importancia',
            'Importância da Cláusula': 'importancia',
            'Posição da empresa e justificação [interna] para a cláusula padrão da empresa': 'posicao_empresa',
            'Cláusula padrão da empresa ': 'clausula_padrao',
            'Cláusula padrão da empresa': 'clausula_padrao',
            'Solução alternativa aceitável (Fall-back)': 'fallback',
            'Principais pontos de discussão entre as Partes': 'pontos_discussao',
            'Pontos a colocar na negociaçao da  Cláusula ': 'pontos_negociacao',
            'Pontos a colocar na negociaçao da Cláusula': 'pontos_negociacao',
            'Posições inaceitáveis (REDFLAG)': 'red_flags'
        }
        
        # Renomear colunas
        df = df.rename(columns=lambda x: column_mapping.get(x.strip() if isinstance(x, str) else x, x))
        
        clauses = []
        for idx, row in df.iterrows():
            nome = clean_text(row.get('nome'))
            if not nome or nome.startswith('Unnamed'):
                continue
                
            clause = {
                'id': f"{contract_type}_{idx}",
                'tipo_contrato': contract_type,
                'nome': nome,
                'importancia': clean_text(row.get('importancia')),
                'posicao_empresa': clean_text(row.get('posicao_empresa')),
                'clausula_padrao': clean_text(row.get('clausula_padrao')),
                'fallback': clean_text(row.get('fallback')),
                'pontos_discussao': clean_text(row.get('pontos_discussao')),
                'pontos_negociacao': clean_text(row.get('pontos_negociacao')),
                'red_flags': clean_text(row.get('red_flags'))
            }
            
            # Extrair red flags como lista
            if clause['red_flags']:
                clause['red_flags_lista'] = extract_red_flags_list(clause['red_flags'])
            else:
                clause['red_flags_lista'] = []
                
            clauses.append(clause)
            
        return clauses
    except Exception as e:
        print(f"Erro ao processar folha {sheet_name}: {e}")
        return []


def extract_red_flags_list(red_flags_text):
    """Extrai lista de red flags do texto."""
    if not red_flags_text:
        return []
    
    flags = []
    # Procurar padrões como (a), (b), (c) ou a), b), c)
    pattern = r'\([a-z]\)\s*([^(]+?)(?=\([a-z]\)|$)'
    matches = re.findall(pattern, red_flags_text, re.DOTALL)
    
    for match in matches:
        flag = match.strip()
        if flag and len(flag) > 10:  # Filtrar fragmentos muito curtos
            flags.append(flag)
    
    # Se não encontrou com padrão, tentar dividir por quebras de linha
    if not flags:
        lines = red_flags_text.split('\n')
        for line in lines:
            line = line.strip()
            if line and len(line) > 20:
                # Remover prefixos como "(a)" ou "a)"
                line = re.sub(r'^[\(\[]?[a-z][\)\]]?\s*', '', line)
                if line:
                    flags.append(line)
    
    return flags


def extract_ai_clauses(xlsx):
    """Extrai cláusulas específicas de IA (folha AI)."""
    try:
        df = pd.read_excel(xlsx, sheet_name='AI', header=1)
        
        clauses = []
        for idx, row in df.iterrows():
            # A folha de AI tem estrutura diferente
            col0 = clean_text(row.iloc[0]) if len(row) > 0 else None
            col1 = clean_text(row.iloc[1]) if len(row) > 1 else None
            col2 = clean_text(row.iloc[2]) if len(row) > 2 else None
            col3 = clean_text(row.iloc[3]) if len(row) > 3 else None
            
            if not col0 or col0.startswith('Unnamed'):
                continue
            
            clause = {
                'id': f"ai_{idx}",
                'tipo_contrato': 'ai',
                'nome': col0,
                'importancia': col1,
                'clausula_padrao': col2,
                'notas': col3,
                'red_flags_lista': []
            }
            
            clauses.append(clause)
            
        return clauses
    except Exception as e:
        print(f"Erro ao processar folha AI: {e}")
        return []


def process_playbook(excel_path):
    """Processa o playbook completo e retorna estrutura JSON."""
    xlsx = pd.ExcelFile(excel_path)
    
    playbook = {
        'metadata': {
            'versao': '1.0',
            'fonte': 'Playbook Contratual CCA BAE',
            'tipos_contrato': []
        },
        'clausulas_por_tipo': {},
        'todas_clausulas': [],
        'red_flags_globais': [],
        'keywords_por_clausula': {}
    }
    
    # Mapeamento de folhas para tipos de contrato
    sheet_mapping = {
        'Contratos Prestação de Serviços': 'prestacao_servicos',
        'Contrato de Outsourcing': 'outsourcing',
        'Licenciamento SW On-prem': 'licenciamento_onprem',
        'Contratos Licenciamento Saas': 'saas',
        'Contratos com Resellers': 'resellers'
    }
    
    # Processar cada tipo de contrato
    for sheet_name, contract_type in sheet_mapping.items():
        print(f"Processando: {sheet_name}")
        clauses = extract_sheet_clauses(xlsx, sheet_name, contract_type)
        
        if clauses:
            playbook['clausulas_por_tipo'][contract_type] = clauses
            playbook['todas_clausulas'].extend(clauses)
            playbook['metadata']['tipos_contrato'].append(contract_type)
            
            # Extrair red flags globais
            for clause in clauses:
                for flag in clause.get('red_flags_lista', []):
                    if flag not in playbook['red_flags_globais']:
                        playbook['red_flags_globais'].append(flag)
    
    # Processar cláusulas de IA
    print("Processando: AI")
    ai_clauses = extract_ai_clauses(xlsx)
    if ai_clauses:
        playbook['clausulas_por_tipo']['ai'] = ai_clauses
        playbook['todas_clausulas'].extend(ai_clauses)
        playbook['metadata']['tipos_contrato'].append('ai')
    
    # Gerar keywords para cada cláusula (para matching)
    playbook['keywords_por_clausula'] = generate_clause_keywords(playbook['todas_clausulas'])
    
    return playbook


def generate_clause_keywords(clauses):
    """Gera keywords para cada cláusula para facilitar matching."""
    keywords = {}
    
    keyword_mapping = {
        'Objeto do Contrato': ['objeto', 'âmbito', 'serviços', 'escopo', 'scope'],
        'Documentos': ['documentos', 'anexos', 'hierarquia', 'prevalência'],
        'Cláusula de Vigência': ['vigência', 'prazo', 'duração', 'termo', 'renovação'],
        'Confidencialidade': ['confidencial', 'sigilo', 'nda', 'não divulgação'],
        'Proteção de Dados': ['dados pessoais', 'rgpd', 'gdpr', 'privacidade', 'dpa'],
        'Preço': ['preço', 'valor', 'remuneração', 'fee', 'custo'],
        'Pagamento': ['pagamento', 'faturação', 'fatura', 'prazo de pagamento'],
        'Responsabilidade': ['responsabilidade', 'liability', 'indemnização', 'danos'],
        'Propriedade Intelectual': ['propriedade intelectual', 'ip', 'copyright', 'direitos autor'],
        'Subcontratação': ['subcontratação', 'subcontratado', 'terceiros'],
        'SLA': ['sla', 'nível de serviço', 'service level', 'disponibilidade', 'uptime'],
        'Garantia': ['garantia', 'warranty', 'defeitos'],
        'Penalidades': ['penalidades', 'multas', 'sanções', 'penalties'],
        'Resolução': ['resolução', 'rescisão', 'terminação', 'cessação'],
        'Auditoria': ['auditoria', 'audit', 'inspeção', 'verificação'],
        'Segurança': ['segurança', 'security', 'cibersegurança', 'iso 27001'],
        'Licença': ['licença', 'license', 'licenciamento', 'uso'],
        'Suporte': ['suporte', 'support', 'manutenção', 'helpdesk'],
        'IA': ['inteligência artificial', 'ia', 'ai', 'machine learning', 'algoritmo'],
    }
    
    for clause in clauses:
        clause_name = clause.get('nome', '')
        clause_id = clause.get('id', '')
        
        # Encontrar keywords baseadas no nome da cláusula
        matched_keywords = []
        for key, kws in keyword_mapping.items():
            if any(k.lower() in clause_name.lower() for k in [key] + kws):
                matched_keywords.extend(kws)
        
        # Adicionar palavras do próprio nome
        words = re.findall(r'\b\w{4,}\b', clause_name.lower())
        matched_keywords.extend(words)
        
        keywords[clause_id] = list(set(matched_keywords))
    
    return keywords


def save_playbook_json(playbook, output_path):
    """Salva o playbook processado em JSON."""
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(playbook, f, ensure_ascii=False, indent=2)
    print(f"Playbook salvo em: {output_path}")


def main():
    """Função principal."""
    excel_path = '/mnt/user-data/uploads/Playbook_Contratual_CCA_BAE.xlsx'
    output_path = '/home/claude/contract-triage-agent/playbook_data.json'
    
    print("Processando playbook contratual...")
    playbook = process_playbook(excel_path)
    
    print(f"\nResumo:")
    print(f"- Tipos de contrato: {len(playbook['metadata']['tipos_contrato'])}")
    print(f"- Total de cláusulas: {len(playbook['todas_clausulas'])}")
    print(f"- Red flags globais: {len(playbook['red_flags_globais'])}")
    
    save_playbook_json(playbook, output_path)
    
    return playbook


if __name__ == '__main__':
    main()
