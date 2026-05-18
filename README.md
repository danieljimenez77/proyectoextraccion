# Proyecto ETL - Análisis de Steam
Este proyecto implementa un pipeline modular de ETL para analizar la relación entre precios, descuentos y logros en la plataforma Steam.

## Estructura del Proyecto
- `data/raw/`: Datos originales sin transformaciones.
- `scripts/`: Módulos de extracción, transformación y carga.

## Configuración
1. Clonar el repositorio.
2. Crear un archivo `.env` basado en `.env.example` y añadir la Steam API Key.
3. Instalar dependencias: `pip install -r requirements.txt` (lo crearemos pronto).

## Objetivos - Semana 1
- Extracción del dataset principal de Kaggle.
- Conexión inicial con la Steam Web API para obtener precios y logros.

graph TD
    subgraph Fuentes_Externas
        A[Kaggle: games.csv]
        B[Steam Web API]
    end

    subgraph Scripts_Semana_1_Extract
        C[extract_csv.py]
        D[extract_api.py]
    end

    subgraph Almacenamiento_Bruto
        E[(data/raw/games.csv)]
        F[(data/raw/steam_api.json)]
    end

    A --> C
    B --> D
    C --> E
    D --> F
    
    style E fill:#f9f,stroke:#333
    style F fill:#f9f,stroke:#333