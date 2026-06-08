"""
batch_corrector.py: Correzione batch di trascrizioni audio in italiano.

Workflow per ogni file:
1. Legge il file TXT
2. Divide in chunk da ~3000 caratteri con boundary su punto fermo
3. Invia ogni chunk a Ollama (qwen2.5:7b) per correzione ortografica
4. Salva il testo corretto in D:\\text-to-speech\\audio_out\\corretti\\

Uso:
    python batch_corrector.py

Requisiti:
    - Ollama attivo con qwen2.5:7b scaricato
    - pip install requests
"""
import logging
import requests
import json
import time
from pathlib import Path
from typing import Generator

# =========================================================================
# CONFIGURAZIONE
# =========================================================================

INPUT_DIR = Path(r"D:\text-to-speech\audio_out")
OUTPUT_DIR = Path(r"D:\text-to-speech\audio_out\corretti")
OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL = "qwen2.5:7b"
# MODEL = "gemma2:9b" no
# MODEL = "gemma4:e4b" # no
# MODEL = "mistral:7b"


CHUNK_TARGET = 3000       # Dimensione target chunk in caratteri
CHUNK_MAX = 3300          # Massimo assoluto prima di forzare il taglio
RETRY_MAX = 3             # Tentativi per chunk in caso di errore
RETRY_DELAY = 5           # Secondi tra un retry e l'altro

PROMPT_TEMPLATE = """Sei un correttore di testi accademici italiani. Il testo che segue è una trascrizione automatica di una lezione universitaria.

Correggi SOLO:
1. Errori ortografici e parole storpiate dalla trascrizione automatica
2. Nomi propri di persone, luoghi e istituzioni
3. Termini tecnici scientifici errati
4. Punteggiatura mancante o errata

NON modificare:
- Il contenuto e il significato delle frasi
- Lo stile del parlato (alcune ripetizioni sono intenzionali)
- La struttura dei paragrafi

Restituisci SOLO il testo corretto, senza commenti, spiegazioni o prefissi.

--- TESTO ---
{chunk}
--- FINE TESTO ---"""

# =========================================================================
# LOGGING
# =========================================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(INPUT_DIR / "batch_corrector.log", encoding="utf-8"),
    ]
)
logger = logging.getLogger(__name__)


# =========================================================================
# CHUNKING
# =========================================================================

def split_into_chunks(text: str, target: int = CHUNK_TARGET, max_size: int = CHUNK_MAX) -> list[str]:
    """
    Divide il testo in chunk da ~target caratteri con boundary su punto fermo.

    Algoritmo:
    - Cerca il punto più vicino a target (guardando avanti fino a max_size)
    - Se non trova un punto entro max_size, taglia comunque a max_size
      per evitare chunk infiniti su testi senza punteggiatura

    Args:
        text: Testo da dividere
        target: Dimensione target chunk (default 3000)
        max_size: Dimensione massima assoluta chunk (default 3300)

    Returns:
        Lista di chunk
    """
    chunks = []
    start = 0
    text_len = len(text)

    while start < text_len:
        # Se il testo rimanente è minore del target, prendi tutto
        if start + target >= text_len:
            chunk = text[start:].strip()
            if chunk:
                chunks.append(chunk)
            break

        # Cerca il punto fermo più vicino a target, guardando avanti fino a max_size
        end = start + target
        search_end = min(start + max_size, text_len)

        # Cerca punto fermo (. ! ?) nell'intervallo [target, max_size]
        best_cut = -1
        for i in range(end, search_end):
            if text[i] in ".!?" :
                # Assicurati che dopo il punto ci sia uno spazio o fine testo
                # (evita di tagliare su abbreviazioni come "Dr." o numeri "3.14")
                if i + 1 >= text_len or text[i + 1] in " \n\t":
                    best_cut = i + 1  # Include il punto nel chunk
                    break

        if best_cut == -1:
            # Nessun punto trovato nell'intervallo — taglia a max_size
            best_cut = search_end
            logger.debug(f"Nessun punto trovato tra {end} e {search_end}, taglio forzato a {best_cut}")

        chunk = text[start:best_cut].strip()
        if chunk:
            chunks.append(chunk)

        start = best_cut

    logger.debug(f"Testo diviso in {len(chunks)} chunk")
    return chunks


