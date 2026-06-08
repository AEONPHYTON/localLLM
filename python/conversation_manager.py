"""
ConversationManager: Gestisce lo storico della conversazione.
Mantiene memoria di messaggi/risposte con timestamp e metadati scientifici completi.
"""
import logging
import uuid
import platform
import sys
import hashlib
import time
from datetime import datetime
from typing import List, Dict, Optional, Any
from settings import TIMESTAMP_FORMAT, TIMESTAMP_DISPLAY_FORMAT

logger = logging.getLogger(__name__)


class Message:
    """
    Rappresenta un singolo messaggio nella conversazione.
    Può essere un messaggio utente o una risposta del modello.
    Include metadati scientifici completi per riproducibilità.
    """

    def __init__(
            self,
            role: str,
            content: str,
            timestamp: Optional[datetime] = None,
            message_id: Optional[str] = None
    ):
        """
        Args:
            role: 'user' o 'assistant'
            content: Testo del messaggio
            timestamp: Timestamp creazione (default: now)
            message_id: ID univoco messaggio (default: auto-generato)
        """
        self.role = role
        self.content = content
        self.timestamp = timestamp or datetime.now()
        self.message_id = message_id or f"msg-{uuid.uuid4().hex[:12]}"

        # Metadati scientifici
        self.character_count = len(content)
        self.word_count = len(content.split())
        self.checksum = self._calculate_checksum(content)

        # Metriche performance (compilate dopo generazione)
        self.generation_params: Optional[Dict] = None
        self.performance_metrics: Optional[Dict] = None
        self.token_count: Optional[int] = None

    def _calculate_checksum(self, text: str) -> str:
        """Calcola SHA256 del contenuto per validazione."""
        return hashlib.sha256(text.encode('utf-8')).hexdigest()

    def set_generation_params(self, params: Dict):
        """Imposta parametri usati per generazione (solo assistant)."""
        self.generation_params = params

    def set_performance_metrics(self, metrics: Dict):
        """Imposta metriche performance (solo assistant)."""
        self.performance_metrics = metrics

    def set_token_count(self, count: int):
        """Imposta conteggio token."""
        self.token_count = count

    # def to_dict(self) -> Dict:
    #     """Converte messaggio in dizionario con metadati scientifici completi."""
    #     data = {
    #         "message_id": self.message_id,
    #         "role": self.role,
    #         "content": self.content,
    #         "timestamp": self.timestamp.strftime(TIMESTAMP_FORMAT),
    #         "timestamp_iso": self.timestamp.isoformat(),
    #         "timestamp_unix": int(self.timestamp.timestamp()),
    #         "metadata": {
    #             "character_count": self.character_count,
    #             "word_count": self.word_count,
    #             "checksum_sha256": self.checksum
    #         }
    #     }
    #
    #     # Aggiungi token count se disponibile
    #     if self.token_count is not None:
    #         data["metadata"]["token_count"] = self.token_count
    #
    #     # Aggiungi parametri generazione per assistant
    #     if self.role == "assistant" and self.generation_params:
    #         data["generation_params"] = self.generation_params
    #
    #     # Aggiungi metriche performance per assistant
    #     if self.role == "assistant" and self.performance_metrics:
    #         data["performance_metrics"] = self.performance_metrics
    #
    #     return data

    def to_dict(self) -> Dict:
        """Converte messaggio in dizionario con metadati scientifici completi."""
        data = {
            "message_id": self.message_id,
            "role": self.role,
            "content": self.content,
            "timestamp": self.timestamp.strftime(TIMESTAMP_FORMAT),
            "timestamp_iso": self.timestamp.isoformat(),
            "timestamp_unix": int(self.timestamp.timestamp()),
            "metadata": {
                "character_count": self.character_count,
                "word_count": self.word_count,
                "checksum_sha256": self.checksum
            }
        }

        # Aggiungi token count se disponibile
        if self.token_count is not None:
            data["metadata"]["token_count"] = self.token_count

        # Aggiungi parametri generazione per assistant
        if self.role == "assistant" and self.generation_params:
            data["generation_params"] = self.generation_params

        # Aggiungi metriche performance per assistant
        if self.role == "assistant" and self.performance_metrics:
            data["performance_metrics"] = self.performance_metrics

        # Aggiungi metriche difficoltà per assistant
        if self.role == "assistant" and hasattr(self, 'difficulty_metrics'):
            data["difficulty_metrics"] = self.difficulty_metrics

        return data

    def get_display_timestamp(self) -> str:
        """Restituisce timestamp formattato per visualizzazione."""
        return self.timestamp.strftime(TIMESTAMP_DISPLAY_FORMAT)

    def __repr__(self) -> str:
        return f"Message(id={self.message_id}, role={self.role}, timestamp={self.get_display_timestamp()})"

    def set_difficulty_metrics(self, difficulty_metrics: Dict):
        """Imposta metriche di difficoltà computazionale."""
        self.difficulty_metrics = difficulty_metrics


