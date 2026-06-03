"""
Semana 3 - Load Module
Steam Games ETL Pipeline
Modelo: Star Schema (SQLite)
"""
 
import sqlite3
import pandas as pd
import logging
import os
from pathlib import Path
from datetime import datetime
 
# --- Configuracao ------------------------------------------------------------
 
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DB_PATH  = DATA_DIR / "steam_analytics.db"
CSV_PATH = DATA_DIR / "processed" / "games_transformed.csv"
 
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(DATA_DIR / "load.log", mode="w"),
    ],
)
log = logging.getLogger(__name__)
 
# --- Schema DDL --------------------------------------------------------------
 
DDL = """
-- Dimensao: Genre
CREATE TABLE IF NOT EXISTS dim_genre (
    genre_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    genre_name TEXT    NOT NULL UNIQUE
);
 
-- Dimensao: Price Category
CREATE TABLE IF NOT EXISTS dim_price_category (
    category_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    category_name TEXT    NOT NULL UNIQUE
);
 
-- Tabela de Factos: Games
CREATE TABLE IF NOT EXISTS fact_games (
    app_id      INTEGER PRIMARY KEY,
    name        TEXT    NOT NULL,
    is_free     INTEGER NOT NULL DEFAULT 0,   -- 0=False, 1=True
    price_usd   REAL    NOT NULL DEFAULT 0.0,
    genre_id    INTEGER NOT NULL REFERENCES dim_genre(genre_id),
    category_id INTEGER NOT NULL REFERENCES dim_price_category(category_id),
    loaded_at   TEXT    NOT NULL
);
 
-- Índices para performance
CREATE INDEX IF NOT EXISTS idx_fact_genre    ON fact_games(genre_id);
CREATE INDEX IF NOT EXISTS idx_fact_category ON fact_games(category_id);
CREATE INDEX IF NOT EXISTS idx_fact_price    ON fact_games(price_usd);
"""
 
# --- Funções de Load ---------------------------------------------------------
 
def get_or_create(conn: sqlite3.Connection, table: str, pk_col: str, name_col: str, value: str) -> int:
    """Devolve o ID de uma dimensão, criando-a se não existir."""
    cur = conn.execute(f"SELECT {pk_col} FROM {table} WHERE {name_col} = ?", (value,))
    row = cur.fetchone()
    if row:
        return row[0]
    cur = conn.execute(f"INSERT INTO {table} ({name_col}) VALUES (?)", (value,))
    conn.commit()
    return cur.lastrowid
 
 
def load_dimensions(conn: sqlite3.Connection, df: pd.DataFrame) -> tuple[dict, dict]:
    """Carrega dim_genre e dim_price_category, devolve dicionários de mapeamento."""
    log.info("A carregar dimensões...")
 
    genre_map = {
        genre: get_or_create(conn, "dim_genre", "genre_id", "genre_name", genre)
        for genre in df["MainGenre"].unique()
    }
    log.info(f"  dim_genre: {len(genre_map)} géneros carregados")
 
    category_map = {
        cat: get_or_create(conn, "dim_price_category", "category_id", "category_name", cat)
        for cat in df["PriceCategory"].unique()
    }
    log.info(f"  dim_price_category: {len(category_map)} categorias carregadas")
 
    return genre_map, category_map
 
 
def load_fact_games(conn: sqlite3.Connection, df: pd.DataFrame, genre_map: dict, category_map: dict) -> int:
    """Carrega a tabela de factos fact_games com estratégia upsert."""
    log.info("A carregar fact_games...")
    loaded_at = datetime.utcnow().isoformat()
    inserted = 0
    skipped  = 0
 
    for _, row in df.iterrows():
        try:
            conn.execute(
                """
                INSERT INTO fact_games (app_id, name, is_free, price_usd, genre_id, category_id, loaded_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(app_id) DO UPDATE SET
                    name        = excluded.name,
                    is_free     = excluded.is_free,
                    price_usd   = excluded.price_usd,
                    genre_id    = excluded.genre_id,
                    category_id = excluded.category_id,
                    loaded_at   = excluded.loaded_at
                """,
                (
                    int(row["AppID"]),
                    str(row["Name"]),
                    int(bool(row["IsFree"])),
                    float(row["PriceUSD"]),
                    genre_map[row["MainGenre"]],
                    category_map[row["PriceCategory"]],
                    loaded_at,
                ),
            )
            inserted += 1
        except Exception as e:
            log.warning(f"  Linha ignorada (AppID={row['AppID']}): {e}")
            skipped += 1
 
    conn.commit()
    log.info(f"  fact_games: {inserted} registos carregados, {skipped} ignorados")
    return inserted
 
 