# =========================================================================
# COMUNICAZIONE OLLAMA
# =========================================================================

def correct_chunk(chunk: str, chunk_index: int, total_chunks: int) -> str:
    """
    Invia un chunk a Ollama per correzione con retry automatico.

    Args:
        chunk: Testo da correggere
        chunk_index: Indice chunk corrente (per logging)
        total_chunks: Totale chunk (per logging)

    Returns:
        Testo corretto, o testo originale se tutti i retry falliscono
    """
    prompt = PROMPT_TEMPLATE.format(chunk=chunk)

    for attempt in range(1, RETRY_MAX + 1):
        try:
            logger.info(f"  Chunk {chunk_index}/{total_chunks} — tentativo {attempt}/{RETRY_MAX} ({len(chunk)} caratteri)")

            start_time = time.time()
            response = requests.post(
                OLLAMA_URL,
                json={
                    "model": MODEL,
                    "prompt": prompt,
                    "stream": False,
                    "options": {
                        "temperature": 0.1,
                        "top_k": 1,
                        "top_p": 0.1,
                    }
                },
                timeout=120  # 2 minuti per chunk
            )
            response.raise_for_status()

            data = response.json()
            corrected = data.get("response", "").strip()
            elapsed = round(time.time() - start_time, 1)

            if not corrected:
                logger.warning(f"  Chunk {chunk_index}: risposta vuota da Ollama")
                raise ValueError("Risposta vuota")

            # Verifica che la risposta abbia senso (almeno 30% della lunghezza originale)
            if len(corrected) < len(chunk) * 0.3:
                logger.warning(
                    f"  Chunk {chunk_index}: risposta sospettamente corta "
                    f"({len(corrected)} vs {len(chunk)} caratteri originali)"
                )

            logger.info(f"  Chunk {chunk_index}: completato in {elapsed}s ({len(corrected)} caratteri)")
            return corrected

        except requests.exceptions.Timeout:
            logger.error(f"  Chunk {chunk_index}: timeout (tentativo {attempt}/{RETRY_MAX})")
        except requests.exceptions.RequestException as e:
            logger.error(f"  Chunk {chunk_index}: errore connessione: {e} (tentativo {attempt}/{RETRY_MAX})")
        except Exception as e:
            logger.error(f"  Chunk {chunk_index}: errore imprevisto: {e} (tentativo {attempt}/{RETRY_MAX})")

        if attempt < RETRY_MAX:
            logger.info(f"  Attendo {RETRY_DELAY}s prima del retry...")
            time.sleep(RETRY_DELAY)

    # Tutti i retry falliti — restituisce il testo originale non corretto
    logger.error(f"  Chunk {chunk_index}: tutti i retry falliti, uso testo originale")
    return chunk


# =========================================================================
# PROCESSING FILE
# =========================================================================

def process_file(input_path: Path, output_path: Path) -> bool:
    """
    Processa un singolo file: chunking → correzione → salvataggio.

    Args:
        input_path: Percorso file originale
        output_path: Percorso file corretto

    Returns:
        True se completato con successo, False altrimenti
    """
    logger.info(f"Inizio: {input_path.name}")

    # Leggi file con fallback encoding
    text = None
    for encoding in ["utf-8", "utf-8-sig", "latin-1", "cp1252"]:
        try:
            text = input_path.read_text(encoding=encoding)
            break
        except UnicodeDecodeError:
            continue

    if text is None:
        logger.error(f"  Impossibile leggere {input_path.name} con nessun encoding")
        return False

    if not text.strip():
        logger.warning(f"  File vuoto: {input_path.name}")
        return False

    logger.info(f"  Dimensione: {len(text):,} caratteri")

    # Chunking
    chunks = split_into_chunks(text)
    logger.info(f"  Chunk creati: {len(chunks)}")

    # Correzione chunk per chunk
    corrected_chunks = []
    file_start = time.time()

    for i, chunk in enumerate(chunks, 1):
        corrected = correct_chunk(chunk, i, len(chunks))
        corrected_chunks.append(corrected)

    # Ricombina chunks con doppio newline tra un chunk e l'altro
    corrected_text = "\n\n".join(corrected_chunks)

    # Salva file corretto
    try:
        output_path.write_text(corrected_text, encoding="utf-8")
        elapsed_total = round(time.time() - file_start, 1)
        logger.info(f"  Salvato: {output_path.name} ({elapsed_total}s totali)")
        return True

    except IOError as e:
        logger.error(f"  Errore salvataggio {output_path.name}: {e}")
        return False


