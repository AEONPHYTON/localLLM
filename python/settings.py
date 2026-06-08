"""
Configurazioni centrali per Local LLM GUI.
Centralizza tutti i parametri configurabili del progetto.
"""
from pathlib import Path

# Percorsi di base
BASE_DIR = Path(__file__).parent.parent
CONFIG_DIR = BASE_DIR
DATA_DIR = BASE_DIR / "data"
CONVERSATIONS_DIR = DATA_DIR / "conversations"

CONVERSATIONS_DIR.mkdir(parents=True, exist_ok=True)

# Configurazione Ollama
OLLAMA_HOST = "http://localhost:11434"
OLLAMA_API_ENDPOINT = f"{OLLAMA_HOST}/api"
OLLAMA_MODELS_PATH = r"D:\LLMmodel"

# Configurazione llama.cpp server
LLAMACPP_HOST = "http://127.0.0.1:8080"
LLAMACPP_API_ENDPOINT = f"{LLAMACPP_HOST}/v1"
LLAMACPP_SERVER_PATH = r"D:\llama-cpp\llama.cpp\build\bin\Release\llama-server.exe"
LLAMACPP_MODEL_PATH = r"D:\LLMmodel\Qwen3.6-35B-A3B\Qwen3.6-35B-A3B-UD-Q4_K_XL.gguf"
LLAMACPP_LAUNCH_FLAGS = "-ngl 99 --cpu-moe"

# Configurazione GUI
WINDOW_WIDTH = 1200
WINDOW_HEIGHT = 1000
WINDOW_TITLE = "Local LLM Chat Interface"

# Configurazione Text Widget
TEXT_PADDING = 10
FONT_FAMILY = "Consolas"
FONT_SIZE = 10
MESSAGE_FONT_SIZE = 11
RESPONSE_FONT_SIZE = 11

# Colori
COLOR_BG = "#1e1e1e"
COLOR_FG = "#ffffff"
COLOR_ERROR = "#ff4444"
COLOR_SUCCESS = "#44ff44"
COLOR_INFO = "#4444ff"
COLOR_SEPARATOR = "#666666"
COLOR_TIMESTAMP = "#888888"
COLOR_USER_MESSAGE = "#e0e0e0"
COLOR_AI_RESPONSE = "#b0c4de"
COLOR_SERVER_ON = "#44cc44"
COLOR_SERVER_OFF = "#cc4444"
COLOR_SERVER_STARTING = "#ccaa00"

# Parametri LLM di default
DEFAULT_TEMPERATURE = 0.7
DEFAULT_TOP_K = 40
DEFAULT_TOP_P = 0.9
DEFAULT_MAX_TOKENS = None

# Preset parametri per scenario d'uso
PARAMETER_PRESETS = [
    {
        "label": "Preciso",
        "temperature": 0.1,
        "top_k": 1,
        "top_p": 0.1,
        "description": "Analisi dati, codice, risposte deterministiche"
    },
    {
        "label": "Bilanciato",
        "temperature": 0.7,
        "top_k": 40,
        "top_p": 0.9,
        "description": "Conversazione generale, spiegazioni"
    },
    {
        "label": "Creativo",
        "temperature": 1.2,
        "top_k": 60,
        "top_p": 0.95,
        "description": "Scrittura creativa, brainstorming"
    },
    {
        "label": "Libero",
        "temperature": 1.5,
        "top_k": 80,
        "top_p": 0.99,
        "description": "Massima variabilità, esplorazione idee"
    },
]

# Context size predefinite per dropdown llama.cpp (in token)
CONTEXT_SIZES = [1024, 2048, 3072, 4096, 6144, 8192, 12288, 16384]
DEFAULT_CONTEXT_SIZE = 4096

# Range validazione parametri
TEMPERATURE_MIN = 0.0
TEMPERATURE_MAX = 2.0
TOP_K_MIN = 1
TOP_K_MAX = 100
TOP_P_MIN = 0.0
TOP_P_MAX = 1.0
MAX_TOKENS_MIN = 1
MAX_TOKENS_MAX = 100000

# Formato timestamp
TIMESTAMP_FORMAT = "%Y%m%d-%H%M%S"
TIMESTAMP_DISPLAY_FORMAT = "%Y-%m-%d %H:%M:%S"

# Separatore conversazione
CONVERSATION_SEPARATOR = "=" * 80

# Configurazione logging
LOG_LEVEL = "INFO"
LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
