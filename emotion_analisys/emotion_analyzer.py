"""
EmotionAnalyzer: Analisi emotiva multi-modello per validazione stimoli sperimentali.

Pipeline:
1. Testo italiano originale → traduzione EN (MarianMT)
2. Testo EN → Hartmann (7 classi Ekman) + GoEmotions (28 classi granulari)
3. Testo IT → FEEL-IT (4 classi, validazione cross-linguistica)
4. Export JSON strutturato per documentazione scientifica

Modelli utilizzati:
- Helsinki-NLP/opus-mt-it-en (traduzione IT→EN)
- j-hartmann/emotion-english-distilroberta-base (Ekman 6+neutral)
- SamLowe/roberta-base-go_emotions (GoEmotions 28 classi)
- MilaNLProc/feel-it-italian-emotion (FEEL-IT 4 classi IT)
"""
import logging
import json
import hashlib
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any

logger = logging.getLogger(__name__)


class EmotionAnalyzer:
    """
    Analizzatore emotivo multi-modello.

    Carica i modelli on-demand (lazy loading) per evitare consumo
    VRAM inutile. Ogni modello viene caricato solo al primo utilizzo.

    Pattern Strategy: ogni modello di analisi è intercambiabile
    e indipendente dagli altri.
    """

    # Identificativi modelli HuggingFace
    MODEL_TRANSLATOR = "Helsinki-NLP/opus-mt-it-en"
    MODEL_HARTMANN = "j-hartmann/emotion-english-distilroberta-base"
    MODEL_GOEMOTIONS = "SamLowe/roberta-base-go_emotions"
    MODEL_FEELIT = "MilaNLProc/feel-it-italian-emotion"

    # Mapping categorie Ekman per GoEmotions (28 → 7)
    GOEMOTIONS_TO_EKMAN = {
        "anger": "anger", "annoyance": "anger", "disapproval": "anger",
        "disgust": "disgust",
        "fear": "fear", "nervousness": "fear",
        "joy": "joy", "amusement": "joy", "excitement": "joy",
        "love": "joy", "desire": "joy", "optimism": "joy",
        "pride": "joy", "admiration": "joy", "relief": "joy",
        "gratitude": "joy", "caring": "joy",
        "sadness": "sadness", "disappointment": "sadness",
        "grief": "sadness", "remorse": "sadness",
        "embarrassment": "sadness",
        "surprise": "surprise", "realization": "surprise",
        "curiosity": "surprise", "confusion": "surprise",
        "neutral": "neutral", "approval": "neutral",
    }

    def __init__(self, device: str = "auto"):
        """
        Args:
            device: 'auto', 'cuda', 'cpu'. Auto seleziona CUDA se disponibile.
        """
        self._device = self._resolve_device(device)
        self._translator = None
        self._tokenizer_translator = None
        self._pipe_hartmann = None
        self._pipe_goemotions = None
        self._pipe_feelit = None
        self._models_loaded: Dict[str, bool] = {
            "translator": False,
            "hartmann": False,
            "goemotions": False,
            "feelit": False,
        }

        logger.info(f"EmotionAnalyzer inizializzato (device: {self._device})")

    @staticmethod
    def _resolve_device(device: str) -> str:
        """Determina device ottimale per inferenza."""
        if device != "auto":
            return device
        try:
            import torch
            if torch.cuda.is_available():
                gpu_name = torch.cuda.get_device_name(0)
                vram_gb = torch.cuda.get_device_properties(0).total_mem / (1024**3)
                logger.info(f"CUDA disponibile: {gpu_name} ({vram_gb:.1f} GB)")
                return "cuda"
        except ImportError:
            pass
        logger.info("CUDA non disponibile, utilizzo CPU")
        return "cpu"

    # ==================== LAZY LOADING MODELLI ====================

    def load_translator(self) -> bool:
        """Carica modello di traduzione IT→EN."""
        if self._models_loaded["translator"]:
            return True
        try:
            from transformers import MarianMTModel, MarianTokenizer

            logger.info(f"Caricamento traduttore: {self.MODEL_TRANSLATOR}")
            self._tokenizer_translator = MarianTokenizer.from_pretrained(
                self.MODEL_TRANSLATOR
            )
            self._translator = MarianMTModel.from_pretrained(
                self.MODEL_TRANSLATOR
            )
            if self._device == "cuda":
                self._translator = self._translator.to("cuda")

            self._models_loaded["translator"] = True
            logger.info("Traduttore caricato con successo")
            return True

        except Exception as e:
            logger.error(f"Errore caricamento traduttore: {e}")
            return False

    def load_hartmann(self) -> bool:
        """Carica modello Hartmann (Ekman 7 classi)."""
        if self._models_loaded["hartmann"]:
            return True
        try:
            from transformers import pipeline

            logger.info(f"Caricamento Hartmann: {self.MODEL_HARTMANN}")
            device_idx = 0 if self._device == "cuda" else -1
            self._pipe_hartmann = pipeline(
                "text-classification",
                model=self.MODEL_HARTMANN,
                return_all_scores=True,
                device=device_idx,
            )
            self._models_loaded["hartmann"] = True
            logger.info("Hartmann caricato con successo")
            return True

        except Exception as e:
            logger.error(f"Errore caricamento Hartmann: {e}")
            return False

    def load_goemotions(self) -> bool:
        """Carica modello GoEmotions (28 classi granulari)."""
        if self._models_loaded["goemotions"]:
            return True
        try:
            from transformers import pipeline

            logger.info(f"Caricamento GoEmotions: {self.MODEL_GOEMOTIONS}")
            device_idx = 0 if self._device == "cuda" else -1
            self._pipe_goemotions = pipeline(
                "text-classification",
                model=self.MODEL_GOEMOTIONS,
                top_k=None,
                device=device_idx,
            )
            self._models_loaded["goemotions"] = True
            logger.info("GoEmotions caricato con successo")
            return True

        except Exception as e:
            logger.error(f"Errore caricamento GoEmotions: {e}")
            return False

    def load_feelit(self) -> bool:
        """Carica modello FEEL-IT (4 classi italiano)."""
        if self._models_loaded["feelit"]:
            return True
        try:
            from transformers import pipeline

            logger.info(f"Caricamento FEEL-IT: {self.MODEL_FEELIT}")
            device_idx = 0 if self._device == "cuda" else -1
            self._pipe_feelit = pipeline(
                "text-classification",
                model=self.MODEL_FEELIT,
                top_k=None,
                device=device_idx,
            )
            self._models_loaded["feelit"] = True
            logger.info("FEEL-IT caricato con successo")
            return True

        except Exception as e:
            logger.error(f"Errore caricamento FEEL-IT: {e}")
            return False

    def load_all_models(self) -> Dict[str, bool]:
        """
        Carica tutti i modelli. Restituisce stato caricamento per ognuno.

        Returns:
            Dict con chiave modello e valore bool successo
        """
        results = {
            "translator": self.load_translator(),
            "hartmann": self.load_hartmann(),
            "goemotions": self.load_goemotions(),
            "feelit": self.load_feelit(),
        }
        loaded = sum(1 for v in results.values() if v)
        logger.info(f"Modelli caricati: {loaded}/4")
        return results

    def get_loaded_models(self) -> Dict[str, bool]:
        """Restituisce stato corrente dei modelli."""
        return self._models_loaded.copy()

    # ==================== TRADUZIONE ====================

    def translate_it_to_en(self, text: str) -> Optional[str]:
        """
        Traduce testo italiano in inglese.

        Args:
            text: Testo italiano da tradurre

        Returns:
            Traduzione inglese o None se errore
        """
        if not self._models_loaded["translator"]:
            if not self.load_translator():
                return None
        try:
            inputs = self._tokenizer_translator(
                text, return_tensors="pt", padding=True, truncation=True,
                max_length=512
            )
            if self._device == "cuda":
                inputs = {k: v.to("cuda") for k, v in inputs.items()}

            translated = self._translator.generate(**inputs)
            result = self._tokenizer_translator.decode(
                translated[0], skip_special_tokens=True
            )
            logger.info(f"Traduzione completata: {len(text)} → {len(result)} chars")
            return result

        except Exception as e:
            logger.error(f"Errore traduzione: {e}")
            return None

    # ==================== ANALISI EMOTIVA ====================

    def analyze_hartmann(self, text_en: str) -> Optional[Dict[str, float]]:
        """
        Analisi Hartmann: 7 classi Ekman su testo inglese.

        Args:
            text_en: Testo inglese

        Returns:
            Dict {emozione: probabilità} ordinato per probabilità decrescente
        """
        if not self._models_loaded["hartmann"]:
            if not self.load_hartmann():
                return None
        try:
            results = self._pipe_hartmann(text_en)
            # Pipeline restituisce lista di liste di dict
            scores = {r["label"]: round(r["score"], 4) for r in results[0]}
            # Ordina per score decrescente
            sorted_scores = dict(
                sorted(scores.items(), key=lambda x: x[1], reverse=True)
            )
            logger.debug(f"Hartmann top: {list(sorted_scores.items())[:3]}")
            return sorted_scores

        except Exception as e:
            logger.error(f"Errore analisi Hartmann: {e}")
            return None

    def analyze_goemotions(self, text_en: str) -> Optional[Dict[str, float]]:
        """
        Analisi GoEmotions: 28 classi granulari su testo inglese.

        Args:
            text_en: Testo inglese

        Returns:
            Dict {emozione: probabilità} ordinato per probabilità decrescente
        """
        if not self._models_loaded["goemotions"]:
            if not self.load_goemotions():
                return None
        try:
            results = self._pipe_goemotions(text_en)
            scores = {r["label"]: round(r["score"], 4) for r in results[0]}
            sorted_scores = dict(
                sorted(scores.items(), key=lambda x: x[1], reverse=True)
            )
            logger.debug(f"GoEmotions top: {list(sorted_scores.items())[:5]}")
            return sorted_scores

        except Exception as e:
            logger.error(f"Errore analisi GoEmotions: {e}")
            return None

    def analyze_feelit(self, text_it: str) -> Optional[Dict[str, float]]:
        """
        Analisi FEEL-IT: 4 classi su testo italiano originale.

        Args:
            text_it: Testo italiano

        Returns:
            Dict {emozione: probabilità} ordinato per probabilità decrescente
        """
        if not self._models_loaded["feelit"]:
            if not self.load_feelit():
                return None
        try:
            results = self._pipe_feelit(text_it)
            scores = {r["label"]: round(r["score"], 4) for r in results[0]}
            sorted_scores = dict(
                sorted(scores.items(), key=lambda x: x[1], reverse=True)
            )
            logger.debug(f"FEEL-IT top: {list(sorted_scores.items())[:3]}")
            return sorted_scores

        except Exception as e:
            logger.error(f"Errore analisi FEEL-IT: {e}")
            return None

    def aggregate_goemotions_to_ekman(
            self, goemotions_scores: Dict[str, float]
    ) -> Dict[str, float]:
        """
        Aggrega le 28 classi GoEmotions nelle 7 categorie Ekman.

        Somma le probabilità delle classi che mappano alla stessa
        categoria Ekman e normalizza a 1.0.

        Args:
            goemotions_scores: Output di analyze_goemotions

        Returns:
            Dict {categoria_ekman: probabilità_aggregata}
        """
        ekman_scores: Dict[str, float] = {
            "anger": 0.0, "disgust": 0.0, "fear": 0.0,
            "joy": 0.0, "sadness": 0.0, "surprise": 0.0, "neutral": 0.0,
        }
        for emotion, score in goemotions_scores.items():
            ekman_category = self.GOEMOTIONS_TO_EKMAN.get(emotion)
            if ekman_category:
                ekman_scores[ekman_category] += score

        # Normalizza a 1.0
        total = sum(ekman_scores.values())
        if total > 0:
            ekman_scores = {k: round(v / total, 4) for k, v in ekman_scores.items()}

        return dict(
            sorted(ekman_scores.items(), key=lambda x: x[1], reverse=True)
        )

    # ==================== ANALISI COMPLETA ====================

    def analyze_full(self, text_it: str) -> Optional[Dict[str, Any]]:
        """
        Esegue analisi completa: traduzione + 3 modelli.

        Args:
            text_it: Testo italiano da analizzare

        Returns:
            Dict strutturato con tutti i risultati o None se errore critico
        """
        timestamp_start = datetime.now()

        # Traduzione
        text_en = self.translate_it_to_en(text_it)
        if text_en is None:
            logger.error("Traduzione fallita, impossibile procedere")
            return None

        # Analisi con i 3 modelli
        hartmann_result = self.analyze_hartmann(text_en)
        goemotions_result = self.analyze_goemotions(text_en)
        feelit_result = self.analyze_feelit(text_it)

        # Aggregazione GoEmotions → Ekman
        goemotions_ekman = None
        if goemotions_result:
            goemotions_ekman = self.aggregate_goemotions_to_ekman(goemotions_result)

        # Cross-validation IT↔EN per emozioni condivise
        cross_validation = None
        if hartmann_result and feelit_result:
            cross_validation = self._cross_validate(hartmann_result, feelit_result)

        timestamp_end = datetime.now()
        analysis_duration = (timestamp_end - timestamp_start).total_seconds()

        result = {
            "metadata": {
                "timestamp_iso": timestamp_start.isoformat(),
                "timestamp_unix": int(timestamp_start.timestamp()),
                "analysis_duration_seconds": round(analysis_duration, 3),
                "text_it_checksum_sha256": hashlib.sha256(
                    text_it.encode("utf-8")
                ).hexdigest(),
                "text_it_char_count": len(text_it),
                "text_it_word_count": len(text_it.split()),
                "text_en_char_count": len(text_en),
                "text_en_word_count": len(text_en.split()),
                "device": self._device,
            },
            "text": {
                "original_it": text_it,
                "translated_en": text_en,
                "translation_model": self.MODEL_TRANSLATOR,
            },
            "analysis": {
                "hartmann_ekman_7": {
                    "model": self.MODEL_HARTMANN,
                    "language": "en",
                    "classes": 7,
                    "scores": hartmann_result,
                    "dominant_emotion": (
                        max(hartmann_result, key=hartmann_result.get)
                        if hartmann_result else None
                    ),
                },
                "goemotions_28": {
                    "model": self.MODEL_GOEMOTIONS,
                    "language": "en",
                    "classes": 28,
                    "scores": goemotions_result,
                    "dominant_emotion": (
                        max(goemotions_result, key=goemotions_result.get)
                        if goemotions_result else None
                    ),
                    "aggregated_ekman_7": goemotions_ekman,
                },
                "feelit_4": {
                    "model": self.MODEL_FEELIT,
                    "language": "it",
                    "classes": 4,
                    "scores": feelit_result,
                    "dominant_emotion": (
                        max(feelit_result, key=feelit_result.get)
                        if feelit_result else None
                    ),
                },
            },
            "cross_validation": cross_validation,
        }

        logger.info(
            f"Analisi completa in {analysis_duration:.2f}s | "
            f"Hartmann: {result['analysis']['hartmann_ekman_7']['dominant_emotion']} | "
            f"GoEmotions: {result['analysis']['goemotions_28']['dominant_emotion']} | "
            f"FEEL-IT: {result['analysis']['feelit_4']['dominant_emotion']}"
        )
        return result

    def _cross_validate(
            self,
            hartmann_scores: Dict[str, float],
            feelit_scores: Dict[str, float],
    ) -> Dict[str, Any]:
        """
        Cross-validazione tra modello EN e IT per le 4 emozioni condivise.

        Confronta Hartmann (EN) e FEEL-IT (IT) sulle emozioni comuni
        (anger, fear, joy, sadness) per verificare coerenza traduzione.

        Returns:
            Dict con confronto per-emozione e flag di coerenza
        """
        shared_emotions = ["anger", "fear", "joy", "sadness"]
        comparison = {}
        max_delta = 0.0

        for emotion in shared_emotions:
            hartmann_val = hartmann_scores.get(emotion, 0.0)
            feelit_val = feelit_scores.get(emotion, 0.0)
            delta = abs(hartmann_val - feelit_val)
            max_delta = max(max_delta, delta)
            comparison[emotion] = {
                "hartmann_en": hartmann_val,
                "feelit_it": feelit_val,
                "delta": round(delta, 4),
            }

        # Verifica se le emozioni dominanti condivise concordano
        hartmann_dominant_shared = max(
            shared_emotions, key=lambda e: hartmann_scores.get(e, 0.0)
        )
        feelit_dominant = max(
            shared_emotions, key=lambda e: feelit_scores.get(e, 0.0)
        )
        is_concordant = hartmann_dominant_shared == feelit_dominant

        return {
            "shared_emotions_comparison": comparison,
            "hartmann_dominant_shared": hartmann_dominant_shared,
            "feelit_dominant": feelit_dominant,
            "is_concordant": is_concordant,
            "max_delta": round(max_delta, 4),
            "note": (
                "Concordanza tra analisi EN e IT sulle 4 emozioni condivise. "
                "Delta alto suggerisce possibile alterazione emotiva nella traduzione."
            ),
        }

    # ==================== EXPORT ====================

    @staticmethod
    def export_to_json(
            analysis_result: Dict[str, Any],
            output_dir: Path,
            filename_prefix: str = "emotion_analysis",
    ) -> Optional[Path]:
        """
        Esporta risultati analisi in JSON.

        Args:
            analysis_result: Output di analyze_full
            output_dir: Directory di output
            filename_prefix: Prefisso nome file

        Returns:
            Path del file salvato o None
        """
        try:
            output_dir.mkdir(parents=True, exist_ok=True)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"{filename_prefix}_{timestamp}.json"
            filepath = output_dir / filename

            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(analysis_result, f, indent=2, ensure_ascii=False)

            logger.info(f"Analisi esportata: {filepath}")
            return filepath

        except Exception as e:
            logger.error(f"Errore export JSON: {e}")
            return None