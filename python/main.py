"""
Main: Entry point dell'applicazione Local LLM GUI.
Inizializza logging e avvia interfaccia grafica.
"""
import logging
import sys
import tkinter as tk
from pathlib import Path

# Aggiungi directory root al path per import
ROOT_DIR = Path(__file__).parent
sys.path.insert(0, str(ROOT_DIR))

from settings import LOG_LEVEL, LOG_FORMAT
from main_window import MainWindow


def setup_logging():
    """
    Configura sistema logging per l'applicazione.

    Note:
        Logging permette di tracciare operazioni e debug problemi.
        File log salvato nella directory root progetto.
    """
    log_file = ROOT_DIR / "local_llm_gui.log"

    logging.basicConfig(
        level=getattr(logging, LOG_LEVEL),
        format=LOG_FORMAT,
        handlers=[
            logging.FileHandler(log_file, encoding='utf-8'),
            logging.StreamHandler(sys.stdout)
        ]
    )

    logger = logging.getLogger(__name__)
    logger.info("=" * 80)
    logger.info("Local LLM GUI - Avvio applicazione")
    logger.info("=" * 80)


def main():
    """
    Funzione principale - punto di ingresso applicazione.

    Workflow:
    1. Setup logging
    2. Crea root Tkinter window
    3. Inizializza MainWindow
    4. Avvia event loop Tkinter
    """
    try:
        # Setup logging
        setup_logging()
        logger = logging.getLogger(__name__)

        # Crea root window
        root = tk.Tk()

        # Inizializza applicazione
        app = MainWindow(root)

        logger.info("Applicazione inizializzata con successo")
        logger.info("Avvio event loop Tkinter...")

        # Avvia event loop
        root.mainloop()

    except KeyboardInterrupt:
        logger.info("Applicazione interrotta dall'utente")
        sys.exit(0)
    except Exception as e:
        logger.error(f"Errore critico: {e}", exc_info=True)
        sys.exit(1)
    finally:
        logger.info("Applicazione terminata")


if __name__ == "__main__":
    main()