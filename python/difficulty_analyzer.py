"""
DifficultyAnalyzer: Analizza la difficoltà computazionale delle risposte LLM.
Calcola metriche per classificare domande facili vs difficili.
"""
import logging
import re
from typing import Dict, Optional, List
from statistics import variance, mean

logger = logging.getLogger(__name__)


class DifficultyAnalyzer:
    """
    Analizza difficoltà computazionale delle risposte.

    Fornisce metriche per:
    - Velocità di generazione token
    - Pattern di streaming
    - Complessità linguistica della risposta
    - Score composito di difficoltà
    """

    def __init__(self):
        # Baseline per confronti (aggiornato dinamicamente)
        self.baseline_tokens_per_second = None
        self.response_history = []

    def analyze_response(
            self,
            response_text: str,
            performance_metrics: Dict,
            chunk_timings: Optional[List[Dict]] = None
    ) -> Dict:
        """
        Analizza difficoltà computazionale di una risposta.

        Args:
            response_text: Testo della risposta generata
            performance_metrics: Metriche da Ollama
            chunk_timings: Lista di timing per ogni chunk streaming

        Returns:
            Dict: Metriche complete di difficoltà
        """

        # 1. Calcola metriche derivate base
        derived_metrics = self._calculate_derived_metrics(performance_metrics)

        # 2. Analizza pattern generazione token
        generation_pattern = self._analyze_generation_pattern(
            chunk_timings,
            performance_metrics
        )

        # 3. Analizza metriche linguistiche
        linguistic_metrics = self._analyze_linguistic_complexity(response_text)

        # 4. Calcola score difficoltà composito
        difficulty_score = self._calculate_difficulty_score(
            derived_metrics,
            generation_pattern,
            linguistic_metrics
        )

        # 5. Classifica difficoltà
        difficulty_class = self._classify_difficulty(difficulty_score)

        # 6. Confronta con baseline
        baseline_comparison = self._compare_with_baseline(
            derived_metrics,
            difficulty_score
        )

        # Aggiungi alla storia per baseline futuro
        self._update_baseline(derived_metrics)

        # Combina tutto
        return {
            "derived_metrics": derived_metrics,
            "token_generation_pattern": generation_pattern,
            "response_linguistic_metrics": linguistic_metrics,
            "difficulty_analysis": {
                "difficulty_score": round(difficulty_score, 2),
                "difficulty_classification": difficulty_class,
                **baseline_comparison
            }
        }

    def _calculate_derived_metrics(self, performance_metrics: Dict) -> Dict:
        """Calcola metriche derivate dalle metriche base Ollama."""

        tokens_generated = performance_metrics.get("tokens_generated", 0)
        eval_duration_ns = performance_metrics.get("eval_duration_ns", 0)
        prompt_eval_duration_ns = performance_metrics.get("prompt_eval_duration_ns", 0)
        prompt_eval_count = performance_metrics.get("prompt_eval_count", 0)
        total_duration_seconds = performance_metrics.get("total_duration_seconds", 0)

        # Converti in millisecondi per leggibilità
        avg_ms_per_token = 0
        if tokens_generated > 0 and eval_duration_ns > 0:
            avg_ms_per_token = (eval_duration_ns / 1_000_000) / tokens_generated

        prompt_processing_ms_per_token = 0
        if prompt_eval_count > 0 and prompt_eval_duration_ns > 0:
            prompt_processing_ms_per_token = (
                    (prompt_eval_duration_ns / 1_000_000) / prompt_eval_count
            )

        tokens_per_second = performance_metrics.get("tokens_per_second", 0)

        return {
            "avg_ms_per_token": round(avg_ms_per_token, 2),
            "prompt_processing_ms_per_token": round(prompt_processing_ms_per_token, 2),
            "total_response_time_seconds": round(total_duration_seconds, 3),
            "tokens_per_second": round(tokens_per_second, 2)
        }

    def _analyze_generation_pattern(
            self,
            chunk_timings: Optional[List[Dict]],
            performance_metrics: Dict
    ) -> Dict:
        """Analizza pattern di generazione token durante streaming."""

        if not chunk_timings or len(chunk_timings) < 2:
            return {
                "streaming_chunks_count": 0,
                "avg_chunk_size_chars": 0,
                "generation_speed_variance": 0,
                "slowest_chunk_ms": 0,
                "fastest_chunk_ms": 0,
                "pauses_detected": 0,
                "note": "Chunk timings not available"
            }

        # Calcola dimensioni chunk
        chunk_sizes = [ct.get("chunk_size", 0) for ct in chunk_timings]
        avg_chunk_size = mean(chunk_sizes) if chunk_sizes else 0

        # Calcola tempi tra chunk
        chunk_intervals = []
        for i in range(1, len(chunk_timings)):
            interval = chunk_timings[i]["elapsed_seconds"] - chunk_timings[i-1]["elapsed_seconds"]
            chunk_intervals.append(interval * 1000)  # converti in ms

        slowest_chunk = max(chunk_intervals) if chunk_intervals else 0
        fastest_chunk = min(chunk_intervals) if chunk_intervals else 0
        speed_variance = variance(chunk_intervals) if len(chunk_intervals) > 1 else 0

        # Rileva "pause" significative (chunk > 2x la media)
        avg_interval = mean(chunk_intervals) if chunk_intervals else 0
        pauses = sum(1 for interval in chunk_intervals if interval > avg_interval * 2)

        return {
            "streaming_chunks_count": len(chunk_timings),
            "avg_chunk_size_chars": round(avg_chunk_size, 2),
            "generation_speed_variance": round(speed_variance, 2),
            "slowest_chunk_ms": round(slowest_chunk, 2),
            "fastest_chunk_ms": round(fastest_chunk, 2),
            "pauses_detected": pauses
        }

    def _analyze_linguistic_complexity(self, text: str) -> Dict:
        """Analizza complessità linguistica della risposta."""

        if not text.strip():
            return {
                "unique_words_count": 0,
                "avg_word_length": 0,
                "sentence_count": 0,
                "avg_sentence_length": 0,
                "technical_terms_estimated": 0,
                "code_blocks_count": 0,
                "mathematical_symbols_count": 0
            }

        # Conta parole
        words = re.findall(r'\b\w+\b', text.lower())
        unique_words = set(words)
        avg_word_length = mean([len(w) for w in words]) if words else 0

        # Conta frasi (approssimazione)
        sentences = re.split(r'[.!?]+', text)
        sentences = [s for s in sentences if s.strip()]
        avg_sentence_length = len(words) / len(sentences) if sentences else 0

        # Stima termini tecnici (parole lunghe e poco comuni)
        # Euristica: parole > 10 caratteri sono spesso tecniche
        technical_terms = sum(1 for w in words if len(w) > 10)

        # Conta blocchi codice (pattern comuni)
        code_blocks = len(re.findall(r'```[\s\S]*?```', text))
        code_blocks += len(re.findall(r'`[^`]+`', text))

        # Conta simboli matematici
        math_symbols = len(re.findall(r'[∫∑∏√∞≈≠≤≥±∂∇∈∉⊂⊃∪∩∧∨¬∀∃]', text))
        math_symbols += len(re.findall(r'\$[^$]+\$', text))  # LaTeX inline

        return {
            "unique_words_count": len(unique_words),
            "total_words_count": len(words),
            "avg_word_length": round(avg_word_length, 2),
            "sentence_count": len(sentences),
            "avg_sentence_length": round(avg_sentence_length, 2),
            "technical_terms_estimated": technical_terms,
            "code_blocks_count": code_blocks,
            "mathematical_symbols_count": math_symbols
        }

    # def _calculate_difficulty_score(
    #         self,
    #         derived_metrics: Dict,
    #         generation_pattern: Dict,
    #         linguistic_metrics: Dict
    # ) -> float:
    #     """
    #     Calcola score composito di difficoltà (0-100).
    #
    #     Componenti:
    #     - 40% velocità generazione
    #     - 25% varianza velocità
    #     - 20% complessità linguistica
    #     - 15% pause/rallentamenti
    #     """
    #
    #     # 1. Score velocità (più lento = più difficile)
    #     # Baseline: 8 tokens/sec = facile, 3 tokens/sec = difficile
    #     speed = derived_metrics.get("tokens_per_second", 8)
    #     speed_score = max(0, min(100, (8 - speed) / 5 * 100))
    #
    #     # 2. Score varianza (più variabile = più difficile)
    #     variance = generation_pattern.get("generation_speed_variance", 0)
    #     # Normalizza varianza (0-1000 -> 0-100)
    #     variance_score = min(100, variance / 10)
    #
    #     # 3. Score complessità linguistica
    #     technical_terms = linguistic_metrics.get("technical_terms_estimated", 0)
    #     avg_word_length = linguistic_metrics.get("avg_word_length", 0)
    #     code_blocks = linguistic_metrics.get("code_blocks_count", 0)
    #     math_symbols = linguistic_metrics.get("mathematical_symbols_count", 0)
    #
    #     # Combina indicatori complessità
    #     linguistic_score = (
    #             min(50, technical_terms * 0.5) +      # 75 * 0.5 = 37.5 → OK
    #             min(20, (avg_word_length - 4) * 5) +  # controllato
    #             min(30, code_blocks * 0.8) +          # 35 * 0.8 = 28 → OK
    #             min(20, math_symbols * 2)             # controllato
    #     )
    #
    #     linguistic_score = min(100, linguistic_score * (100/120))
    #
    #     # 4. Score pause
    #     pauses = generation_pattern.get("pauses_detected", 0)
    #     pause_score = min(100, pauses * 20)
    #
    #     # Combina con pesi
    #     final_score = (
    #             speed_score * 0.30 +
    #             variance_score * 0.15 +
    #             linguistic_score * 0.40 +
    #             pause_score * 0.15
    #     )
    #
    #     return max(0, min(100, final_score))

    def _calculate_difficulty_score(
        self,
        derived_metrics: Dict,
        generation_pattern: Dict,
        linguistic_metrics: Dict) -> float:
        """Calcola score composito di difficoltà (0-100)."""

        # 1. Score velocità (più lento = più difficile)
        speed = derived_metrics.get("tokens_per_second", 8)
        speed_score = max(0, min(100, (8 - speed) / 5 * 100))

        # 2. Score varianza
        variance = generation_pattern.get("generation_speed_variance", 0)
        variance_score = min(100, variance / 10)

        # 3. Score complessità linguistica - NUOVO CALCOLO
        technical_terms = linguistic_metrics.get("technical_terms_estimated", 0)
        avg_word_length = linguistic_metrics.get("avg_word_length", 0)
        code_blocks = linguistic_metrics.get("code_blocks_count", 0)
        math_symbols = linguistic_metrics.get("mathematical_symbols_count", 0)
        unique_words = linguistic_metrics.get("unique_words_count", 0)

        # NUOVO: Sub-score separati con cap individuali
        tech_score = min(40, technical_terms * 0.4)        # Max 40 punti
        word_len_score = min(15, (avg_word_length - 4) * 3)  # Max 15 punti
        code_score = min(30, code_blocks * 1.5)            # Max 30 punti
        math_score = min(15, math_symbols * 3)             # Max 15 punti

        # Somma sub-score (max teorico: 100)
        linguistic_score = tech_score + word_len_score + code_score + math_score

        # 4. Score pause
        pauses = generation_pattern.get("pauses_detected", 0)
        pause_score = min(100, pauses * 20)

        # 5. NUOVO: Score chunk ratio (rallentamenti significativi)
        slowest = generation_pattern.get("slowest_chunk_ms", 0)
        fastest = generation_pattern.get("fastest_chunk_ms", 1)
        chunk_ratio = slowest / fastest if fastest > 0 else 1
        chunk_ratio_score = min(100, (chunk_ratio - 1) * 15)  # 3x ratio = 30 punti

        # Combina con NUOVI pesi
        final_score = (
                speed_score * 0.20 +           # 20% velocità
                variance_score * 0.10 +        # 10% varianza
                linguistic_score * 0.45 +      # 45% complessità (AUMENTATO!)
                pause_score * 0.15 +           # 15% pause
                chunk_ratio_score * 0.10       # 10% rallentamenti (NUOVO!)
        )

        return max(0, min(100, final_score))

    def _classify_difficulty(self, score: float) -> str:
        """Classifica difficoltà in categorie."""
        if score < 10:
            return "bassa"
        elif score < 25:
            return "media-bassa"
        elif score < 45:
            return "media"
        elif score < 65:
            return "media-alta"
        else:
            return "alta"

    def _compare_with_baseline(
            self,
            derived_metrics: Dict,
            difficulty_score: float
    ) -> Dict:
        """Confronta con baseline del modello."""

        current_speed = derived_metrics.get("tokens_per_second", 0)

        if self.baseline_tokens_per_second is None:
            return {
                "baseline_model_speed_tokens_per_sec": None,
                "this_response_speed_tokens_per_sec": round(current_speed, 2),
                "performance_deviation_percent": None,
                "complexity_indicators": {
                    "is_significantly_slower": None,
                    "is_significantly_faster": None,
                    "note": "Baseline not yet established"
                }
            }

        baseline = self.baseline_tokens_per_second
        deviation = ((current_speed - baseline) / baseline) * 100 if baseline > 0 else 0

        # Soglie significatività
        is_slower = deviation < -15  # 15% più lento
        is_faster = deviation > 15   # 15% più veloce

        return {
            "baseline_model_speed_tokens_per_sec": round(baseline, 2),
            "this_response_speed_tokens_per_sec": round(current_speed, 2),
            "performance_deviation_percent": round(deviation, 2),
            "complexity_indicators": {
                "is_significantly_slower": is_slower,
                "is_significantly_faster": is_faster,
                "deviation_interpretation": self._interpret_deviation(deviation)
            }
        }

    def _interpret_deviation(self, deviation: float) -> str:
        """Interpreta deviazione dalla baseline."""
        if abs(deviation) < 10:
            return "normale"
        elif deviation < -30:
            return "molto più lento (domanda molto complessa)"
        elif deviation < -15:
            return "più lento (domanda complessa)"
        elif deviation > 30:
            return "molto più veloce (domanda molto semplice)"
        elif deviation > 15:
            return "più veloce (domanda semplice)"
        else:
            return "normale"

    def _update_baseline(self, derived_metrics: Dict):
        """Aggiorna baseline con media mobile."""

        current_speed = derived_metrics.get("tokens_per_second", 0)

        if current_speed <= 0:
            return

        self.response_history.append(current_speed)

        # Mantieni solo ultimi 20 valori per media mobile
        if len(self.response_history) > 20:
            self.response_history.pop(0)

        # Calcola nuova baseline
        self.baseline_tokens_per_second = mean(self.response_history)

        logger.debug(f"Baseline aggiornata: {self.baseline_tokens_per_second:.2f} tok/s")