// ContractTriageAgent.jsx
// Componente React para integração com Lovable
// Usa Tailwind CSS para estilos

import React, { useState, useCallback } from 'react';

// Configuração da API - ajustar para o URL do Render
const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

// Componente de Badge de Risco
const RiskBadge = ({ level }) => {
  const colors = {
    'crítico': 'bg-red-600 text-white',
    'alto': 'bg-orange-500 text-white',
    'médio': 'bg-yellow-500 text-black',
    'baixo': 'bg-blue-500 text-white',
    'conforme': 'bg-green-500 text-white'
  };
  
  return (
    <span className={`px-3 py-1 rounded-full text-sm font-semibold ${colors[level] || 'bg-gray-500 text-white'}`}>
      {level?.toUpperCase()}
    </span>
  );
};

// Componente de Card de Cláusula
const ClauseCard = ({ clause, isExpanded, onToggle }) => {
  return (
    <div className="border rounded-lg mb-3 overflow-hidden">
      <div 
        className="p-4 bg-gray-50 cursor-pointer flex justify-between items-center hover:bg-gray-100"
        onClick={onToggle}
      >
        <div className="flex items-center gap-3">
          <RiskBadge level={clause.nivel_risco} />
          <span className="font-medium">{clause.clausula_identificada}</span>
        </div>
        <div className="flex items-center gap-3">
          <span className="text-sm text-gray-500">
            Score: {clause.score_conformidade?.toFixed(0)}%
          </span>
          <span className="text-gray-400">{isExpanded ? '▼' : '▶'}</span>
        </div>
      </div>
      
      {isExpanded && (
        <div className="p-4 border-t">
          {clause.red_flags_encontrados?.length > 0 && (
            <div className="mb-4">
              <h4 className="font-semibold text-red-600 mb-2">⚠️ Red Flags</h4>
              <ul className="list-disc list-inside text-sm text-red-700 space-y-1">
                {clause.red_flags_encontrados.map((rf, i) => (
                  <li key={i}>{rf}</li>
                ))}
              </ul>
            </div>
          )}
          
          {clause.desvios_posicao_bae?.length > 0 && (
            <div className="mb-4">
              <h4 className="font-semibold text-orange-600 mb-2">📋 Desvios da Posição BAE</h4>
              <ul className="list-disc list-inside text-sm text-orange-700 space-y-1">
                {clause.desvios_posicao_bae.map((d, i) => (
                  <li key={i}>{d}</li>
                ))}
              </ul>
            </div>
          )}
          
          {clause.recomendacoes?.length > 0 && (
            <div className="mb-4">
              <h4 className="font-semibold text-blue-600 mb-2">💡 Recomendações</h4>
              <ul className="list-disc list-inside text-sm text-blue-700 space-y-1">
                {clause.recomendacoes.map((r, i) => (
                  <li key={i}>{r}</li>
                ))}
              </ul>
            </div>
          )}
          
          {clause.fallback_sugerido && (
            <div className="mb-4">
              <h4 className="font-semibold text-green-600 mb-2">🔄 Fall-back Sugerido</h4>
              <p className="text-sm text-gray-700 bg-green-50 p-3 rounded">
                {clause.fallback_sugerido.substring(0, 500)}...
              </p>
            </div>
          )}
          
          {clause.pontos_negociacao?.length > 0 && (
            <div>
              <h4 className="font-semibold text-purple-600 mb-2">🎯 Pontos de Negociação</h4>
              <ul className="list-disc list-inside text-sm text-purple-700 space-y-1">
                {clause.pontos_negociacao.slice(0, 5).map((p, i) => (
                  <li key={i}>{p}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </div>
  );
};

// Componente Principal
export default function ContractTriageAgent() {
  const [contractText, setContractText] = useState('');
  const [contractName, setContractName] = useState('');
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [analysisResult, setAnalysisResult] = useState(null);
  const [error, setError] = useState(null);
  const [expandedClauses, setExpandedClauses] = useState({});
  const [activeTab, setActiveTab] = useState('input');

  // Função de análise
  const analyzeContract = useCallback(async () => {
    if (!contractText.trim()) {
      setError('Por favor, insira o texto do contrato.');
      return;
    }

    setIsAnalyzing(true);
    setError(null);

    try {
      const response = await fetch(`${API_BASE_URL}/api/v1/analyze`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          contract_text: contractText,
          contract_name: contractName || 'Contrato',
          save_to_db: true
        }),
      });

      if (!response.ok) {
        throw new Error(`Erro na API: ${response.status}`);
      }

      const result = await response.json();
      setAnalysisResult(result.data);
      setActiveTab('results');
    } catch (err) {
      setError(`Erro ao analisar contrato: ${err.message}`);
    } finally {
      setIsAnalyzing(false);
    }
  }, [contractText, contractName]);

  // Toggle expansão de cláusula
  const toggleClause = (index) => {
    setExpandedClauses(prev => ({
      ...prev,
      [index]: !prev[index]
    }));
  };

  // Expandir/Colapsar todas
  const toggleAll = (expand) => {
    if (!analysisResult?.analises_clausulas) return;
    const newState = {};
    analysisResult.analises_clausulas.forEach((_, i) => {
      newState[i] = expand;
    });
    setExpandedClauses(newState);
  };

  return (
    <div className="min-h-screen bg-gray-100 p-6">
      <div className="max-w-6xl mx-auto">
        {/* Header */}
        <div className="bg-white rounded-lg shadow-lg p-6 mb-6">
          <h1 className="text-3xl font-bold text-gray-800 mb-2">
            🔍 Contract Triage Agent
          </h1>
          <p className="text-gray-600">
            Análise automática de contratos baseada no Playbook Contratual BAE
          </p>
        </div>

        {/* Tabs */}
        <div className="bg-white rounded-lg shadow-lg overflow-hidden">
          <div className="flex border-b">
            <button
              className={`px-6 py-3 font-medium ${activeTab === 'input' ? 'bg-blue-500 text-white' : 'text-gray-600 hover:bg-gray-100'}`}
              onClick={() => setActiveTab('input')}
            >
              📝 Inserir Contrato
            </button>
            <button
              className={`px-6 py-3 font-medium ${activeTab === 'results' ? 'bg-blue-500 text-white' : 'text-gray-600 hover:bg-gray-100'}`}
              onClick={() => setActiveTab('results')}
              disabled={!analysisResult}
            >
              📊 Resultados
            </button>
          </div>

          <div className="p-6">
            {/* Tab: Input */}
            {activeTab === 'input' && (
              <div>
                <div className="mb-4">
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    Nome do Contrato (opcional)
                  </label>
                  <input
                    type="text"
                    className="w-full p-3 border rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                    placeholder="Ex: Contrato SaaS com Fornecedor X"
                    value={contractName}
                    onChange={(e) => setContractName(e.target.value)}
                  />
                </div>

                <div className="mb-4">
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    Texto do Contrato
                  </label>
                  <textarea
                    className="w-full h-96 p-4 border rounded-lg font-mono text-sm focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                    placeholder="Cole aqui o texto completo do contrato para análise..."
                    value={contractText}
                    onChange={(e) => setContractText(e.target.value)}
                  />
                </div>

                {error && (
                  <div className="mb-4 p-4 bg-red-100 border border-red-400 text-red-700 rounded-lg">
                    {error}
                  </div>
                )}

                <button
                  className={`w-full py-4 rounded-lg font-semibold text-white transition-colors ${
                    isAnalyzing 
                      ? 'bg-gray-400 cursor-not-allowed' 
                      : 'bg-blue-600 hover:bg-blue-700'
                  }`}
                  onClick={analyzeContract}
                  disabled={isAnalyzing}
                >
                  {isAnalyzing ? (
                    <span className="flex items-center justify-center gap-2">
                      <svg className="animate-spin h-5 w-5" viewBox="0 0 24 24">
                        <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" fill="none"/>
                        <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"/>
                      </svg>
                      A analisar contrato...
                    </span>
                  ) : (
                    '🚀 Analisar Contrato'
                  )}
                </button>
              </div>
            )}

            {/* Tab: Results */}
            {activeTab === 'results' && analysisResult && (
              <div>
                {/* Summary Cards */}
                <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mb-6">
                  <div className="bg-gradient-to-br from-blue-500 to-blue-600 rounded-lg p-4 text-white">
                    <div className="text-sm opacity-80">Score Global</div>
                    <div className="text-3xl font-bold">{analysisResult.score_global?.toFixed(0)}%</div>
                  </div>
                  <div className="bg-gradient-to-br from-gray-700 to-gray-800 rounded-lg p-4 text-white">
                    <div className="text-sm opacity-80">Nível de Risco</div>
                    <div className="text-xl font-bold uppercase">{analysisResult.nivel_risco_global}</div>
                  </div>
                  <div className="bg-gradient-to-br from-red-500 to-red-600 rounded-lg p-4 text-white">
                    <div className="text-sm opacity-80">Cláusulas Críticas</div>
                    <div className="text-3xl font-bold">{analysisResult.clausulas_criticas}</div>
                  </div>
                  <div className="bg-gradient-to-br from-green-500 to-green-600 rounded-lg p-4 text-white">
                    <div className="text-sm opacity-80">Cláusulas Conformes</div>
                    <div className="text-3xl font-bold">{analysisResult.clausulas_conformes}</div>
                  </div>
                </div>

                {/* Executive Summary */}
                <div className="bg-blue-50 border border-blue-200 rounded-lg p-4 mb-6">
                  <h3 className="font-semibold text-blue-800 mb-2">📋 Resumo Executivo</h3>
                  <p className="text-blue-700">{analysisResult.resumo_executivo}</p>
                </div>

                {/* Red Flags */}
                {analysisResult.red_flags_prioritarios?.length > 0 && (
                  <div className="bg-red-50 border border-red-200 rounded-lg p-4 mb-6">
                    <h3 className="font-semibold text-red-800 mb-2">⚠️ Red Flags Prioritários</h3>
                    <ul className="list-disc list-inside text-red-700 space-y-1">
                      {analysisResult.red_flags_prioritarios.slice(0, 5).map((rf, i) => (
                        <li key={i}>{rf}</li>
                      ))}
                    </ul>
                  </div>
                )}

                {/* Recommendations */}
                <div className="bg-green-50 border border-green-200 rounded-lg p-4 mb-6">
                  <h3 className="font-semibold text-green-800 mb-2">💡 Recomendações</h3>
                  <ul className="list-disc list-inside text-green-700 space-y-1">
                    {analysisResult.recomendacoes_globais?.map((rec, i) => (
                      <li key={i}>{rec}</li>
                    ))}
                  </ul>
                </div>

                {/* Next Steps */}
                <div className="bg-purple-50 border border-purple-200 rounded-lg p-4 mb-6">
                  <h3 className="font-semibold text-purple-800 mb-2">🎯 Próximos Passos</h3>
                  <ol className="list-decimal list-inside text-purple-700 space-y-1">
                    {analysisResult.proximos_passos?.map((step, i) => (
                      <li key={i}>{step}</li>
                    ))}
                  </ol>
                </div>

                {/* Clause Analysis */}
                <div className="mb-4">
                  <div className="flex justify-between items-center mb-4">
                    <h3 className="text-xl font-semibold">
                      📑 Análise por Cláusula ({analysisResult.total_clausulas_analisadas})
                    </h3>
                    <div className="space-x-2">
                      <button
                        className="px-3 py-1 text-sm bg-gray-200 rounded hover:bg-gray-300"
                        onClick={() => toggleAll(true)}
                      >
                        Expandir Todas
                      </button>
                      <button
                        className="px-3 py-1 text-sm bg-gray-200 rounded hover:bg-gray-300"
                        onClick={() => toggleAll(false)}
                      >
                        Colapsar Todas
                      </button>
                    </div>
                  </div>

                  {analysisResult.analises_clausulas?.map((clause, i) => (
                    <ClauseCard
                      key={i}
                      clause={clause}
                      isExpanded={expandedClauses[i]}
                      onToggle={() => toggleClause(i)}
                    />
                  ))}
                </div>

                {/* Export Button */}
                <button
                  className="w-full py-3 bg-gray-800 text-white rounded-lg font-semibold hover:bg-gray-900"
                  onClick={() => {
                    const blob = new Blob([JSON.stringify(analysisResult, null, 2)], { type: 'application/json' });
                    const url = URL.createObjectURL(blob);
                    const a = document.createElement('a');
                    a.href = url;
                    a.download = `analise_${analysisResult.id_analise}.json`;
                    a.click();
                  }}
                >
                  📥 Exportar Relatório (JSON)
                </button>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
