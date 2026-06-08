"""
BaseLLMManager: Interfaccia astratta comune per tutti i backend LLM.

Pattern Strategy: definisce il contratto che OllamaManager e LlamaCppManager
devono rispettare. MainWindow dipende da questa astrazione, non dalle
implementazioni concrete — rispetta Dependency Inversion (SOLID).
"""
from abc import ABC, abstractmethod
from typing import Generator, Optional, Dict


class BaseLLMManager(ABC):
    """
    Contratto comune per tutti i backend LLM.
    Ogni backend (Ollama, llama.cpp) implementa questi metodi.
    """

    @abstractmethod
    def check_service(self) -> bool:
        """Verifica se il servizio backend è attivo."""
        pass

    @abstractmethod
    def start_service(self) -> bool:
        """
        Avvia il servizio se non è attivo.
        Per llama.cpp restituisce True solo se già attivo
        (il server va avviato manualmente con start_qwen.bat).
        """
        pass

    @abstractmethod
    def get_available_models(self) -> list:
        """Restituisce lista nomi modelli disponibili sul backend."""
        pass

    @abstractmethod
    def generate_stream(
        self,
        model: str,
        prompt: str,
        context: Optional[list],
        temperature: float,
        top_k: int,
        top_p: float,
        max_tokens: Optional[int],
        thinking_enabled: bool = True
    ) -> Generator[tuple, None, None]:
        """
        Genera risposta in streaming.
        Yields: tuple (chunk_text: str, metrics: dict)
        """
        pass

    @abstractmethod
    def get_last_context(self) -> Optional[list]:
        """Restituisce l'ultimo context conversazione."""
        pass

    @abstractmethod
    def get_last_metrics(self) -> Optional[Dict]:
        """Restituisce metriche dell'ultima generazione."""
        pass

    @abstractmethod
    def get_model_info(self, model_name: str) -> Optional[Dict]:
        """Restituisce informazioni dettagliate su un modello."""
        pass

    @abstractmethod
    def clear_context(self):
        """Pulisce context e metriche salvati."""
        pass
