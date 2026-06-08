"""
Validators: Validazione input utente per parametri LLM.
Centralizza logica validazione per mantenere GUI pulita.
"""
import logging
from typing import Optional, Tuple
from settings import (
    TEMPERATURE_MIN, TEMPERATURE_MAX,
    TOP_K_MIN, TOP_K_MAX,
    TOP_P_MIN, TOP_P_MAX,
    MAX_TOKENS_MIN, MAX_TOKENS_MAX
)

logger = logging.getLogger(__name__)


class ValidationResult:
    """
    Rappresenta risultato di una validazione.
    Separa logica validazione da gestione UI.
    """

    def __init__(self, is_valid: bool, value: Optional[float] = None, error_message: str = ""):
        self.is_valid = is_valid
        self.value = value
        self.error_message = error_message

    def __bool__(self) -> bool:
        """Permette di usare ValidationResult in if statements."""
        return self.is_valid

    def __repr__(self) -> str:
        if self.is_valid:
            return f"ValidationResult(valid=True, value={self.value})"
        return f"ValidationResult(valid=False, error='{self.error_message}')"


class InputValidator:
    """
    Validatore per parametri LLM.

    Pattern Strategy: Ogni metodo è una strategia validazione indipendente.
    Facilmente estendibile per nuovi parametri.
    """

    @staticmethod
    def validate_temperature(value: str) -> ValidationResult:
        """
        Valida valore temperatura.

        Args:
            value: Stringa input utente

        Returns:
            ValidationResult: Risultato validazione con valore convertito o errore
        """
        if not value.strip():
            # Campo vuoto è accettabile (usa default)
            return ValidationResult(True, None)

        try:
            temp = float(value)

            if temp < TEMPERATURE_MIN or temp > TEMPERATURE_MAX:
                return ValidationResult(
                    False,
                    error_message=f"Temperatura deve essere tra {TEMPERATURE_MIN} e {TEMPERATURE_MAX}"
                )

            logger.debug(f"Temperatura validata: {temp}")
            return ValidationResult(True, temp)

        except ValueError:
            return ValidationResult(
                False,
                error_message="Temperatura deve essere un numero"
            )

    @staticmethod
    def validate_top_k(value: str) -> ValidationResult:
        """
        Valida valore top-K.

        Args:
            value: Stringa input utente

        Returns:
            ValidationResult: Risultato validazione
        """
        if not value.strip():
            return ValidationResult(True, None)

        try:
            top_k = int(value)

            if top_k < TOP_K_MIN or top_k > TOP_K_MAX:
                return ValidationResult(
                    False,
                    error_message=f"Top-K deve essere tra {TOP_K_MIN} e {TOP_K_MAX}"
                )

            logger.debug(f"Top-K validato: {top_k}")
            return ValidationResult(True, top_k)

        except ValueError:
            return ValidationResult(
                False,
                error_message="Top-K deve essere un numero intero"
            )

    @staticmethod
    def validate_top_p(value: str) -> ValidationResult:
        """
        Valida valore top-P.

        Args:
            value: Stringa input utente

        Returns:
            ValidationResult: Risultato validazione
        """
        if not value.strip():
            return ValidationResult(True, None)

        try:
            top_p = float(value)

            if top_p < TOP_P_MIN or top_p > TOP_P_MAX:
                return ValidationResult(
                    False,
                    error_message=f"Top-P deve essere tra {TOP_P_MIN} e {TOP_P_MAX}"
                )

            logger.debug(f"Top-P validato: {top_p}")
            return ValidationResult(True, top_p)

        except ValueError:
            return ValidationResult(
                False,
                error_message="Top-P deve essere un numero"
            )

    @staticmethod
    def validate_max_tokens(value: str) -> ValidationResult:
        """
        Valida valore max tokens.

        Args:
            value: Stringa input utente

        Returns:
            ValidationResult: Risultato validazione
        """
        if not value.strip():
            return ValidationResult(True, None)

        try:
            max_tokens = int(value)

            if max_tokens < MAX_TOKENS_MIN or max_tokens > MAX_TOKENS_MAX:
                return ValidationResult(
                    False,
                    error_message=f"Max tokens deve essere tra {MAX_TOKENS_MIN} e {MAX_TOKENS_MAX}"
                )

            logger.debug(f"Max tokens validato: {max_tokens}")
            return ValidationResult(True, max_tokens)

        except ValueError:
            return ValidationResult(
                False,
                error_message="Max tokens deve essere un numero intero"
            )

    @staticmethod
    def validate_all_parameters(
            temperature: str,
            top_k: str,
            top_p: str,
            max_tokens: str
    ) -> Tuple[bool, dict, list]:
        """
        Valida tutti i parametri in un colpo.

        Args:
            temperature: Stringa temperatura
            top_k: Stringa top-K
            top_p: Stringa top-P
            max_tokens: Stringa max tokens

        Returns:
            tuple: (all_valid: bool, values: dict, errors: list)

        Note:
            Metodo convenienza per validare tutti parametri insieme.
            Ritorna dizionario con valori convertiti e lista errori.
        """
        errors = []
        values = {}

        # Valida temperatura
        temp_result = InputValidator.validate_temperature(temperature)
        if temp_result:
            values['temperature'] = temp_result.value
        else:
            errors.append(temp_result.error_message)

        # Valida top-K
        topk_result = InputValidator.validate_top_k(top_k)
        if topk_result:
            values['top_k'] = topk_result.value
        else:
            errors.append(topk_result.error_message)

        # Valida top-P
        topp_result = InputValidator.validate_top_p(top_p)
        if topp_result:
            values['top_p'] = topp_result.value
        else:
            errors.append(topp_result.error_message)

        # Valida max tokens
        tokens_result = InputValidator.validate_max_tokens(max_tokens)
        if tokens_result:
            values['max_tokens'] = tokens_result.value
        else:
            errors.append(tokens_result.error_message)

        all_valid = len(errors) == 0

        if all_valid:
            logger.info("Tutti i parametri validati con successo")
        else:
            logger.warning(f"Validazione fallita: {errors}")

        return all_valid, values, errors