# src/config.py
import os
import toml
from dotenv import load_dotenv
from pydantic import BaseModel

# Cargar variables de entorno
load_dotenv()

class ConfigSistema(BaseModel):
    ambiente: str
    idioma_default: str
    nivel_log: str

class ConfigLLM(BaseModel):
    modelo_razonamiento: str
    modelo_rapido: str
    modelo_embeddings: str

class ConfigVectores(BaseModel):
    dimensiones: int
    metrica: str
    tabla_conocimiento: str

class ConfigAgentes(BaseModel):
    estrategia_default: str
    estrategia_fallback: str

class GlobalConfig(BaseModel):
    sistema: ConfigSistema
    llm: ConfigLLM
    vectores: ConfigVectores
    agentes: ConfigAgentes
    
    # Secrets from env
    DATABASE_URL: str
    OPENAI_API_KEY: str
    GEMINI_API_KEY: str

def load_config() -> GlobalConfig:
    # 1. Cargar TOML
    try:
        print(f"Intentando cargar config.toml desde {os.getcwd()}")
        if os.path.exists("config.toml"):
            with open("config.toml", "r") as f:
                toml_data = toml.load(f)
                print(f"TOML cargado. Claves: {list(toml_data.keys())}")
        else:
            print("AVISO: config.toml no existe en CWD. Listando directorio:")
            print(os.listdir("."))
            raise FileNotFoundError("config.toml missing")
    except Exception as e:
        print(f"AVISO: No se pudo cargar config.toml ({e}). Usando defaults.")
        toml_data = {
            "sistema": {"ambiente": "dev", "idioma_default": "es", "nivel_log": "INFO"},
            "llm": {"modelo_razonamiento": "gemini-2.0-flash-exp", "modelo_rapido": "gemini-1.5-flash", "modelo_embeddings": "text-embedding-004"},
            "vectores": {"dimensiones": 768, "metrica": "cosine", "tabla_conocimiento": "base_conocimiento"},
            "agentes": {"estrategia_default": "react", "estrategia_fallback": "manual"}
        }
    except Exception as e:
        print(f"ERROR cargando TOML: {e}")
        # raise # Don't raise, just warn if TOML is optional now
        pass

    # 2. Construir URL de DB si no existe
    db_url = os.getenv("DATABASE_URL")
    if not db_url:
        user = os.getenv("POSTGRES_USER", "postgres")
        password = os.getenv("POSTGRES_PASSWORD", "postgres")
        db = os.getenv("POSTGRES_DB", "gravity_db")
        host = "postgres" # Forzamos nombre del servicio docker si no está definido
        port = "5432"
        db_url = f"postgresql://{user}:{password}@{host}:{port}/{db}"
    
    print(f"DB URL: {db_url}")

    # 3. Fusionar
    return GlobalConfig(
        sistema=ConfigSistema(**toml_data["sistema"]),
        llm=ConfigLLM(**toml_data["llm"]),
        vectores=ConfigVectores(**toml_data["vectores"]),
        agentes=ConfigAgentes(**toml_data["agentes"]),
        DATABASE_URL=db_url,
        OPENAI_API_KEY=os.getenv("OPENAI_API_KEY", ""),
        GEMINI_API_KEY=os.getenv("GEMINI_API_KEY", "")
    )

settings = load_config()
