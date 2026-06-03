import os
import json
import pandas as pd
from data_quality import validate_data_quality
from cleaners import clean_api_games
from transformers import create_analytics_metrics

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(os.path.dirname(SCRIPT_DIR))
RAW_DATA_PATH = os.path.join(PROJECT_ROOT, "data", "raw")
PROCESSED_DATA_PATH = os.path.join(PROJECT_ROOT, "data", "processed")

def run_transformation():
    print("="*50)
    print("INICIANDO FASE DE TRANSFORMACIÓN (SOLO JSON)")
    print("="*50)
    
    os.makedirs(PROCESSED_DATA_PATH, exist_ok=True)
    
    # 1. CARGA EXCLUSIVA DEL JSON
    json_file = os.path.join(RAW_DATA_PATH, "steam_api_raw.json")
    
    if not os.path.exists(json_file):
        print(f"Error: No se encuentra el archivo JSON de extracción en: {json_file}")
        return
        
    with open(json_file, 'r', encoding='utf-8') as f:
        json_data = json.load(f)
    
    print(f"Registros crudos cargados desde el JSON: {len(json_data)}")
        
    # 2. PROCESAMIENTO Y LIMPIEZA
    df_clean = clean_api_games(json_data)
    
    # 3. CONTROL DE CALIDAD (Data Quality)
    report_quality = validate_data_quality(df_clean, "Steam API Dataset")
    
    # Guardar reporte de calidad exigido
    quality_report_path = os.path.join(PROCESSED_DATA_PATH, "data_quality_report.json")
    with open(quality_report_path, 'w', encoding='utf-8') as f:
        json.dump([report_quality], f, indent=4)
        
    # 4. ENRIQUECIMIENTO Y MÉTRICAS
    df_final_curated = create_analytics_metrics(df_clean)
    
    # 5. GUARDAR DATASET TRANSFORMADO (Capa Silver)
    output_file = os.path.join(PROCESSED_DATA_PATH, "games_transformed.csv")
    df_final_curated.to_csv(output_file, index=False, encoding='utf-8')
    
    print(f"\nTransformación finalizada con éxito.")
    print(f"Registros procesados y limpios: {len(df_final_curated)}")
    print(f"Archivo guardado en: {output_file}")

if __name__ == "__main__":
    run_transformation()