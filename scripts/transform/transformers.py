import pandas as pd

def create_analytics_metrics(df: pd.DataFrame) -> pd.DataFrame:
    """Crea métricas derivadas sobre los datos del JSON para el Dashboard"""
    df_metrics = df.copy()
    
    # Crear rangos de precio como métrica analítica
    def categorize_price(price):
        if price == 0: return "Free to Play"
        elif price < 10: return "Budget (<$10)"
        elif price < 30: return "Mid-Range ($10-$30)"
        else: return "Premium (>$30)"
        
    df_metrics["PriceCategory"] = df_metrics["PriceUSD"].apply(categorize_price)
    
    return df_metrics