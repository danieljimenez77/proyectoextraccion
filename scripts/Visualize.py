"""
Semana 4 - Visualization Module
Steam Games ETL Pipeline
Dashboard interativo com Streamlit
"""

import streamlit as st
import sqlite3
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from pathlib import Path

# ─── Configuração da página ───────────────────────────────────────────────────

st.set_page_config(
    page_title="Steam Games Analytics",
    page_icon="🎮",
    layout="wide",
)

# ─── Conexão à base de dados ──────────────────────────────────────────────────

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "steam_analytics.db"

@st.cache_data
def load_data():
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql_query("""
        SELECT
            f.app_id,
            f.name,
            f.is_free,
            f.price_usd,
            g.genre_name   AS genre,
            c.category_name AS price_category
        FROM fact_games f
        JOIN dim_genre g          ON f.genre_id    = g.genre_id
        JOIN dim_price_category c ON f.category_id = c.category_id
    """, conn)
    conn.close()
    df["is_free"] = df["is_free"].astype(bool)
    return df

df = load_data()

# ─── Sidebar: Filtros ─────────────────────────────────────────────────────────

st.sidebar.title("🎮 Filtros")

genres = ["Todos"] + sorted(df["genre"].unique().tolist())
selected_genre = st.sidebar.selectbox("Género", genres)

categories = ["Todas"] + sorted(df["price_category"].unique().tolist())
selected_category = st.sidebar.selectbox("Categoria de Preço", categories)

price_min, price_max = float(df["price_usd"].min()), float(df["price_usd"].max())
selected_price = st.sidebar.slider(
    "Preço (USD)",
    min_value=price_min,
    max_value=price_max,
    value=(price_min, price_max),
    step=0.01,
)

# Aplicar filtros
filtered = df.copy()
if selected_genre != "Todos":
    filtered = filtered[filtered["genre"] == selected_genre]
if selected_category != "Todas":
    filtered = filtered[filtered["price_category"] == selected_category]
filtered = filtered[
    (filtered["price_usd"] >= selected_price[0]) &
    (filtered["price_usd"] <= selected_price[1])
]

# ─── Header ───────────────────────────────────────────────────────────────────

st.title("🎮 Steam Games Analytics")
st.caption("Pipeline ETL — Semana 4: Visualização | Fonte: Steam Dataset + Steam Web API")

# ─── KPIs ─────────────────────────────────────────────────────────────────────

col1, col2, col3, col4 = st.columns(4)

col1.metric("Total de Jogos", len(filtered))
col2.metric("Preço Médio", f"${filtered['price_usd'].mean():.2f}")
col3.metric("Jogos Gratuitos", int(filtered["is_free"].sum()))
col4.metric("Géneros Únicos", filtered["genre"].nunique())

st.divider()

# ─── Pergunta 1: Distribuição por género ─────────────────────────────────────

st.subheader("📊 Como se distribuem os jogos por género?")

col_a, col_b = st.columns(2)

with col_a:
    genre_counts = filtered.groupby("genre").size().reset_index(name="count").sort_values("count", ascending=False)
    fig1 = px.bar(
        genre_counts,
        x="genre", y="count",
        color="genre",
        title="Número de jogos por género",
        labels={"genre": "Género", "count": "Nº de Jogos"},
        color_discrete_sequence=px.colors.qualitative.Bold,
    )
    fig1.update_layout(showlegend=False)
    st.plotly_chart(fig1, use_container_width=True)

with col_b:
    fig2 = px.pie(
        genre_counts,
        names="genre", values="count",
        title="Proporção por género",
        color_discrete_sequence=px.colors.qualitative.Bold,
    )
    st.plotly_chart(fig2, use_container_width=True)

# ─── Pergunta 2: Preço médio por género ──────────────────────────────────────

st.subheader("💰 O género influencia o preço médio dos jogos?")

paid = filtered[filtered["price_usd"] > 0]
avg_price = paid.groupby("genre")["price_usd"].mean().reset_index()
avg_price.columns = ["genre", "avg_price"]
avg_price = avg_price.sort_values("avg_price", ascending=False)

fig3 = px.bar(
    avg_price,
    x="genre", y="avg_price",
    color="avg_price",
    color_continuous_scale="Blues",
    title="Preço médio (USD) por género — jogos pagos",
    labels={"genre": "Género", "avg_price": "Preço Médio (USD)"},
    text_auto=".2f",
)
fig3.update_layout(coloraxis_showscale=False)
st.plotly_chart(fig3, use_container_width=True)

st.caption(
    f"💡 **Insight:** O género com preço médio mais elevado é "
    f"**{avg_price.iloc[0]['genre']}** (${avg_price.iloc[0]['avg_price']:.2f}), "
    f"enquanto **{avg_price.iloc[-1]['genre']}** é o mais acessível "
    f"(${avg_price.iloc[-1]['avg_price']:.2f})."
    if len(avg_price) > 0 else ""
)

# ─── Pergunta 3: Distribuição de categorias de preço ─────────────────────────

st.subheader("🏷️ Qual a distribuição de jogos gratuitos vs pagos?")

col_c, col_d = st.columns(2)

with col_c:
    cat_counts = filtered.groupby("price_category").size().reset_index(name="count")
    fig4 = px.pie(
        cat_counts,
        names="price_category", values="count",
        title="Distribuição por categoria de preço",
        color_discrete_sequence=px.colors.qualitative.Pastel,
        hole=0.4,
    )
    st.plotly_chart(fig4, use_container_width=True)

with col_d:
    fig5 = px.histogram(
        filtered[filtered["price_usd"] > 0],
        x="price_usd",
        nbins=20,
        title="Distribuição de preços (jogos pagos)",
        labels={"price_usd": "Preço (USD)", "count": "Nº de Jogos"},
        color_discrete_sequence=["#5B8DEF"],
    )
    st.plotly_chart(fig5, use_container_width=True)

# ─── Pergunta 4: Preço por categoria e género (heatmap) ──────────────────────

st.subheader("🔥 Existe relação entre género e categoria de preço?")

heatmap_data = filtered.groupby(["genre", "price_category"]).size().unstack(fill_value=0)

fig6 = px.imshow(
    heatmap_data,
    title="Heatmap: Género × Categoria de Preço",
    labels={"x": "Categoria de Preço", "y": "Género", "color": "Nº de Jogos"},
    color_continuous_scale="Blues",
    text_auto=True,
)
st.plotly_chart(fig6, use_container_width=True)

# ─── Tabela de dados ──────────────────────────────────────────────────────────

st.divider()
st.subheader("📋 Dados filtrados")
st.dataframe(
    filtered[["app_id", "name", "genre", "price_usd", "price_category", "is_free"]]
    .rename(columns={
        "app_id": "AppID",
        "name": "Nome",
        "genre": "Género",
        "price_usd": "Preço (USD)",
        "price_category": "Categoria",
        "is_free": "Gratuito",
    })
    .reset_index(drop=True),
    use_container_width=True,
)

st.caption(f"A mostrar {len(filtered)} de {len(df)} jogos")