def validate_load(conn: sqlite3.Connection) -> bool:
    """Validações pós-load: contagens, integridade referencial e coerência."""
    log.info("--- Validação pós-load ---------------------------")
    ok = True
 
    # Contagens
    for table in ("dim_genre", "dim_price_category", "fact_games"):
        count = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        log.info(f"  {table}: {count} registos")
 
    # Integridade referencial: genre_id sem correspondência
    orphans = conn.execute("""
        SELECT COUNT(*) FROM fact_games f
        LEFT JOIN dim_genre g ON f.genre_id = g.genre_id
        WHERE g.genre_id IS NULL
    """).fetchone()[0]
    if orphans:
        log.error(f"  FALHA: {orphans} fact_games sem dim_genre correspondente")
        ok = False
    else:
        log.info("  Integridade genre_id: OK")
 
    # Integridade referencial: category_id sem correspondência
    orphans = conn.execute("""
        SELECT COUNT(*) FROM fact_games f
        LEFT JOIN dim_price_category c ON f.category_id = c.category_id
        WHERE c.category_id IS NULL
    """).fetchone()[0]
    if orphans:
        log.error(f"  FALHA: {orphans} fact_games sem dim_price_category correspondente")
        ok = False
    else:
        log.info("  Integridade category_id: OK")
 
    # Preços negativos
    negatives = conn.execute("SELECT COUNT(*) FROM fact_games WHERE price_usd < 0").fetchone()[0]
    if negatives:
        log.warning(f"  AVISO: {negatives} jogos com price_usd negativo")
    else:
        log.info("  Preços: sem valores negativos")
 
    # Duplicados de nome
    dupes = conn.execute("""
        SELECT COUNT(*) FROM (
            SELECT name FROM fact_games GROUP BY name HAVING COUNT(*) > 1
        )
    """).fetchone()[0]
    if dupes:
        log.warning(f"  AVISO: {dupes} nomes duplicados em fact_games")
    else:
        log.info("  Nomes: sem duplicados")
 
    log.info(f"  Resultado: {'PASS' if ok else 'FAIL'}")
    return ok
 
 
def print_summary(conn: sqlite3.Connection):
    """Imprime um resumo analítico das tabelas carregadas."""
    log.info("--- Resumo analítico ----------------------------")
 
    log.info("  Distribuição por género:")
    rows = conn.execute("""
        SELECT g.genre_name, COUNT(*) as total, ROUND(AVG(f.price_usd), 2) as avg_price
        FROM fact_games f
        JOIN dim_genre g ON f.genre_id = g.genre_id
        GROUP BY g.genre_name
        ORDER BY total DESC
    """).fetchall()
    for r in rows:
        log.info(f"    {r[0]:<15} {r[1]:>3} jogos  avg_price=${r[2]}")
 
    log.info("  Distribuição por categoria de preço:")
    rows = conn.execute("""
        SELECT c.category_name, COUNT(*) as total
        FROM fact_games f
        JOIN dim_price_category c ON f.category_id = c.category_id
        GROUP BY c.category_name
        ORDER BY total DESC
    """).fetchall()
    for r in rows:
        log.info(f"    {r[0]:<25} {r[1]:>3} jogos")
 
 
# --- Main ---------------------------------------------------------------------
 
def main():
    log.info("==== STEAM ETL - Semana 3: Load ====")
    DATA_DIR.mkdir(parents=True, exist_ok=True)
 
    # 1. Leitura do CSV transformado
    if not CSV_PATH.exists():
        log.error(f"Ficheiro não encontrado: {CSV_PATH}")
        raise FileNotFoundError(CSV_PATH)
 
    df = pd.read_csv(CSV_PATH)
    log.info(f"CSV lido: {len(df)} linhas, colunas: {df.columns.tolist()}")
 
    # 2. Ligação à base de dados
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
 
    # 3. Criação do schema
    log.info("A criar schema...")
    conn.executescript(DDL)
    conn.commit()
    log.info("  Schema criado com sucesso")
 
    # 4. Load das dimensões
    genre_map, category_map = load_dimensions(conn, df)
 
    # 5. Load da tabela de factos
    load_fact_games(conn, df, genre_map, category_map)
 
    # 6. Validação pós-load
    validate_load(conn)
 
    # 7. Resumo
    print_summary(conn)
 
    conn.close()
    log.info(f"Base de dados gravada em: {DB_PATH}")
    log.info("==== Load concluido ====")
 
 
if __name__ == "__main__":
    main()