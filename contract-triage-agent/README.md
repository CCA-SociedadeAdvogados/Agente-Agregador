# Contract Triage Agent 🔍

Agente de IA para triagem automática de contratos baseado no Playbook Contratual da BAE.

## 📋 Funcionalidades

- ✅ Análise automática de contratos
- ✅ Identificação de red flags
- ✅ Comparação com posições negociais da BAE
- ✅ Recomendações de negociação
- ✅ Sugestões de fall-back
- ✅ Score de conformidade por cláusula
- ✅ Relatório executivo

## 🏗️ Arquitetura

```
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│   Frontend      │────▶│   API (Render)  │────▶│   Supabase      │
│   (Lovable)     │     │   FastAPI       │     │   PostgreSQL    │
└─────────────────┘     └─────────────────┘     └─────────────────┘
                               │
                               ▼
                        ┌─────────────────┐
                        │   Playbook      │
                        │   Knowledge     │
                        │   Base (JSON)   │
                        └─────────────────┘
```

## 📁 Estrutura de Ficheiros

```
contract-triage-agent/
├── api.py                    # API FastAPI
├── triage_agent.py           # Agente de triagem principal
├── playbook_processor.py     # Processador do Excel → JSON
├── playbook_data.json        # Playbook processado
├── ContractTriageAgent.jsx   # Componente React para Lovable
├── requirements.txt          # Dependências Python
├── Dockerfile               # Configuração Docker
├── render.yaml              # Configuração Render
├── supabase_schema.sql      # Schema da base de dados
├── .env.example             # Variáveis de ambiente
└── README.md                # Este ficheiro
```

---

## 🚀 GUIA DE DEPLOYMENT PASSO A PASSO

### PASSO 1: Preparar o Código

1. **Descarregar todos os ficheiros** do ZIP fornecido

2. **Criar repositório GitHub:**
   ```bash
   git init
   git add .
   git commit -m "Initial commit - Contract Triage Agent"
   git branch -M main
   git remote add origin https://github.com/SEU_USER/contract-triage-agent.git
   git push -u origin main
   ```

---

### PASSO 2: Configurar Supabase

