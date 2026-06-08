"""
FileHandler: Gestisce il salvataggio delle conversazioni su file.
Supporta formato JSON (metadati completi) e TXT (leggibilità umana).
"""
import logging
import json
from pathlib import Path
from typing import Optional
from datetime import datetime
from settings import CONVERSATIONS_DIR, TIMESTAMP_FORMAT

logger = logging.getLogger(__name__)


class FileHandler:
    """
    Gestisce operazioni di I/O per conversazioni.

    Pattern Strategy: Permette facilmente di aggiungere nuovi formati export
    senza modificare logica principale (es. Markdown, PDF, etc).
    """

    def __init__(self, save_directory: Optional[Path] = None):
        """
        Args:
            save_directory: Directory dove salvare file (default: CONVERSATIONS_DIR)
        """
        self.save_directory = save_directory or CONVERSATIONS_DIR
        self.save_directory.mkdir(parents=True, exist_ok=True)
        self.date_today = datetime.now().strftime("%Y%m%d-%H%M%S")
        logger.debug(f"FileHandler inizializzato: {self.save_directory}")

    def _sanitize_filename(self, title: str) -> str:
        """
        Sanitizza titolo per creare nome file valido.
        Rimuove caratteri non permessi nel filesystem.

        Args:
            title: Titolo originale

        Returns:
            str: Titolo sanitizzato
        """
        # Caratteri non permessi in Windows/Linux
        invalid_chars = '<>:"/\\|?*'
        sanitized = title

        for char in invalid_chars:
            sanitized = sanitized.replace(char, '_')

        # Limita lunghezza filename
        max_length = 200
        if len(sanitized) > max_length:
            sanitized = sanitized[:max_length]

        return sanitized

    def save_as_json(self, conversation_dict: dict, title: str) -> Optional[Path]:
        """
        Salva conversazione in formato JSON.

        Args:
            conversation_dict: Dizionario conversazione da ConversationManager.to_dict()
            title: Titolo conversazione

        Returns:
            Path: Percorso file salvato o None in caso errore

        Note:
            JSON permette di ricaricare conversazione con tutti i metadati.
            Include parametri LLM, timestamp, modello, etc.
        """
        try:
            safe_title = self._sanitize_filename(title)
            filename = f"{safe_title}.json"
            filepath = self.save_directory / filename

            # Verifica se file esiste già
            if filepath.exists():
                # Aggiunge timestamp per evitare sovrascrittura
                timestamp = datetime.now().strftime(TIMESTAMP_FORMAT)
                filename = f"{safe_title}_{timestamp}.json"
                filepath = self.save_directory / filename

            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(conversation_dict, f, indent=2, ensure_ascii=False)

            logger.info(f"Conversazione salvata in JSON: {filepath}")
            return filepath

        except IOError as e:
            logger.error(f"Errore I/O salvataggio JSON: {e}")
            return None
        except Exception as e:
            logger.error(f"Errore imprevisto salvataggio JSON: {e}")
            return None

    def save_as_txt(self, conversation_text: str, title: str) -> Optional[Path]:
        """
        Salva conversazione in formato TXT leggibile.

        Args:
            conversation_text: Testo conversazione formattato
            title: Titolo conversazione

        Returns:
            Path: Percorso file salvato o None in caso errore

        Note:
            TXT è ottimizzato per leggibilità umana.
            Include solo messaggi e risposte, senza metadati complessi.
        """
        try:
            safe_title = self._sanitize_filename(title)
            filename = f"{safe_title}.txt"
            filepath = self.save_directory / filename

            # Verifica se file esiste già
            if filepath.exists():
                timestamp = datetime.now().strftime(TIMESTAMP_FORMAT)
                filename = f"{safe_title}_{timestamp}.txt"
                filepath = self.save_directory / filename

            with open(filepath, 'w', encoding='utf-8') as f:
                # Aggiungi header con titolo e timestamp
                header = f"Conversazione: {title}\n"
                header += f"Salvata il: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
                header += "=" * 80 + "\n\n"

                f.write(header)
                f.write(conversation_text)

            logger.info(f"Conversazione salvata in TXT: {filepath}")
            return filepath

        except IOError as e:
            logger.error(f"Errore I/O salvataggio TXT: {e}")
            return None
        except Exception as e:
            logger.error(f"Errore imprevisto salvataggio TXT: {e}")
            return None

    def save_conversation(
            self,
            conversation_dict: dict,
            conversation_text: str,
            title: str
    ) -> tuple[Optional[Path], Optional[Path]]:
        """
        Salva conversazione in entrambi i formati (JSON + TXT).

        Args:
            conversation_dict: Dizionario completo conversazione
            conversation_text: Testo formattato conversazione
            title: Titolo conversazione

        Returns:
            tuple: (json_path, txt_path) - None se salvataggio fallito

        Note:
            Metodo convenienza per salvare entrambi formati in un colpo.
            Continua anche se uno dei due fallisce.
        """
        json_path = self.save_as_json(conversation_dict, title)
        txt_path = self.save_as_txt(conversation_text, title)

        if json_path and txt_path:
            logger.info(f"Conversazione salvata con successo in entrambi i formati")
        elif json_path or txt_path:
            logger.warning(f"Conversazione salvata parzialmente")
        else:
            logger.error(f"Salvataggio conversazione fallito")

        return json_path, txt_path

    def load_conversation_json(self, filepath: Path) -> Optional[dict]:
        """
        Carica conversazione da file JSON.

        Args:
            filepath: Percorso file JSON

        Returns:
            dict: Dizionario conversazione o None in caso errore

        Note:
            Potrebbe essere usato in futuro per riprendere conversazioni salvate.
        """
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)

            logger.info(f"Conversazione caricata da: {filepath}")
            return data

        except FileNotFoundError:
            logger.error(f"File non trovato: {filepath}")
            return None
        except json.JSONDecodeError as e:
            logger.error(f"Errore parsing JSON: {e}")
            return None
        except Exception as e:
            logger.error(f"Errore caricamento conversazione: {e}")
            return None

    def list_saved_conversations(self) -> list[Path]:
        """
        Elenca tutte le conversazioni salvate (file JSON).

        Returns:
            list: Lista percorsi file JSON
        """
        try:
            json_files = list(self.save_directory.glob("*.json"))
            logger.debug(f"Trovate {len(json_files)} conversazioni salvate")
            return sorted(json_files, key=lambda p: p.stat().st_mtime, reverse=True)
        except Exception as e:
            logger.error(f"Errore listing conversazioni: {e}")
            return []