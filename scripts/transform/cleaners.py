import pandas as pd

def clean_csv_games(df: pd.DataFrame) -> pd.DataFrame:
    """Limpia y estandariza el dataset de mayor volumen (CSV) manejando errores de tipo de forma robusta"""
    # Trabajar sobre una copia limpia para evitar alertas de SettingWithCopyWarning
    df_clean = df.copy()
    
    # 1. Forzar la conversión a número. El texto corrupto pasa a ser NaN
    df_clean["AppID"] = pd.to_numeric(df_clean["AppID"], errors='coerce')
    
    # 2. Contar y reportar los problemas de calidad encontrados 
    invalid_ids_count = df_clean["AppID"].isna().sum()
    if invalid_ids_count > 0:
        print(f"[Data Quality] Se encontraron {invalid_ids_count} registros con AppID corrupto o inválido. Filtrando...")
    
    # 3. Eliminar de forma estricta las filas donde el AppID quedó como NaN
    df_clean = df_clean.dropna(subset=["AppID"])
    
    # 4. CRUCIAL: Resetear el índice y limpiar la estructura del DataFrame después del dropna
    df_clean = df_clean.reset_index(drop=True)
    
    # 5. Convertir de forma segura a entero (ahora que no hay ningún NaN ni índices rotos)
    df_clean["AppID"] = df_clean["AppID"].astype(int)
    
    # 6. Eliminar duplicados basados en el ID limpio [cite: 99, 202]
    df_clean = df_clean.drop_duplicates(subset=["AppID"])
    
    # 7. Limpiar y rellenar la columna de nombres [cite: 202]
    df_clean["Name"] = df_clean["Name"].fillna("Unknown Game").astype(str)
    
    return df_clean


def clean_api_games(json_data: list) -> pd.DataFrame:
    """Toma los datos crudos del JSON de la API y los estructura en un DataFrame limpio"""
    parsed_records = []
    
    for game in json_data:
        if not game:
            continue
            
        # Extraer campos de forma segura usando .get() para evitar KeyErrors
        appid = game.get("steam_appid")
        name = game.get("name", "Unknown Game")
        is_free = game.get("is_free", False)
        
        # Ignorar o saltar registros si por alguna razón no tienen AppID válido
        if appid is None:
            continue
            
        # Procesar los precios (Steam los devuelve en centavos, ej: 1999 = $19.99)
        price_overview = game.get("price_overview", {})
        price_usd = 0.0
        if price_overview:
            price_usd = price_overview.get("initial", 0) / 100.0
        elif is_free:
            price_usd = 0.0
            
        # Extraer el género principal (viene como una lista de diccionarios)
        genres_list = game.get("genres", [])
        main_genre = "Indie" # Valor por defecto si no tiene géneros
        if genres_list and isinstance(genres_list, list):
            main_genre = genres_list[0].get("description", "Indie")
            
        # Guardar el registro ya plano y estructurado
        parsed_records.append({
            "AppID": int(appid),
            "Name": str(name),
            "IsFree": bool(is_free),
            "PriceUSD": float(price_usd),
            "MainGenre": str(main_genre)
        })
        
    # Crear el DataFrame directo con los datos estructurados
    df = pd.DataFrame(parsed_records)
    
    # Eliminar duplicados si se coló el mismo juego en la extracción
    df = df.drop_duplicates(subset=["AppID"])
    
    return df