"""
LLMManagerFactory: Istanzia il backend LLM corretto in base alla configurazione.

Pattern Factory: centralizza la creazione degli oggetti manager.
MainWindow chiama solo la factory — non sa quali classi concrete esistono.
Aggiungere un nuovo backend = aggiungere un case qui, zero modifiche altrove.
"""
import logging
from typing import Optional
from base_llm_manager import BaseLLMManager

logger = logging.getLogger(__name__)

# Costanti backend — evita stringhe magiche sparse nel codice
BACKEND_OLLAMA = "ollama"
BACKEND_LLAMACPP = "llamacpp"


class LLMManagerFactory:
    """
    Factory per la creazione dei manager LLM.

    Uso:
        manager = LLMManagerFactory.create("ollama")
        manager = LLMManagerFactory.create("llamacpp")
    """

    # Cache delle istanze: un manager per backend (evita istanziazioni multiple)
    _instances: dict = {}

    @classmethod
    def create(cls, backend: str) -> Optional[BaseLLMManager]:
        """
        Restituisce il manager per il backend richiesto.
        Le istanze vengono cachate — stesso backend = stessa istanza.

        Args:
            backend: "ollama" o "llamacpp"

        Returns:
            BaseLLMManager: istanza del manager, o None se backend sconosciuto
        """
        backend = backend.lower().strip()

        # Restituisce istanza cached se già creata
        if backend in cls._instances:
            return cls._instances[backend]

        manager = cls._create_new(backend)

        if manager is not None:
            cls._instances[backend] = manager

        return manager

    @classmethod
    def _create_new(cls, backend: str) -> Optional[BaseLLMManager]:
        """Crea una nuova istanza del manager richiesto."""
        if backend == BACKEND_OLLAMA:
            from ollama_manager import OllamaManager
            logger.info("Factory: creato OllamaManager")
            return OllamaManager()

        elif backend == BACKEND_LLAMACPP:
            from llama_cpp_manager import LlamaCppManager
            logger.info("Factory: creato LlamaCppManager")
            return LlamaCppManager()

        else:
            logger.error(f"Factory: backend sconosciuto '{backend}'. Usa 'ollama' o 'llamacpp'.")
            return None

    @classmethod
    def clear_cache(cls):
        """Svuota la cache delle istanze. Utile per i test."""
        cls._instances.clear()

    @classmethod
    def get_supported_backends(cls) -> list:
        """Restituisce lista dei backend supportati."""
        return [BACKEND_OLLAMA, BACKEND_LLAMACPP]