# =========================================================================
# MAIN
# =========================================================================

def check_ollama() -> bool:
    """Verifica che Ollama sia attivo e il modello disponibile."""
    try:
        response = requests.get("http://localhost:11434", timeout=3)
        if response.status_code != 200:
            return False

        # Verifica modello disponibile
        response = requests.get("http://localhost:11434/api/tags", timeout=5)
        models = [m["name"] for m in response.json().get("models", [])]
        if MODEL not in models:
            logger.error(f"Modello '{MODEL}' non trovato. Modelli disponibili: {models}")
            return False

        return True

    except requests.exceptions.RequestException:
        return False


def main():
    logger.info("=" * 60)
    logger.info("Batch Corrector — Correzione trascrizioni audio")
    logger.info("=" * 60)
    logger.info(f"Input:  {INPUT_DIR}")
    logger.info(f"Output: {OUTPUT_DIR}")
    logger.info(f"Modello: {MODEL}")

    # Verifica Ollama
    if not check_ollama():
        logger.error("Ollama non raggiungibile o modello non disponibile.")
        logger.error("Verifica che Ollama sia attivo con: ollama serve")
        logger.error(f"Verifica che il modello sia scaricato con: ollama pull {MODEL}")
        return

    logger.info("Ollama attivo — modello disponibile")

    # Crea directory output
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # Raccoglie file TXT da processare (esclude la sottocartella corretti)
    txt_files = [
        f for f in INPUT_DIR.glob("*.txt")
        if f.parent == INPUT_DIR  # Esclude sottocartelle
    ]

    if not txt_files:
        logger.warning(f"Nessun file .txt trovato in {INPUT_DIR}")
        return

    txt_files.sort()
    logger.info(f"File trovati: {len(txt_files)}")

    # Statistiche
    success_count = 0
    fail_count = 0
    batch_start = time.time()

    for i, input_path in enumerate(txt_files, 1):
        output_path = OUTPUT_DIR / f"{input_path.stem}_corretto.txt"

        # Salta file già processati
        if output_path.exists():
            logger.info(f"[{i}/{len(txt_files)}] Già processato, salto: {input_path.name}")
            success_count += 1
            continue

        logger.info(f"[{i}/{len(txt_files)}] {input_path.name}")

        success = process_file(input_path, output_path)

        if success:
            success_count += 1
        else:
            fail_count += 1

        # Stima tempo rimanente
        elapsed = time.time() - batch_start
        avg_per_file = elapsed / i
        remaining = avg_per_file * (len(txt_files) - i)
        logger.info(
            f"  Progresso: {i}/{len(txt_files)} file | "
            f"Tempo rimanente stimato: {int(remaining // 60)}m {int(remaining % 60)}s"
        )

    # Riepilogo finale
    total_elapsed = round(time.time() - batch_start, 1)
    logger.info("=" * 60)
    logger.info(f"Completato in {int(total_elapsed // 60)}m {int(total_elapsed % 60)}s")
    logger.info(f"Successi: {success_count} | Errori: {fail_count}")
    logger.info(f"File corretti salvati in: {OUTPUT_DIR}")
    logger.info("=" * 60)


if __name__ == "__main__":
    main()