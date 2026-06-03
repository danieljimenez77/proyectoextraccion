"""
Semana 3 - Load Module
Steam Games ETL Pipeline
Modelo: Star Schema (SQL Server)
"""

import pyodbc
import pandas as pd
import logging
import os
from pathlib import Path
from datetime import datetime

# --- Configuracao ------------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
CSV_PATH = DATA_DIR / "processed" / "games_transformed.csv"

# ⚙️  AJUSTA ESTOS VALORES según tu entorno:
SQL_SERVER   = "DANIEL\SQLEXPRESS"          # o "NOMBRE_PC\\SQLEXPRESS" si usas SQL Server Express
SQL_DATABASE = "steam_analytics"
SQL_DRIVER   = "ODBC Driver 17 for SQL Server"  # o "ODBC Driver 18 for SQL Server"

# Autenticación Windows (recomendado si el servidor es local):
USE_WINDOWS_AUTH = True

# Si prefieres usuario/contraseña SQL, pon USE_WINDOWS_AUTH = False y rellena:
SQL_USER     = "sa"
SQL_PASSWORD = "tu_contraseña"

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

DDL_STATEMENTS = [
    """
    IF NOT EXISTS (SELECT 1 FROM sys.tables WHERE name = 'dim_genre')
    CREATE TABLE dim_genre (
        genre_id   INT IDENTITY(1,1) PRIMARY KEY,
        genre_name NVARCHAR(255) NOT NULL UNIQUE
    )
    """,
    """
    IF NOT EXISTS (SELECT 1 FROM sys.tables WHERE name = 'dim_price_category')
    CREATE TABLE dim_price_category (
        category_id   INT IDENTITY(1,1) PRIMARY KEY,
        category_name NVARCHAR(255) NOT NULL UNIQUE
    )
    """,
    """
    IF NOT EXISTS (SELECT 1 FROM sys.tables WHERE name = 'fact_games')
    CREATE TABLE fact_games (
        app_id      INT PRIMARY KEY,
        name        NVARCHAR(500) NOT NULL,
        is_free     BIT          NOT NULL DEFAULT 0,
        price_usd   FLOAT        NOT NULL DEFAULT 0.0,
        genre_id    INT          NOT NULL REFERENCES dim_genre(genre_id),
        category_id INT          NOT NULL REFERENCES dim_price_category(category_id),
        loaded_at   NVARCHAR(50) NOT NULL
    )
    """,
    "IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_fact_genre')    CREATE INDEX idx_fact_genre    ON fact_games(genre_id)",
    "IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_fact_category') CREATE INDEX idx_fact_category ON fact_games(category_id)",
    "IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_fact_price')    CREATE INDEX idx_fact_price    ON fact_games(price_usd)",
]

# --- Conexión -----------------------------------------------------------------

def get_connection() -> pyodbc.Connection:
    """Devuelve una conexión a SQL Server."""
    if USE_WINDOWS_AUTH:
        conn_str = (
            f"DRIVER={{{SQL_DRIVER}}};"
            f"SERVER={SQL_SERVER};"
            f"DATABASE={SQL_DATABASE};"
            "Trusted_Connection=yes;"
        )
    else:
        conn_str = (
            f"DRIVER={{{SQL_DRIVER}}};"
            f"SERVER={SQL_SERVER};"
            f"DATABASE={SQL_DATABASE};"
            f"UID={SQL_USER};"
            f"PWD={SQL_PASSWORD};"
        )
    return pyodbc.connect(conn_str, autocommit=False)

# --- Funções de Load ---------------------------------------------------------

def get_or_create(conn: pyodbc.Connection, table: str, pk_col: str, name_col: str, value: str) -> int:
    """Devuelve el ID de una dimensión, creándola si no existe."""
    cur = conn.cursor()
    cur.execute(f"SELECT {pk_col} FROM {table} WHERE {name_col} = ?", value)
    row = cur.fetchone()
    if row:
        return row[0]
    # SQL Server no devuelve lastrowid; usamos OUTPUT INSERTED
    cur.execute(
        f"INSERT INTO {table} ({name_col}) OUTPUT INSERTED.{pk_col} VALUES (?)", value
    )
    new_id = cur.fetchone()[0]
    conn.commit()
    return new_id


def load_dimensions(conn: pyodbc.Connection, df: pd.DataFrame) -> tuple[dict, dict]:
    """Carga dim_genre y dim_price_category, devuelve diccionarios de mapeo."""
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


def load_fact_games(conn: pyodbc.Connection, df: pd.DataFrame, genre_map: dict, category_map: dict) -> int:
    """Carga fact_games con estrategia upsert usando MERGE de SQL Server."""
    log.info("A carregar fact_games...")
    loaded_at = datetime.utcnow().isoformat()
    inserted = 0
    skipped  = 0
    cur = conn.cursor()

    # MERGE es el equivalente de INSERT ... ON CONFLICT en SQL Server
    merge_sql = """
        MERGE fact_games AS target
        USING (VALUES (?, ?, ?, ?, ?, ?, ?)) AS source
              (app_id, name, is_free, price_usd, genre_id, category_id, loaded_at)
        ON target.app_id = source.app_id
        WHEN MATCHED THEN
            UPDATE SET
                name        = source.name,
                is_free     = source.is_free,
                price_usd   = source.price_usd,
                genre_id    = source.genre_id,
                category_id = source.category_id,
                loaded_at   = source.loaded_at
        WHEN NOT MATCHED THEN
            INSERT (app_id, name, is_free, price_usd, genre_id, category_id, loaded_at)
            VALUES (source.app_id, source.name, source.is_free, source.price_usd,
                    source.genre_id, source.category_id, source.loaded_at);
    """

    for _, row in df.iterrows():
        try:
            cur.execute(
                merge_sql,
                int(row["AppID"]),
                str(row["Name"]),
                int(bool(row["IsFree"])),
                float(row["PriceUSD"]),
                genre_map[row["MainGenre"]],
                category_map[row["PriceCategory"]],
                loaded_at,
            )
            inserted += 1
        except Exception as e:
            log.warning(f"  Linha ignorada (AppID={row['AppID']}): {e}")
            skipped += 1

    conn.commit()
    log.info(f"  fact_games: {inserted} registos carregados, {skipped} ignorados")
    return inserted


