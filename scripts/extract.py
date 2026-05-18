import os
import time
import json
import pandas as pd
import requests
from dotenv import load_dotenv

# 1. Configuración Centralizada 
load_dotenv()
API_KEY = os.getenv('STEAM_API_KEY')
BASE_URL = "https://store.steampowered.com/api/appdetails"
# Usar rutas absolutas basadas en la ubicación del script para mayor robustez
SCRIPT_DIR = os.path.dirname(__file__)
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)
RAW_DATA_PATH = os.path.join(PROJECT_ROOT, "data", "raw")

def get_game_details(appid):
    """Obtiene precios y detalles de la API de Steam"""
    params = {"appids": appid, "cc": "us", "l": "en"}
    try:
        response = requests.get(BASE_URL, params=params, timeout=10)
        if response.status_code == 200:
            data = response.json()
            if str(appid) in data and data[str(appid)]['success']:
                return data
            else:
                print(f"No success for ID {appid}: {data}")
                return None
        else:
            print(f"HTTP error {response.status_code} for ID {appid}")
            return None
    except Exception as e:
        print(f"Error al conectar con la API para ID {appid}: {e}")
        return None

def run_extraction(limit=50):
    """Procesa el dataset de mayor volumen y consulta la API [cite: 24, 28]"""
    # Lectura eficiente: cargamos solo lo necesario para la muestra
    df = pd.read_csv(os.path.join(RAW_DATA_PATH, "games.csv"), usecols=["AppID", "Name"])
    sample_ids = df.index[:limit].tolist()
    
    extracted_data = []
    
    print(f"Iniciando extracción de {limit} juegos...")
    for appid in sample_ids:
        data = get_game_details(appid)
        if data and data[str(appid)]['success']:
            extracted_data.append(data[str(appid)]['data'])
            print(f"Éxito: {appid}")
        
        # Respetar rate limit (Pausa de 1.5 segundos entre llamadas) 
        time.sleep(1.5)
    
    # Guardar datos brutos sin transformaciones destrutivas [cite: 196]
    output_file = os.path.join(RAW_DATA_PATH, "steam_api_raw.json")
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(extracted_data, f, ensure_ascii=False, indent=4)
    
    print(f"Extracción completada. Datos guardados en {output_file}")

if __name__ == "__main__":
    run_extraction(limit=20) # Muestra inicial para validación