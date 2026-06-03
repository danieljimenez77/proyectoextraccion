import pandas as pd

def validate_data_quality(df: pd.DataFrame, name: str) -> dict:
    """Valida la calidad de los datos del DataFrame generado a partir del JSON"""
    print(f"--- Evaluando Calidad de Datos para: {name} ---")
    
    total_rows = len(df)
    null_counts = df.isnull().sum().to_dict()
    duplicate_count = df.duplicated(subset=["AppID"]).sum()
    
    metrics = {
        "dataset_name": name,
        "total_records": total_rows,
        "duplicates_found": int(duplicate_count),
        "null_values_per_column": null_counts,
        "quality_status": "PASSED" if total_rows > 0 else "FAILED"
    }
    
    print(f"Resultado: {metrics['quality_status']} | Registros válidos: {total_rows}")
    return metrics