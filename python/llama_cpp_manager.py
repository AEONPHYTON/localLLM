"""
LlamaCppManager: Gestisce la comunicazione con llama.cpp server.

Fix critico Qwen3.6 thinking mode:
    llama.cpp con Qwen3.6 separa il ragionamento dalla risposta finale:
    - delta.reasoning_content  → token di thinking (blocco <think>)
    - delta.content            → token della risposta visibile

    La versione precedente leggeva solo delta.content, perdendo tutti i token
    di thinking e ricevendo content=null/empty per tutta la durata del thinking,
    risultando in risposta vuota nel JSON.

    Ora entrambi i campi vengono letti e distinti tramite callback di monitoraggio.
"""
import logging
import requests
import json
import time
from typing import Generator, Optional, Dict, Callable

from settings import LLAMACPP_HOST, LLAMACPP_API_ENDPOINT
from base_llm_manager import BaseLLMManager

logger = logging.getLogger(__name__)

# Fasi di generazione — usate dal pannello di monitoraggio
PHASE_IDLE = "idle"
PHASE_THINKING = "thinking"
PHASE_RESPONDING = "responding"
PHASE_DONE = "done"
PHASE_ERROR = "error"


class GenerationEvent:
    """
    Evento di generazione emesso chunk per chunk al callback di monitoraggio.
    Permette alla GUI di mostrare thinking e risposta separatamente.
    """

    def __init__(
        self,
        phase: str,
        chunk_text: str = "",
        tokens_so_far: int = 0,
        thinking_tokens: int = 0,
        response_tokens: int = 0,
        elapsed_seconds: float = 0.0,
        tokens_per_second: float = 0.0,
        finish_reason: Optional[str] = None,
        is_truncated: bool = False,
    ):
        self.phase = phase
        self.chunk_text = chunk_text
        self.tokens_so_far = tokens_so_far
        self.thinking_tokens = thinking_tokens
        self.response_tokens = response_tokens
        self.elapsed_seconds = elapsed_seconds
        self.tokens_per_second = tokens_per_second
        self.finish_reason = finish_reason
        self.is_truncated = is_truncated