1. **Criar conta/projeto em [supabase.com](https://supabase.com)**

2. **Criar novo projeto:**
   - Nome: `contract-triage`
   - Password: (guardar bem!)
   - Região: West Europe (ou mais próxima)

3. **Executar o schema SQL:**
   - Ir a: SQL Editor
   - Colar o conteúdo de `supabase_schema.sql`
   - Clicar "Run"

4. **Obter credenciais:**
   - Ir a: Settings → API
   - Copiar:
     - `Project URL` → será o `SUPABASE_URL`
     - `anon public` key → será o `SUPABASE_KEY`

---

### PASSO 3: Deploy no Render

1. **Criar conta em [render.com](https://render.com)**

2. **Criar novo Web Service:**
   - Clicar "New +" → "Web Service"
   - Conectar ao GitHub
   - Selecionar o repositório `contract-triage-agent`

3. **Configurar o serviço:**
   ```
   Name: contract-triage-agent
   Region: Frankfurt (ou próximo)
   Branch: main
   Runtime: Docker
   Instance Type: Starter ($7/mês) ou Free (para teste)
   ```

4. **Adicionar variáveis de ambiente:**
   - `SUPABASE_URL` = (URL do passo 2)
   - `SUPABASE_KEY` = (Key do passo 2)
   - `PLAYBOOK_PATH` = `/app/playbook_data.json`
   - `PORT` = `8000`

5. **Clicar "Create Web Service"**

6. **Aguardar deploy** (3-5 minutos)

7. **Testar a API:**
   ```
   https://contract-triage-agent.onrender.com/health
   ```

---

### PASSO 4: Integrar com Lovable

1. **Abrir [lovable.dev](https://lovable.dev)**

2. **Criar novo projeto** ou abrir existente

3. **Copiar o componente React:**
   - Copiar o conteúdo de `ContractTriageAgent.jsx`
   - Criar novo componente no Lovable

4. **Configurar URL da API:**
   - No Lovable, ir a Settings → Environment Variables
   - Adicionar: `VITE_API_URL` = `https://contract-triage-agent.onrender.com`

5. **Usar o componente:**
   ```jsx
   import ContractTriageAgent from './ContractTriageAgent';
   
   function App() {
     return <ContractTriageAgent />;
   }
   ```

---

## 📡 Endpoints da API

| Método | Endpoint | Descrição |
|--------|----------|-----------|
| GET | `/health` | Health check |
| POST | `/api/v1/analyze` | Analisar contrato completo |
| POST | `/api/v1/analyze/clause` | Analisar cláusula individual |
| POST | `/api/v1/analyze/file` | Analisar ficheiro (upload) |
| GET | `/api/v1/playbook/types` | Listar tipos de contrato |
| GET | `/api/v1/playbook/clauses/{tipo}` | Listar cláusulas por tipo |
| GET | `/api/v1/playbook/clause/{id}` | Detalhes de uma cláusula |
| POST | `/api/v1/playbook/search` | Pesquisar no playbook |
| GET | `/api/v1/playbook/red-flags` | Listar todos os red flags |

### Exemplo de Request (Análise de Contrato)

```bash
curl -X POST https://contract-triage-agent.onrender.com/api/v1/analyze \
  -H "Content-Type: application/json" \
  -d '{
    "contract_text": "CONTRATO DE PRESTAÇÃO DE SERVIÇOS...",
    "contract_name": "Contrato Fornecedor X",
    "save_to_db": true
  }'
```

### Exemplo de Response

```json
{
  "success": true,
  "analysis_id": "triage_20260202_143022",
  "timestamp": "2026-02-02T14:30:22.123456",
  "data": {
    "tipo_contrato": "prestacao_servicos",
    "score_global": 65.5,
    "nivel_risco_global": "médio",
    "total_clausulas_analisadas": 12,
    "clausulas_criticas": 1,
    "clausulas_alto_risco": 3,
    "red_flags_prioritarios": [...],
    "recomendacoes_globais": [...],
    "analises_clausulas": [...]
  }
}
```

---

## 🔧 Desenvolvimento Local

```bash
# Instalar dependências
pip install -r requirements.txt

# Processar o playbook (se necessário)
python playbook_processor.py

# Correr a API
python api.py

# Testar
curl http://localhost:8000/health
```

---

## 📊 Tipos de Contrato Suportados

| Tipo | Descrição |
|------|-----------|
| `prestacao_servicos` | Contratos gerais de prestação de serviços |
| `outsourcing` | Contratos de outsourcing/externalização |
| `licenciamento_onprem` | Licenciamento de software on-premises |
| `saas` | Software-as-a-Service |
| `resellers` | Contratos com revendedores |
| `ai` | Cláusulas específicas de IA (AI Act) |

---

## 🎯 Níveis de Risco

| Nível | Score | Descrição |
|-------|-------|-----------|
| 🔴 Crítico | - | Red flags identificados (posições inaceitáveis) |
| 🟠 Alto | < 40% | Necessita negociação urgente |
| 🟡 Médio | 40-60% | Requer atenção/ajustes |
| 🔵 Baixo | 60-80% | Aceitável com pequenos ajustes |
| 🟢 Conforme | > 80% | Alinhado com posição BAE |

---

## 🔐 Segurança

- RLS (Row Level Security) ativo no Supabase
- CORS configurado para domínios específicos
- Sem armazenamento de dados sensíveis em logs
- Utilizador non-root no Docker

---

## 📝 Notas

- O agente funciona offline (sem LLM externo) usando matching baseado em keywords
- Para análise mais sofisticada, pode-se adicionar integração com OpenAI/Anthropic
- O playbook deve ser atualizado quando houver novas versões do Excel

---

## 🆘 Troubleshooting

**API não responde:**
- Verificar logs no Render Dashboard
- Confirmar variáveis de ambiente

**Erro de CORS:**
- Adicionar domínio do Lovable ao CORS_ORIGINS

**Análise imprecisa:**
- Verificar se o playbook_data.json está atualizado
- O texto do contrato deve ter formatação clara de cláusulas

---

## 📄 Licença

Uso interno BAE. Não distribuir.
