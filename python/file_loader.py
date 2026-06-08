"""
FileLoader: Caricamento file di testo per inserimento nel prompt LLM.
Supporta TXT, MD, CSV, JSON, PY e altri formati testo puro.
"""
import logging
import json
from pathlib import Path
from typing import Optional, Tuple

logger = logging.getLogger(__name__)

# Estensioni supportate come testo puro
SUPPORTED_EXTENSIONS = {
    ".txt": "Testo",
    ".md": "Markdown",
    ".csv": "CSV",
    ".json": "JSON",
    ".py": "Python",
    ".js": "JavaScript",
    ".ts": "TypeScript",
    ".html": "HTML",
    ".css": "CSS",
    ".sql": "SQL",
    ".xml": "XML",
    ".yaml": "YAML",
    ".yml": "YAML",
    ".log": "Log",
    ".ini": "Config",
    ".toml": "TOML",
}

# Limite dimensione file (5MB — oltre è troppo per il context window)
MAX_FILE_SIZE_BYTES = 5 * 1024 * 1024


class FileLoadResult:
    """Risultato caricamento file con contenuto e metadati."""

    def __init__(
        self,
        success: bool,
        content: str = "",
        filepath: Optional[Path] = None,
        file_type: str = "",
        char_count: int = 0,
        estimated_tokens: int = 0,
        error_message: str = ""
    ):
        self.success = success
        self.content = content
        self.filepath = filepath
        self.file_type = file_type
        self.char_count = char_count
        self.estimated_tokens = estimated_tokens
        self.error_message = error_message

    @property
    def filename(self) -> str:
        return self.filepath.name if self.filepath else ""


class FileLoader:
    """
    Gestisce caricamento file testo per il prompt LLM.

    Stima token con formula conservativa per italiano/codice:
    - Testo italiano: ~4.5 caratteri per token
    - Codice: ~3.5 caratteri per token (più token per simboli e keywords)
    """

    @staticmethod
    def get_supported_extensions() -> list:
        """Restituisce lista estensioni supportate per il file dialog."""
        return list(SUPPORTED_EXTENSIONS.keys())

    @staticmethod
    def get_file_dialog_types() -> list:
        """Restituisce tipi file per tkinter filedialog."""
        return [
            ("File testo", "*.txt *.md *.log *.ini *.toml *.yaml *.yml"),
            ("Codice", "*.py *.js *.ts *.html *.css *.sql *.xml"),
            ("Dati", "*.csv *.json"),
            ("Tutti i file", "*.*"),
        ]

    @staticmethod
    def estimate_tokens(text: str, is_code: bool = False) -> int:
        """
        Stima numero token dal testo.
        Formula più aggressiva per codice (più simboli = più token).
        """
        if not text.strip():
            return 0
        chars_per_token = 3.5 if is_code else 4.5
        return max(1, int(len(text) / chars_per_token))

    @classmethod
    def load(cls, filepath: str) -> FileLoadResult:
        """
        Carica un file testo e restituisce contenuto con metadati.

        Args:
            filepath: Percorso assoluto al file

        Returns:
            FileLoadResult con contenuto e metadati
        """
        path = Path(filepath)

        # Verifica esistenza
        if not path.exists():
            return FileLoadResult(
                success=False,
                error_message=f"File non trovato: {filepath}"
            )

        # Verifica estensione
        ext = path.suffix.lower()
        file_type = SUPPORTED_EXTENSIONS.get(ext, "")
        if not file_type:
            return FileLoadResult(
                success=False,
                error_message=f"Formato non supportato: {ext}. Usa: {', '.join(SUPPORTED_EXTENSIONS.keys())}"
            )

        # Verifica dimensione
        file_size = path.stat().st_size
        if file_size > MAX_FILE_SIZE_BYTES:
            size_mb = file_size / (1024 * 1024)
            return FileLoadResult(
                success=False,
                error_message=f"File troppo grande: {size_mb:.1f}MB (massimo 5MB)"
            )

        # Carica contenuto
        content = cls._read_file(path)
        if content is None:
            return FileLoadResult(
                success=False,
                error_message=f"Errore lettura file: {path.name}"
            )

        # Formatta JSON per leggibilità
        if ext == ".json":
            content = cls._format_json(content)

        is_code = ext in {".py", ".js", ".ts", ".html", ".css", ".sql"}
        char_count = len(content)
        estimated_tokens = cls.estimate_tokens(content, is_code=is_code)

        logger.info(
            f"File caricato: {path.name} ({char_count} caratteri, ~{estimated_tokens} token)"
        )

        return FileLoadResult(
            success=True,
            content=content,
            filepath=path,
            file_type=file_type,
            char_count=char_count,
            estimated_tokens=estimated_tokens
        )

    @staticmethod
    def _read_file(path: Path) -> Optional[str]:
        """Legge file con fallback encoding UTF-8 → latin-1."""
        for encoding in ['utf-8', 'utf-8-sig', 'latin-1', 'cp1252']:
            try:
                return path.read_text(encoding=encoding)
            except (UnicodeDecodeError, LookupError):
                continue
            except Exception as e:
                logger.error(f"Errore lettura {path.name}: {e}")
                return None
        logger.error(f"Impossibile decodificare {path.name} con nessun encoding")
        return None

    @staticmethod
    def _format_json(content: str) -> str:
        """Formatta JSON per leggibilità, mantiene originale se parsing fallisce."""
        try:
            parsed = json.loads(content)
            return json.dumps(parsed, indent=2, ensure_ascii=False)
        except json.JSONDecodeError:
            return content

    @staticmethod
    def build_prompt_with_file(user_message: str, file_result: FileLoadResult) -> str:
        """
        Costruisce prompt combinando messaggio utente e contenuto file.

        Formato:
            [Istruzioni utente]

            --- FILE: nome.ext ---
            [contenuto file]
            --- FINE FILE ---
        """
        separator = f"--- FILE: {file_result.filename} ---"
        end_separator = "--- FINE FILE ---"

        return (
            f"{user_message}\n\n"
            f"{separator}\n"
            f"{file_result.content}\n"
            f"{end_separator}"
        )