class LlamaCppManager(BaseLLMManager):
    """
    Backend llama.cpp: gestisce modelli GGUF tramite llama.cpp server.

    Il server deve essere avviato prima dell'uso (start_qwen.bat o dalla GUI).
    Usa API OpenAI-compatibili su localhost:8080.

    Supporta callback opzionale per monitoraggio in tempo reale della generazione,
    inclusa distinzione tra fase thinking e fase risposta (Qwen3.6 thinking mode).
    """

    def __init__(self):
        self.host = LLAMACPP_HOST
        self.api_endpoint = LLAMACPP_API_ENDPOINT
        self.is_running = False
        self._last_metrics: Optional[Dict] = None
        # Callback opzionale: chiamato ad ogni evento di generazione
        # Firma: callback(event: GenerationEvent)
        self._generation_callback: Optional[Callable[[GenerationEvent], None]] = None

    def set_generation_callback(self, callback: Optional[Callable[[GenerationEvent], None]]):
        """
        Imposta callback per monitoraggio generazione in tempo reale.
        Chiamato ad ogni chunk con un GenerationEvent.
        Passare None per disabilitare.
        """
        self._generation_callback = callback

    def _emit(self, event: GenerationEvent):
        """Emette evento al callback se presente."""
        if self._generation_callback:
            try:
                self._generation_callback(event)
            except Exception as e:
                logger.debug(f"Errore callback monitoraggio: {e}")

    # =========================================================================
    # INTERFACCIA BaseLLMManager
    # =========================================================================

    def check_service(self) -> bool:
        try:
            response = requests.get(f"{self.host}/health", timeout=2)
            self.is_running = response.status_code == 200
            if self.is_running:
                logger.info("llama.cpp server attivo")
            return self.is_running
        except requests.exceptions.RequestException:
            logger.warning("llama.cpp server non raggiungibile su localhost:8080")
            self.is_running = False
            return False

    def start_service(self) -> bool:
        if self.check_service():
            return True
        logger.warning("llama.cpp server non attivo. Avvialo dalla GUI o con start_qwen.bat")
        return False

    def get_available_models(self) -> list:
        if not self.is_running and not self.check_service():
            return []
        try:
            response = requests.get(f"{self.api_endpoint}/models", timeout=5)
            response.raise_for_status()
            data = response.json()
            models = [m["id"] for m in data.get("data", [])]
            logger.info(f"[llama.cpp] Modello attivo: {models}")
            return models
        except requests.exceptions.RequestException as e:
            logger.error(f"Errore recupero modelli llama.cpp: {e}")
            return []
        except json.JSONDecodeError as e:
            logger.error(f"Errore parsing modelli llama.cpp: {e}")
            return []

    # def generate_stream(
    #     self,
    #     model: str,
    #     prompt: str,
    #     context: Optional[list] = None,
    #     temperature: float = 0.7,
    #     top_k: int = 40,
    #     top_p: float = 0.9,
    #     max_tokens: Optional[int] = None
    # ) -> Generator[tuple, None, None]:

    def generate_stream(
            self,
            model: str,
            prompt: str,
            context: Optional[list] = None,
            temperature: float = 0.7,
            top_k: int = 40,
            top_p: float = 0.9,
            max_tokens: Optional[int] = None,
            thinking_enabled: bool = True
    ) -> Generator[tuple, None, None]:
        """
        Genera risposta in streaming usando API OpenAI /v1/chat/completions.

        Gestione thinking mode Qwen3.6:
            I token di ragionamento arrivano in delta.reasoning_content.
            I token di risposta finale arrivano in delta.content.
            Il generatore yield solo i token di risposta finale (content),
            ma emette eventi di monitoraggio per entrambi tramite callback.

        Yields:
            tuple: (chunk_text, metrics) — solo token risposta finale,
                   non i token di thinking (che vanno nel pannello monitor)
        """
        if not self.is_running and not self.check_service():
            yield ("ERRORE: llama.cpp server non disponibile. Avvia il server dalla GUI.", {})
            return

        # payload = {
        #     "model": model,
        #     "messages": [{"role": "user", "content": prompt}],
        #     "stream": True,
        #     "temperature": temperature,
        #     "top_k": top_k,
        #     "top_p": top_p,
        #     "stream_options": {"include_usage": True},  # Richiede usage nel stream
        # }

        payload = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": True,
            "temperature": temperature,
            "top_k": top_k,
            "top_p": top_p,
            "stream_options": {"include_usage": True},
            "thinking": thinking_enabled,
        }

        if max_tokens is not None:
            payload["max_tokens"] = max_tokens

        start_time = time.time()
        thinking_token_count = 0
        response_token_count = 0
        last_usage = None
        last_finish_reason = None
        current_phase = PHASE_THINKING  # Qwen3.6 inizia sempre col thinking

        # Emetti evento di avvio
        self._emit(GenerationEvent(
            phase=PHASE_THINKING,
            tokens_so_far=0,
            elapsed_seconds=0.0,
        ))

        try:
            logger.info(f"[llama.cpp] Generazione con modello {model}")

            response = requests.post(
                f"{self.api_endpoint}/chat/completions",
                json=payload,
                stream=True,
                timeout=600  # 10 minuti — thinking mode può essere lento
            )
            response.raise_for_status()

            for line in response.iter_lines():
                if not line:
                    continue

                if isinstance(line, bytes):
                    line = line.decode('utf-8')

                if not line.startswith("data: "):
                    continue

                data_str = line[6:]

                if data_str == "[DONE]":
                    break

                try:
                    chunk = json.loads(data_str)

                    # Salva usage — arriva nell'ultimo chunk con stream_options
                    usage = chunk.get("usage")
                    if usage:
                        last_usage = usage

                    choices = chunk.get("choices", [])
                    if not choices:
                        continue

                    delta = choices[0].get("delta", {})

                    # --- THINKING TOKENS (reasoning_content) ---
                    # Qwen3.6: delta.reasoning_content contiene i token di ragionamento
                    thinking_text = delta.get("reasoning_content") or ""
                    if thinking_text:
                        thinking_token_count += 1
                        current_phase = PHASE_THINKING
                        elapsed = time.time() - start_time
                        tps = round(thinking_token_count / elapsed, 1) if elapsed > 0 else 0

                        self._emit(GenerationEvent(
                            phase=PHASE_THINKING,
                            chunk_text=thinking_text,
                            tokens_so_far=thinking_token_count + response_token_count,
                            thinking_tokens=thinking_token_count,
                            response_tokens=response_token_count,
                            elapsed_seconds=round(elapsed, 1),
                            tokens_per_second=tps,
                        ))
                        # I token di thinking NON vengono yield — non vanno nella risposta

                    # --- RESPONSE TOKENS (content) ---
                    response_text = delta.get("content") or ""
                    if response_text:
                        response_token_count += 1

                        # Prima volta che arriva content = transizione thinking → risposta
                        if current_phase == PHASE_THINKING:
                            current_phase = PHASE_RESPONDING
                            logger.info(
                                f"[llama.cpp] Thinking completato: {thinking_token_count} token. "
                                "Inizio risposta."
                            )

                        elapsed = time.time() - start_time
                        tps = round(response_token_count / elapsed, 1) if elapsed > 0 else 0

                        self._emit(GenerationEvent(
                            phase=PHASE_RESPONDING,
                            chunk_text=response_text,
                            tokens_so_far=thinking_token_count + response_token_count,
                            thinking_tokens=thinking_token_count,
                            response_tokens=response_token_count,
                            elapsed_seconds=round(elapsed, 1),
                            tokens_per_second=tps,
                        ))

                        yield (response_text, {
                            "chunk_number": response_token_count,
                            "elapsed_seconds": round(elapsed, 3),
                            "thinking_tokens": thinking_token_count,
                        })

                    # Traccia finish_reason
                    finish_reason = choices[0].get("finish_reason")
                    if finish_reason is not None:
                        last_finish_reason = finish_reason

                except json.JSONDecodeError as e:
                    logger.error(f"Errore parsing chunk llama.cpp: {e} | raw: {data_str[:100]}")
                    continue

            # --- METRICHE FINALI ---
            elapsed_total = time.time() - start_time

            # Usa usage se disponibile, altrimenti conta chunk
            total_tokens = (
                last_usage.get("completion_tokens", 0) if last_usage
                else thinking_token_count + response_token_count
            )

            tokens_per_second = (
                round(response_token_count / elapsed_total, 2)
                if elapsed_total > 0 and response_token_count > 0
                else None
            )

            is_truncated = last_finish_reason == "length"

            self._last_metrics = {
                "total_duration_seconds": round(elapsed_total, 3),
                "eval_count": response_token_count,
                "thinking_token_count": thinking_token_count,
                "total_tokens_including_thinking": total_tokens,
                "tokens_per_second": tokens_per_second,
                "prompt_eval_count": last_usage.get("prompt_tokens") if last_usage else None,
                "finish_reason": last_finish_reason or "unknown",
                "truncated": is_truncated,
            }

            # Emetti evento finale
            self._emit(GenerationEvent(
                phase=PHASE_DONE,
                tokens_so_far=total_tokens,
                thinking_tokens=thinking_token_count,
                response_tokens=response_token_count,
                elapsed_seconds=round(elapsed_total, 1),
                tokens_per_second=tokens_per_second or 0.0,
                finish_reason=last_finish_reason,
                is_truncated=is_truncated,
            ))

            if is_truncated:
                logger.warning(
                    f"[llama.cpp] TRONCATO: context esaurita. "
                    f"Thinking: {thinking_token_count} tok, Risposta: {response_token_count} tok. "
                    "Aumenta -c nel server."
                )
            else:
                logger.info(
                    f"[llama.cpp] Completato — "
                    f"Thinking: {thinking_token_count} tok | "
                    f"Risposta: {response_token_count} tok | "
                    f"{tokens_per_second} tok/s | "
                    f"{round(elapsed_total, 1)}s totali"
                )

        except requests.exceptions.Timeout:
            self._emit(GenerationEvent(phase=PHASE_ERROR, chunk_text="Timeout"))
            yield ("\n\nERRORE: Timeout durante generazione (>10 min)", {})
        except requests.exceptions.RequestException as e:
            self._emit(GenerationEvent(phase=PHASE_ERROR, chunk_text=str(e)))
            yield (f"\n\nERRORE connessione: {str(e)}", {})
        except Exception as e:
            logger.error(f"Errore imprevisto llama.cpp: {e}", exc_info=True)
            self._emit(GenerationEvent(phase=PHASE_ERROR, chunk_text=str(e)))
            yield (f"\n\nERRORE: {str(e)}", {})

    def get_last_context(self) -> Optional[list]:
        return None

    def get_last_metrics(self) -> Optional[Dict]:
        return self._last_metrics

    def get_model_info(self, model_name: str) -> Optional[Dict]:
        if not self.is_running and not self.check_service():
            return None
        try:
            response = requests.get(f"{self.api_endpoint}/models", timeout=5)
            response.raise_for_status()
            data = response.json()
            for model in data.get("data", []):
                if model.get("id") == model_name:
                    return {"name": model_name, "details": model, "backend": "llamacpp"}
            return {"name": model_name, "backend": "llamacpp"}
        except requests.exceptions.RequestException as e:
            logger.error(f"Errore recupero info modello llama.cpp: {e}")
            return None

    def clear_context(self):
        self._last_metrics = None
        logger.info("[llama.cpp] Metriche pulite (context gestito internamente dal server)")
