"""
OllamaManager: Gestisce la comunicazione con l'API Ollama.
Implementa BaseLLMManager per integrazione con il sistema multi-backend.
"""
import logging
import requests
import subprocess
import time
import json
from typing import Generator, Optional, Dict
from settings import OLLAMA_HOST, OLLAMA_API_ENDPOINT
from base_llm_manager import BaseLLMManager

logger = logging.getLogger(__name__)


class OllamaManager(BaseLLMManager):
    """
    Backend Ollama: gestisce modelli locali tramite API Ollama.
    Avvia automaticamente il servizio se non attivo.
    """

    def __init__(self):
        self.host = OLLAMA_HOST
        self.api_endpoint = OLLAMA_API_ENDPOINT
        self.is_running = False

    def check_service(self) -> bool:
        try:
            response = requests.get(self.host, timeout=2)
            self.is_running = response.status_code == 200
            logger.info("Servizio Ollama attivo")
            return True
        except requests.exceptions.RequestException as e:
            logger.warning(f"Servizio Ollama non raggiungibile: {e}")
            self.is_running = False
            return False

    def start_service(self) -> bool:
        if self.check_service():
            return True

        try:
            logger.info("Tentativo di avvio servizio Ollama...")
            subprocess.Popen(
                ["ollama", "serve"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, 'CREATE_NO_WINDOW') else 0
            )

            for _ in range(10):
                time.sleep(1)
                if self.check_service():
                    logger.info("Servizio Ollama avviato con successo")
                    return True

            logger.error("Timeout avvio servizio Ollama")
            return False

        except FileNotFoundError:
            logger.error("Ollama non trovato nel PATH.")
            return False
        except Exception as e:
            logger.error(f"Errore avvio Ollama: {e}")
            return False

    def get_available_models(self) -> list:
        if not self.is_running and not self.check_service():
            logger.error("Servizio Ollama non disponibile")
            return []

        try:
            response = requests.get(f"{self.api_endpoint}/tags", timeout=5)
            response.raise_for_status()
            models_data = response.json()
            models = [model["name"] for model in models_data.get("models", [])]
            logger.info(f"Trovati {len(models)} modelli Ollama disponibili")
            return models

        except requests.exceptions.RequestException as e:
            logger.error(f"Errore recupero modelli Ollama: {e}")
            return []
        except json.JSONDecodeError as e:
            logger.error(f"Errore parsing risposta modelli: {e}")
            return []

    def generate_stream(
        self,
        model: str,
        prompt: str,
        context: Optional[list] = None,
        temperature: float = 0.7,
        top_k: int = 40,
        top_p: float = 0.9,
        max_tokens: Optional[int] = None,
        num_ctx: Optional[int] = None
    ) -> Generator[tuple, None, None]:


        if not self.is_running and not self.check_service():
            yield ("ERRORE: Servizio Ollama non disponibile", {})
            return

        payload = {
            "model": model,
            "prompt": prompt,
            "stream": True,
            "options": {
                "temperature": temperature,
                "top_k": top_k,
                "top_p": top_p,
            }
        }

        if max_tokens is not None:
            payload["options"]["num_predict"] = max_tokens

        if num_ctx is not None:
            payload["options"]["num_ctx"] = num_ctx

        if context:
            payload["context"] = context

        import time as time_module
        start_time = time_module.time()
        chunk_count = 0

        try:
            logger.info(f"[Ollama] Generazione con modello {model}")

            response = requests.post(
                f"{self.api_endpoint}/generate",
                json=payload,
                stream=True,
                timeout=300
            )
            response.raise_for_status()

            for line in response.iter_lines():
                if line:
                    try:
                        chunk = json.loads(line)

                        if "response" in chunk:
                            chunk_text = chunk["response"]
                            chunk_count += 1
                            elapsed = time_module.time() - start_time
                            metrics = {
                                "chunk_number": chunk_count,
                                "elapsed_seconds": round(elapsed, 3),
                            }
                            yield (chunk_text, metrics)

                        if chunk.get("done", False):
                            if "context" in chunk:
                                self.last_context = chunk["context"]

                            final_metrics = {
                                "total_duration_ns": chunk.get("total_duration"),
                                "load_duration_ns": chunk.get("load_duration"),
                                "prompt_eval_count": chunk.get("prompt_eval_count"),
                                "prompt_eval_duration_ns": chunk.get("prompt_eval_duration"),
                                "eval_count": chunk.get("eval_count"),
                                "eval_duration_ns": chunk.get("eval_duration"),
                            }

                            if final_metrics["total_duration_ns"]:
                                final_metrics["total_duration_seconds"] = round(
                                    final_metrics["total_duration_ns"] / 1e9, 3
                                )

                            if final_metrics["eval_count"] and final_metrics["eval_duration_ns"]:
                                final_metrics["tokens_per_second"] = round(
                                    final_metrics["eval_count"] / (final_metrics["eval_duration_ns"] / 1e9), 2
                                )

                            self.last_metrics = final_metrics
                            logger.info(
                                f"[Ollama] Completato: {final_metrics.get('eval_count', 0)} token, "
                                f"{final_metrics.get('tokens_per_second', 0)} tok/s"
                            )

                    except json.JSONDecodeError as e:
                        logger.error(f"Errore parsing chunk Ollama: {e}")
                        continue

        except requests.exceptions.Timeout:
            yield ("\n\nERRORE: Timeout durante generazione", {})
        except requests.exceptions.RequestException as e:
            yield (f"\n\nERRORE: {str(e)}", {})
        except Exception as e:
            logger.error(f"Errore imprevisto Ollama: {e}")
            yield (f"\n\nERRORE: {str(e)}", {})

    def get_last_context(self) -> Optional[list]:
        return getattr(self, 'last_context', None)

    def get_last_metrics(self) -> Optional[Dict]:
        return getattr(self, 'last_metrics', None)

    def get_model_info(self, model_name: str) -> Optional[Dict]:
        try:
            response = requests.post(
                f"{self.api_endpoint}/show",
                json={"name": model_name},
                timeout=5
            )
            response.raise_for_status()
            data = response.json()
            return {
                "name": model_name,
                "modelfile": data.get("modelfile"),
                "parameters": data.get("parameters"),
                "template": data.get("template"),
                "details": data.get("details", {}),
                "modified_at": data.get("modified_at")
            }
        except requests.exceptions.RequestException as e:
            logger.error(f"Errore recupero info modello Ollama: {e}")
            return None
        except json.JSONDecodeError as e:
            logger.error(f"Errore parsing info modello: {e}")
            return None

    def clear_context(self):
        if hasattr(self, 'last_context'):
            del self.last_context
        if hasattr(self, 'last_metrics'):
            del self.last_metrics
        logger.info("[Ollama] Context e metriche puliti")


    def get_model_context_length(self, model_name: str) -> Optional[int]:
        try:
            response = requests.post(
                f"{self.api_endpoint}/show",
                json={"name": model_name},
                timeout=5
            )
            response.raise_for_status()
            data = response.json()
            # Ollama espone il context in model_info oppure nei parameters
            model_info = data.get("model_info", {})
            for key, val in model_info.items():
                if "context_length" in key:
                    return int(val)
            return None
        except Exception as e:
            logger.error(f"Errore recupero context length: {e}")
            return None