def validate_load(conn: pyodbc.Connection) -> bool:
    """Validaciones post-load: conteos, integridad referencial y coherencia."""
    log.info("--- Validação pós-load ---------------------------")
    ok  = True
    cur = conn.cursor()

    for table in ("dim_genre", "dim_price_category", "fact_games"):
        count = cur.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        log.info(f"  {table}: {count} registos")

    orphans = cur.execute("""
        SELECT COUNT(*) FROM fact_games f
        LEFT JOIN dim_genre g ON f.genre_id = g.genre_id
        WHERE g.genre_id IS NULL
    """).fetchone()[0]
    if orphans:
        log.error(f"  FALHA: {orphans} fact_games sem dim_genre correspondente")
        ok = False
    else:
        log.info("  Integridade genre_id: OK")

    orphans = cur.execute("""
        SELECT COUNT(*) FROM fact_games f
        LEFT JOIN dim_price_category c ON f.category_id = c.category_id
        WHERE c.category_id IS NULL
    """).fetchone()[0]
    if orphans:
        log.error(f"  FALHA: {orphans} fact_games sem dim_price_category correspondente")
        ok = False
    else:
        log.info("  Integridade category_id: OK")

    negatives = cur.execute("SELECT COUNT(*) FROM fact_games WHERE price_usd < 0").fetchone()[0]
    if negatives:
        log.warning(f"  AVISO: {negatives} jogos com price_usd negativo")
    else:
        log.info("  Preços: sem valores negativos")

    dupes = cur.execute("""
        SELECT COUNT(*) FROM (
            SELECT name FROM fact_games GROUP BY name HAVING COUNT(*) > 1
        ) AS d
    """).fetchone()[0]
    if dupes:
        log.warning(f"  AVISO: {dupes} nomes duplicados em fact_games")
    else:
        log.info("  Nomes: sem duplicados")

    log.info(f"  Resultado: {'PASS' if ok else 'FAIL'}")
    return ok


def print_summary(conn: pyodbc.Connection):
    """Imprime un resumen analítico de las tablas cargadas."""
    log.info("--- Resumo analítico ----------------------------")
    cur = conn.cursor()

    log.info("  Distribuição por género:")
    rows = cur.execute("""
        SELECT g.genre_name, COUNT(*) AS total, ROUND(AVG(f.price_usd), 2) AS avg_price
        FROM fact_games f
        JOIN dim_genre g ON f.genre_id = g.genre_id
        GROUP BY g.genre_name
        ORDER BY total DESC
    """).fetchall()
    for r in rows:
        log.info(f"    {r[0]:<15} {r[1]:>3} jogos  avg_price=${r[2]}")

    log.info("  Distribuição por categoria de preço:")
    rows = cur.execute("""
        SELECT c.category_name, COUNT(*) AS total
        FROM fact_games f
        JOIN dim_price_category c ON f.category_id = c.category_id
        GROUP BY c.category_name
        ORDER BY total DESC
    """).fetchall()
    for r in rows:
        log.info(f"    {r[0]:<25} {r[1]:>3} jogos")


# --- Main ---------------------------------------------------------------------

def main():
    log.info("==== STEAM ETL - Semana 3: Load (SQL Server) ====")
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Lectura del CSV transformado
    if not CSV_PATH.exists():
        log.error(f"Ficheiro não encontrado: {CSV_PATH}")
        raise FileNotFoundError(CSV_PATH)

    df = pd.read_csv(CSV_PATH)
    log.info(f"CSV lido: {len(df)} linhas, colunas: {df.columns.tolist()}")

    # 2. Conexión a SQL Server
    log.info(f"Conectando a SQL Server: {SQL_SERVER} / {SQL_DATABASE}")
    conn = get_connection()
    log.info("  Conexión establecida")

    # 3. Creación del schema (solo si las tablas no existen)
    log.info("A criar schema...")
    cur = conn.cursor()
    for stmt in DDL_STATEMENTS:
        cur.execute(stmt)
    conn.commit()
    log.info("  Schema criado com sucesso")

    # 4. Load de dimensiones
    genre_map, category_map = load_dimensions(conn, df)

    # 5. Load de la tabla de hechos
    load_fact_games(conn, df, genre_map, category_map)

    # 6. Validación post-load
    validate_load(conn)

    # 7. Resumen
    print_summary(conn)

    conn.close()
    log.info(f"Datos cargados en SQL Server: {SQL_SERVER} / {SQL_DATABASE}")
    log.info("==== Load concluido ====")


if __name__ == "__main__":
    main()