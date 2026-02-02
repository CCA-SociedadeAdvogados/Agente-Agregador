-- Contract Triage Agent - Supabase Schema
-- Execute este script no SQL Editor do Supabase

-- ============================================
-- Tabela principal de análises de contratos
-- ============================================
CREATE TABLE IF NOT EXISTS contract_analyses (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    analysis_id TEXT UNIQUE NOT NULL,
    contract_name TEXT,
    contract_type TEXT NOT NULL,
    score_global DECIMAL(5,2) NOT NULL,
    risk_level TEXT NOT NULL,
    total_clauses INTEGER NOT NULL DEFAULT 0,
    critical_clauses INTEGER NOT NULL DEFAULT 0,
    high_risk_clauses INTEGER NOT NULL DEFAULT 0,
    compliant_clauses INTEGER NOT NULL DEFAULT 0,
    red_flags JSONB DEFAULT '[]'::jsonb,
    recommendations JSONB DEFAULT '[]'::jsonb,
    full_report JSONB NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    user_id UUID REFERENCES auth.users(id) ON DELETE SET NULL
);

-- Índices para performance
CREATE INDEX IF NOT EXISTS idx_analyses_created_at ON contract_analyses(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_analyses_risk_level ON contract_analyses(risk_level);
CREATE INDEX IF NOT EXISTS idx_analyses_contract_type ON contract_analyses(contract_type);
CREATE INDEX IF NOT EXISTS idx_analyses_user_id ON contract_analyses(user_id);

-- ============================================
-- Tabela de cláusulas analisadas
-- ============================================
CREATE TABLE IF NOT EXISTS clause_analyses (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    analysis_id UUID REFERENCES contract_analyses(id) ON DELETE CASCADE,
    clause_name TEXT NOT NULL,
    playbook_ref TEXT,
    risk_level TEXT NOT NULL,
    conformity_score DECIMAL(5,2) NOT NULL,
    red_flags JSONB DEFAULT '[]'::jsonb,
    deviations JSONB DEFAULT '[]'::jsonb,
    recommendations JSONB DEFAULT '[]'::jsonb,
    fallback_suggested TEXT,
    original_text TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Índice para busca por análise
CREATE INDEX IF NOT EXISTS idx_clause_analysis_id ON clause_analyses(analysis_id);

-- ============================================
-- Tabela de playbook (cache local)
-- ============================================
CREATE TABLE IF NOT EXISTS playbook_clauses (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    clause_id TEXT UNIQUE NOT NULL,
    contract_type TEXT NOT NULL,
    name TEXT NOT NULL,
    importance TEXT,
    company_position TEXT,
    standard_clause TEXT,
    fallback TEXT,
    discussion_points TEXT,
    negotiation_points TEXT,
    red_flags TEXT,
    red_flags_list JSONB DEFAULT '[]'::jsonb,
    keywords JSONB DEFAULT '[]'::jsonb,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Índices para playbook
CREATE INDEX IF NOT EXISTS idx_playbook_contract_type ON playbook_clauses(contract_type);
CREATE INDEX IF NOT EXISTS idx_playbook_name ON playbook_clauses(name);

-- ============================================
-- Tabela de feedback/validações
-- ============================================
CREATE TABLE IF NOT EXISTS analysis_feedback (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    analysis_id UUID REFERENCES contract_analyses(id) ON DELETE CASCADE,
    clause_id UUID REFERENCES clause_analyses(id) ON DELETE SET NULL,
    feedback_type TEXT NOT NULL CHECK (feedback_type IN ('agree', 'disagree', 'comment')),
    comment TEXT,
    user_id UUID REFERENCES auth.users(id) ON DELETE SET NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- ============================================
-- Row Level Security (RLS)
-- ============================================

-- Habilitar RLS
ALTER TABLE contract_analyses ENABLE ROW LEVEL SECURITY;
ALTER TABLE clause_analyses ENABLE ROW LEVEL SECURITY;
ALTER TABLE analysis_feedback ENABLE ROW LEVEL SECURITY;

-- Políticas para contract_analyses
-- Permitir leitura para todos os utilizadores autenticados
CREATE POLICY "Users can view all analyses"
    ON contract_analyses FOR SELECT
    TO authenticated
    USING (true);

-- Permitir inserção para utilizadores autenticados
CREATE POLICY "Users can create analyses"
    ON contract_analyses FOR INSERT
    TO authenticated
    WITH CHECK (auth.uid() = user_id OR user_id IS NULL);

-- Permitir atualização apenas do próprio utilizador
CREATE POLICY "Users can update own analyses"
    ON contract_analyses FOR UPDATE
    TO authenticated
    USING (auth.uid() = user_id);

-- Políticas para clause_analyses (acesso via análise pai)
CREATE POLICY "Users can view clauses of accessible analyses"
    ON clause_analyses FOR SELECT
    TO authenticated
    USING (
        EXISTS (
            SELECT 1 FROM contract_analyses
            WHERE contract_analyses.id = clause_analyses.analysis_id
        )
    );

CREATE POLICY "Users can insert clauses"
    ON clause_analyses FOR INSERT
    TO authenticated
    WITH CHECK (true);

-- Políticas para feedback
CREATE POLICY "Users can view all feedback"
    ON analysis_feedback FOR SELECT
    TO authenticated
    USING (true);

CREATE POLICY "Users can create feedback"
    ON analysis_feedback FOR INSERT
    TO authenticated
    WITH CHECK (auth.uid() = user_id OR user_id IS NULL);

-- ============================================
-- Funções auxiliares
-- ============================================

-- Função para atualizar timestamp de updated_at
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Triggers para updated_at
CREATE TRIGGER update_contract_analyses_updated_at
    BEFORE UPDATE ON contract_analyses
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_playbook_clauses_updated_at
    BEFORE UPDATE ON playbook_clauses
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- ============================================
-- Views úteis
-- ============================================

-- Vista resumida de análises recentes
CREATE OR REPLACE VIEW recent_analyses_summary AS
SELECT 
    analysis_id,
    contract_name,
    contract_type,
    score_global,
    risk_level,
    total_clauses,
    critical_clauses,
    high_risk_clauses,
    created_at
FROM contract_analyses
ORDER BY created_at DESC
LIMIT 100;

-- Vista de estatísticas por tipo de contrato
CREATE OR REPLACE VIEW contract_type_stats AS
SELECT 
    contract_type,
    COUNT(*) as total_analyses,
    AVG(score_global) as avg_score,
    COUNT(CASE WHEN risk_level = 'crítico' THEN 1 END) as critical_count,
    COUNT(CASE WHEN risk_level = 'alto' THEN 1 END) as high_risk_count,
    COUNT(CASE WHEN risk_level = 'conforme' THEN 1 END) as compliant_count
FROM contract_analyses
GROUP BY contract_type;

-- ============================================
-- Comentários para documentação
-- ============================================
COMMENT ON TABLE contract_analyses IS 'Armazena análises completas de contratos realizadas pelo Contract Triage Agent';
COMMENT ON TABLE clause_analyses IS 'Armazena análises individuais de cláusulas de cada contrato';
COMMENT ON TABLE playbook_clauses IS 'Cache do playbook contratual da BAE para referência';
COMMENT ON TABLE analysis_feedback IS 'Feedback dos utilizadores sobre as análises realizadas';
