# Steam Games ETL Pipeline

Pipeline modular de ETL para análise da relação entre preços, géneros e logros na plataforma Steam.

## Domínio
**Música & Entretenimento → Jogos (Steam)**  
Fontes de dados: Kaggle (dataset principal) + Steam Web API + [TODO: fonte complementar]

## Perguntas Analíticas
- Como o género de um jogo influencia o seu preço médio?
- Qual a distribuição de jogos gratuitos vs pagos por categoria?
- Que géneros concentram os jogos mais caros?
- Existe relação entre género e categoria de preço?

---

## Estrutura do Projeto

```
steam_etl/
├── data/
│   ├── raw/                  # Dados originais sem alterações
│   │   ├── games.csv
│   │   └── steam_api.json
│   ├── staging/              # Dados intermédios após limpeza
│   ├── games_transformed.csv # Camada curated (output Semana 2)
│   └── steam_analytics.db   # Base de dados final (output Semana 3)
├── dashboard/
│   └── app.py                # Dashboard Streamlit (Semana 4)
├── load/
│   ├── load.py               # Script de carga (Semana 3)
│   ├── er_diagram.mermaid    # Diagrama ER
│   └── validation_report.md  # Relatório pós-load
├── scripts/
│   ├── extract_csv.py        # Extração Kaggle (Semana 1)
│   ├── extract_api.py        # Extração Steam API (Semana 1)
│   └── transform.py          # Transformação e limpeza (Semana 2)
├── .env.example
├── requirements.txt
└── README.md
```

---

## Configuração e Execução

### 1. Clonar o repositório
```bash
git clone <url-do-repositorio>
cd steam_etl
```

### 2. Instalar dependências
```bash
pip install -r requirements.txt
```

### 3. Configurar variáveis de ambiente
```bash
cp .env.example .env
# Editar .env e adicionar a Steam API Key
```

### 4. Executar o pipeline

```bash
# Semana 1 — Extração
python scripts/extract_csv.py
python scripts/extract_api.py

# Semana 2 — Transformação
python scripts/transform.py

# Semana 3 — Load
python load/load.py

# Semana 4 — Dashboard
streamlit run dashboard/app.py
```

---

## Módulos Semanais

### Semana 1 — Extração (Extract)
- Download do dataset principal via Kaggle
- Conexão com a Steam Web API (preços e logros)
- Dados brutos guardados em `data/raw/` sem alterações
- Logging da extração em `data/extract.log`

### Semana 2 — Transformação (Transform)
- Limpeza de nulos, duplicados e inconsistências
- Normalização de tipos e colunas
- Criação de `PriceCategory` e `MainGenre` como colunas derivadas
- Integração das fontes (Kaggle + API)
- Validação de qualidade com regras explícitas
- Output: `data/games_transformed.csv`

### Semana 3 — Carregamento (Load)
- Modelo Star Schema em SQLite
- Tabelas: `dim_genre`, `dim_price_category`, `fact_games`
- Estratégia de carga: UPSERT (incremental, sem duplicados)
- **5000 registos recebidos da API → 4988 jogos carregados com sucesso (12 rejeitados por falha de validação)**
- Validação pós-load: integridade referencial, contagens, coerência
- Output: `data/steam_analytics.db`

### Semana 4 — Visualização (Visualization)
- Dashboard interativo com **Streamlit + Plotly**
- 4 KPIs principais: total de jogos, preço médio, jogos gratuitos, géneros únicos
- 4 perguntas analíticas com gráficos interativos: barras, pie chart, histograma e heatmap
- Sidebar com filtros por género, categoria de preço e intervalo de preço
- Ligado diretamente à camada analítica `steam_analytics.db`
- Executar com: `streamlit run dashboard/app.py`

---

## Modelo de Dados (Star Schema)

```
dim_genre             dim_price_category
──────────            ──────────────────
genre_id (PK)         category_id (PK)
genre_name            category_name
     │                      │
     └──────┬───────────────┘
            ▼
        fact_games
        ──────────────
        app_id (PK)
        name
        is_free
        price_usd
        genre_id (FK)
        category_id (FK)
        loaded_at
```

---

## Decisões Técnicas

| Decisão | Escolha | Justificação |
|---|---|---|
| Base de dados | SQLite | Execução local sem servidor, suficiente para o volume atual |
| Modelo de dados | Star Schema | Optimizado para consultas analíticas e dashboard |
| Estratégia de carga | UPSERT | Permite re-execuções sem duplicados |
| Validação | Checks manuais em Python | Simples, transparente e auditável |

---

## Limitações Conhecidas
- 12 registos rejeitados durante o load por falha de validação (AppID inválido ou campos obrigatórios nulos)
- Fonte complementar com cobertura parcial — nem todos os jogos têm dados cruzados
- Dashboard otimizado para execução local

---

## Dependências Principais
```
pandas
sqlite3 (stdlib)
python-dotenv
requests
streamlit
plotly
```
> Ver `requirements.txt` para lista completa.