class ConversationManager:
    """
    Gestisce l'intera conversazione con storico messaggi e metadati scientifici completi.

    Pattern Repository: Centralizza accesso e gestione dei dati conversazione.
    Separazione tra logica business e persistenza dati.

    Include tracciamento completo per riproducibilità scientifica.
    """

    def __init__(self, title: Optional[str] = None):
        """
        Args:
            title: Titolo conversazione (opzionale)
        """
        self.title = title or self._generate_default_title()
        self.messages: List[Message] = []
        self.model_name: Optional[str] = None
        self.created_at = datetime.now()

        # UUID univoco conversazione
        self.conversation_id = str(uuid.uuid4())
        self.version = "2.0"  # Versione formato JSON con metadati scientifici

        # Parametri LLM usati
        self.temperature: Optional[float] = None
        self.top_k: Optional[int] = None
        self.top_p: Optional[float] = None
        self.max_tokens: Optional[int] = None

        # Metadati sistema
        self.system_info = self._collect_system_info()

        # Annotazioni scientifiche
        self.annotations = {
            "experiment_id": None,
            "hypothesis": None,
            "notes": None,
            "tags": [],
            "researcher": None
        }

        # Metriche aggregate
        self.total_duration_seconds: Optional[float] = None
        self.total_tokens_generated: Optional[int] = None

        # Dettagli modello completi
        self.model_details: Optional[Dict] = None

        logger.info(f"Nuova conversazione creata: {self.title} (ID: {self.conversation_id})")

    @staticmethod
    def _collect_system_info() -> Dict[str, Any]:
        """Raccoglie informazioni sistema per riproducibilità."""
        try:
            import psutil
            import subprocess

            # Tenta di ottenere versione Ollama
            ollama_version = "unknown"
            try:
                result = subprocess.run(
                    ["ollama", "--version"],
                    capture_output=True,
                    text=True,
                    timeout=2
                )
                if result.returncode == 0:
                    ollama_version = result.stdout.strip()
            except:
                pass

            # Info GPU se disponibile
            gpu_info = "unknown"
            try:
                import GPUtil
                gpus = GPUtil.getGPUs()
                if gpus:
                    gpu = gpus[0]
                    gpu_info = f"{gpu.name} ({gpu.memoryTotal}MB)"
            except:
                # Fallback senza GPUtil
                gpu_info = "GPU info not available (install gputil for details)"

            return {
                "os": platform.system(),
                "os_version": platform.version(),
                "os_release": platform.release(),
                "python_version": sys.version,
                "python_implementation": platform.python_implementation(),
                "architecture": platform.machine(),
                "processor": platform.processor(),
                "ollama_version": ollama_version,
                "gpu": gpu_info,
                "ram_total_gb": round(psutil.virtual_memory().total / (1024**3), 2),
                "ram_available_gb": round(psutil.virtual_memory().available / (1024**3), 2),
                "cpu_count": psutil.cpu_count(),
                "timestamp_collection": datetime.now().isoformat()
            }
        except ImportError:
            # Fallback se psutil non disponibile
            return {
                "os": platform.system(),
                "os_version": platform.version(),
                "python_version": sys.version,
                "architecture": platform.machine(),
                "note": "Install psutil for detailed system metrics"
            }

    @staticmethod
    def _generate_default_title() -> str:
        """Genera titolo di default con timestamp."""
        timestamp = datetime.now().strftime(TIMESTAMP_FORMAT)
        return f"conversazione_{timestamp}"

    def set_model(self, model_name: str):
        """Imposta il modello utilizzato nella conversazione."""
        self.model_name = model_name
        logger.debug(f"Modello impostato: {model_name}")

    def set_model_details(self, details: Dict):
        """
        Imposta dettagli completi del modello.

        Args:
            details: Dizionario con info modello (size, quantization, hash, etc)
        """
        self.model_details = details
        logger.debug(f"Dettagli modello salvati: {details.get('name', 'unknown')}")

    def set_parameters(
            self,
            temperature: float,
            top_k: int,
            top_p: float,
            max_tokens: Optional[int] = None
    ):
        """
        Imposta parametri LLM per la conversazione.

        Args:
            temperature: Temperatura sampling
            top_k: Top-K sampling
            top_p: Top-P sampling
            max_tokens: Max token per risposta (opzionale)
        """
        self.temperature = temperature
        self.top_k = top_k
        self.top_p = top_p
        self.max_tokens = max_tokens
        logger.debug(f"Parametri impostati: T={temperature}, K={top_k}, P={top_p}")

    def set_annotations(
            self,
            experiment_id: Optional[str] = None,
            hypothesis: Optional[str] = None,
            notes: Optional[str] = None,
            tags: Optional[List[str]] = None,
            researcher: Optional[str] = None
    ):
        """
        Imposta annotazioni scientifiche per la conversazione.

        Args:
            experiment_id: ID esperimento
            hypothesis: Ipotesi testata
            notes: Note aggiuntive
            tags: Tag categorizzazione
            researcher: Nome ricercatore
        """
        if experiment_id:
            self.annotations["experiment_id"] = experiment_id
        if hypothesis:
            self.annotations["hypothesis"] = hypothesis
        if notes:
            self.annotations["notes"] = notes
        if tags:
            self.annotations["tags"] = tags
        if researcher:
            self.annotations["researcher"] = researcher

        logger.debug(f"Annotazioni aggiornate: {self.annotations}")

    def add_user_message(self, content: str) -> Message:
        """
        Aggiunge messaggio utente allo storico.

        Args:
            content: Testo del messaggio

        Returns:
            Message: Oggetto messaggio creato
        """
        message = Message(role="user", content=content)
        self.messages.append(message)
        logger.info(f"Messaggio utente aggiunto ({len(content)} caratteri, ID: {message.message_id})")
        return message

    def add_assistant_message(
            self,
            content: str,
            generation_params: Optional[Dict] = None,
            performance_metrics: Optional[Dict] = None,
            token_count: Optional[int] = None
    ) -> Message:
        """
        Aggiunge risposta assistant allo storico con metadati completi.

        Args:
            content: Testo della risposta
            generation_params: Parametri usati per generazione
            performance_metrics: Metriche performance
            token_count: Numero token generati

        Returns:
            Message: Oggetto messaggio creato
        """
        message = Message(role="assistant", content=content)

        if generation_params:
            message.set_generation_params(generation_params)

        if performance_metrics:
            message.set_performance_metrics(performance_metrics)

        if token_count:
            message.set_token_count(token_count)

        self.messages.append(message)
        logger.info(f"Risposta assistant aggiunta ({len(content)} caratteri, ID: {message.message_id})")
        return message

    def get_messages_count(self) -> int:
        """Restituisce numero totale messaggi."""
        return len(self.messages)

    def get_conversation_text(self, include_timestamps: bool = True) -> str:
        """
        Genera rappresentazione testuale della conversazione.

        Args:
            include_timestamps: Se True include timestamp per ogni messaggio

        Returns:
            str: Conversazione formattata come testo

        Note:
            Usato per visualizzazione GUI e per export TXT.
        """
        lines = []

        for message in self.messages:
            if include_timestamps:
                timestamp_str = message.get_display_timestamp()
                lines.append(f"[{timestamp_str}]")

            if message.role == "user":
                lines.append(f"Messaggio: {message.content}")
            else:
                lines.append(f"Risposta: {message.content}")

            lines.append("")  # Riga vuota tra messaggi

        return "\n".join(lines)

    def to_dict(self) -> Dict:
        """
        Converte conversazione in dizionario con metadati scientifici COMPLETI.

        Returns:
            Dict: Dizionario con tutti i metadati conversazione

        Note:
            Formato completo per documentazione scientifica:
            - Identificazione univoca
            - Sistema e ambiente
            - Modello con dettagli tecnici
            - Parametri e configurazioni
            - Messaggi con metadati individuali
            - Metriche aggregate
            - Annotazioni ricerca
            - Informazioni riproducibilità
        """
        # Calcola metriche aggregate
        total_user_messages = sum(1 for m in self.messages if m.role == "user")
        total_assistant_messages = sum(1 for m in self.messages if m.role == "assistant")

        total_chars_user = sum(m.character_count for m in self.messages if m.role == "user")
        total_chars_assistant = sum(m.character_count for m in self.messages if m.role == "assistant")

        total_words_user = sum(m.word_count for m in self.messages if m.role == "user")
        total_words_assistant = sum(m.word_count for m in self.messages if m.role == "assistant")

        # Calcola durata totale se ci sono messaggi
        duration_seconds = None
        if len(self.messages) >= 2:
            duration_seconds = (
                    self.messages[-1].timestamp - self.messages[0].timestamp
            ).total_seconds()

        return {
            # ========== IDENTIFICAZIONE ==========
            "conversation_id": self.conversation_id,
            "version": self.version,
            "title": self.title,

            # ========== TIMESTAMP ==========
            "created_at": self.created_at.strftime(TIMESTAMP_FORMAT),
            "created_at_iso": self.created_at.isoformat(),
            "created_at_unix": int(self.created_at.timestamp()),
            "duration_seconds": duration_seconds,

            # ========== SISTEMA ==========
            "system_info": self.system_info,

            # ========== MODELLO ==========
            "model": {
                "name": self.model_name,
                "details": self.model_details if self.model_details else {
                    "note": "Model details not available - set via set_model_details()"
                }
            },

            # ========== PARAMETRI LLM ==========
            "llm_parameters": {
                "temperature": self.temperature,
                "top_k": self.top_k,
                "top_p": self.top_p,
                "max_tokens": self.max_tokens,
                "note": "These are default parameters - each message may override them"
            },

            # ========== MESSAGGI ==========
            "messages": [msg.to_dict() for msg in self.messages],

            # ========== STATISTICHE MESSAGGI ==========
            "message_statistics": {
                "total_messages": len(self.messages),
                "user_messages": total_user_messages,
                "assistant_messages": total_assistant_messages,
                "user_characters": total_chars_user,
                "assistant_characters": total_chars_assistant,
                "user_words": total_words_user,
                "assistant_words": total_words_assistant,
                "avg_user_message_length": round(total_chars_user / total_user_messages, 2) if total_user_messages > 0 else 0,
                "avg_assistant_message_length": round(total_chars_assistant / total_assistant_messages, 2) if total_assistant_messages > 0 else 0
            },

            # ========== METRICHE AGGREGATE ==========
            "aggregate_metrics": {
                "total_duration_seconds": self.total_duration_seconds,
                "total_tokens_generated": self.total_tokens_generated,
                "avg_tokens_per_second": round(
                    self.total_tokens_generated / self.total_duration_seconds, 2
                ) if self.total_tokens_generated and self.total_duration_seconds else None
            },

            # ========== ANNOTAZIONI SCIENTIFICHE ==========
            "annotations": self.annotations,

            # ========== RIPRODUCIBILITÀ ==========
            "reproducibility": {
                "conversation_checksum": self._calculate_conversation_checksum(),
                "export_timestamp": datetime.now().isoformat(),
                "format_version": self.version,
                "note": "To reproduce: use same model, parameters, and system configuration"
            },

            # ========== METADATA EXPORT ==========
            "export_metadata": {
                "exported_by": "Local LLM GUI v2.0",
                "export_format": "scientific_json",
                "schema_version": "2.0.0",
                "documentation": "https://github.com/user/local-llm-gui"
            }
        }

    def _calculate_conversation_checksum(self) -> str:
        """Calcola checksum dell'intera conversazione per validazione."""
        conversation_text = "\n".join([
            f"{m.role}:{m.content}" for m in self.messages
        ])
        return hashlib.sha256(conversation_text.encode('utf-8')).hexdigest()

    def clear(self):
        """
        Pulisce completamente la conversazione.
        Mantiene solo titolo e parametri, rimuove tutti i messaggi.
        """
        self.messages.clear()
        logger.info(f"Conversazione '{self.title}' pulita")

    def is_empty(self) -> bool:
        """Verifica se la conversazione è vuota."""
        return len(self.messages) == 0

    def get_last_user_message(self) -> Optional[str]:
        """
        Recupera ultimo messaggio utente.
        Utile per re-submit o debugging.

        Returns:
            str: Contenuto ultimo messaggio utente o None
        """
        for message in reversed(self.messages):
            if message.role == "user":
                return message.content
        return None

    def get_summary(self) -> str:
        """
        Genera summary conversazione per logging/debug.

        Returns:
            str: Summary con info principali
        """
        user_msgs = sum(1 for m in self.messages if m.role == "user")
        assistant_msgs = sum(1 for m in self.messages if m.role == "assistant")

        return (
            f"Conversazione: {self.title}\n"
            f"ID: {self.conversation_id}\n"
            f"Modello: {self.model_name}\n"
            f"Messaggi utente: {user_msgs}\n"
            f"Risposte assistant: {assistant_msgs}\n"
            f"Totale messaggi: {len(self.messages)}\n"
            f"Parametri: T={self.temperature}, K={self.top_k}, P={self.top_p}"
        )