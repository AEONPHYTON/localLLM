"""
json_to_excel.py: Aggrega file JSON di analisi emotiva in un foglio Excel multi-sheet.

Sheet 1 (Testi): filename, testo IT, testo EN
Sheet 2 (Analisi): tutti i parametri numerici per ogni file

Uso: python json_to_excel.py
     → apre file dialog per selezione multipla JSON
     → genera Excel nella stessa cartella dei JSON
"""
import json
import logging
import tkinter as tk
from tkinter import filedialog
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# Stili Excel
HEADER_FONT = Font(bold=True, color="FFFFFF", size=11)
HEADER_FILL = PatternFill("solid", fgColor="2F5496")
SUBHEADER_FILL = PatternFill("solid", fgColor="4472C4")
TEXT_FONT = Font(size=10)
WRAP_ALIGNMENT = Alignment(wrap_text=True, vertical="top")
CENTER_ALIGNMENT = Alignment(horizontal="center", vertical="center")
THIN_BORDER = Border(
    left=Side(style="thin"),
    right=Side(style="thin"),
    top=Side(style="thin"),
    bottom=Side(style="thin"),
)

# Emozioni in ordine fisso per colonne consistenti
EKMAN_EMOTIONS = ["anger", "disgust", "fear", "joy", "sadness", "surprise", "neutral"]
FEELIT_EMOTIONS = ["anger", "fear", "joy", "sadness"]
GOEMOTIONS_28 = [
    "admiration", "amusement", "anger", "annoyance", "approval", "caring",
    "confusion", "curiosity", "desire", "disappointment", "disapproval",
    "disgust", "embarrassment", "excitement", "fear", "gratitude", "grief",
    "joy", "love", "nervousness", "neutral", "optimism", "pride",
    "realization", "relief", "remorse", "sadness", "surprise",
]


def select_json_files() -> List[Path]:
    """Apre file dialog per selezione multipla di file JSON."""
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)

    filepaths = filedialog.askopenfilenames(
        title="Seleziona file JSON di analisi emotiva",
        filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
    )

    root.destroy()

    if not filepaths:
        logger.warning("Nessun file selezionato")
        return []

    paths = [Path(f) for f in filepaths]
    logger.info(f"Selezionati {len(paths)} file")
    return paths


def load_json(filepath: Path) -> Dict[str, Any]:
    """Carica e restituisce contenuto JSON."""
    with open(filepath, "r", encoding="utf-8") as f:
        return json.load(f)


def apply_header_style(ws, row: int, col_start: int, col_end: int, fill=None):
    """Applica stile header a un range di celle."""
    use_fill = fill or HEADER_FILL
    for col in range(col_start, col_end + 1):
        cell = ws.cell(row=row, column=col)
        cell.font = HEADER_FONT
        cell.fill = use_fill
        cell.alignment = CENTER_ALIGNMENT
        cell.border = THIN_BORDER


def build_sheet_testi(wb: Workbook, data_list: List[Dict], filenames: List[str]):
    """
    Sheet 1: Testi.
    Colonne: Filename | Target Emotion | Testo IT | Testo EN | Parole IT | Parole EN
    """
    ws = wb.active
    ws.title = "Testi"

    headers = [
        "Filename", "Target Emotion",
        "Testo Italiano", "Testo Inglese",
        "Parole IT", "Parole EN", "Caratteri IT", "Caratteri EN",
        "Modello Traduzione"
    ]

    for col, header in enumerate(headers, 1):
        ws.cell(row=1, column=col, value=header)
    apply_header_style(ws, 1, 1, len(headers))

    for row_idx, (data, fname) in enumerate(zip(data_list, filenames), 2):
        metadata = data.get("metadata", {})
        text = data.get("text", {})

        ws.cell(row=row_idx, column=1, value=fname).font = TEXT_FONT
        ws.cell(row=row_idx, column=2, value=metadata.get("target_emotion", "")).font = TEXT_FONT
        ws.cell(row=row_idx, column=3, value=text.get("original_it", "")).font = TEXT_FONT
        ws.cell(row=row_idx, column=3).alignment = WRAP_ALIGNMENT
        ws.cell(row=row_idx, column=4, value=text.get("translated_en", "")).font = TEXT_FONT
        ws.cell(row=row_idx, column=4).alignment = WRAP_ALIGNMENT
        ws.cell(row=row_idx, column=5, value=metadata.get("text_it_word_count", 0)).font = TEXT_FONT
        ws.cell(row=row_idx, column=6, value=metadata.get("text_en_word_count", 0)).font = TEXT_FONT
        ws.cell(row=row_idx, column=7, value=metadata.get("text_it_char_count", 0)).font = TEXT_FONT
        ws.cell(row=row_idx, column=8, value=metadata.get("text_en_char_count", 0)).font = TEXT_FONT
        ws.cell(row=row_idx, column=9, value=text.get("translation_model", "")).font = TEXT_FONT

        for col in range(1, len(headers) + 1):
            ws.cell(row=row_idx, column=col).border = THIN_BORDER

    ws.column_dimensions["A"].width = 35
    ws.column_dimensions["B"].width = 15
    ws.column_dimensions["C"].width = 60
    ws.column_dimensions["D"].width = 60
    ws.column_dimensions["E"].width = 12
    ws.column_dimensions["F"].width = 12
    ws.column_dimensions["G"].width = 12
    ws.column_dimensions["H"].width = 12
    ws.column_dimensions["I"].width = 30


def build_sheet_analisi(wb: Workbook, data_list: List[Dict], filenames: List[str]):
    """
    Sheet 2: Analisi dettagliata.
    Sezioni: Metadata | Hartmann 7 | GoEmotions 28 | GoEmotions→Ekman 7 | FEEL-IT 4 | Cross-validation
    """
    ws = wb.create_sheet("Analisi")

    # Costruisci headers
    headers = ["Filename", "Target", "Timestamp", "Duration (s)", "Device"]

    # Hartmann
    hartmann_start = len(headers) + 1
    for e in EKMAN_EMOTIONS:
        headers.append(f"H_{e}")
    headers.append("H_dominant")

    # GoEmotions 28
    go28_start = len(headers) + 1
    for e in GOEMOTIONS_28:
        headers.append(f"G28_{e}")
    headers.append("G28_dominant")

    # GoEmotions → Ekman
    go_ekman_start = len(headers) + 1
    for e in EKMAN_EMOTIONS:
        headers.append(f"GE_{e}")
    headers.append("GE_dominant")

    # FEEL-IT
    feelit_start = len(headers) + 1
    for e in FEELIT_EMOTIONS:
        headers.append(f"FI_{e}")
    headers.append("FI_dominant")

    # Cross-validation
    cross_start = len(headers) + 1
    headers.extend([
        "CV_concordant", "CV_hartmann_dom", "CV_feelit_dom", "CV_max_delta",
        "CV_anger_delta", "CV_fear_delta", "CV_joy_delta", "CV_sadness_delta",
    ])

    # Scrivi headers
    for col, header in enumerate(headers, 1):
        ws.cell(row=1, column=col, value=header)
    apply_header_style(ws, 1, 1, len(headers))

    # Colora sezioni diverse
    section_colors = {
        "hartmann": "4472C4",
        "go28": "548235",
        "go_ekman": "7030A0",
        "feelit": "BF8F00",
        "cross": "C00000",
    }

    for col in range(hartmann_start, hartmann_start + len(EKMAN_EMOTIONS) + 1):
        ws.cell(row=1, column=col).fill = PatternFill("solid", fgColor=section_colors["hartmann"])
    for col in range(go28_start, go28_start + len(GOEMOTIONS_28) + 1):
        ws.cell(row=1, column=col).fill = PatternFill("solid", fgColor=section_colors["go28"])
    for col in range(go_ekman_start, go_ekman_start + len(EKMAN_EMOTIONS) + 1):
        ws.cell(row=1, column=col).fill = PatternFill("solid", fgColor=section_colors["go_ekman"])
    for col in range(feelit_start, feelit_start + len(FEELIT_EMOTIONS) + 1):
        ws.cell(row=1, column=col).fill = PatternFill("solid", fgColor=section_colors["feelit"])
    for col in range(cross_start, cross_start + 8):
        ws.cell(row=1, column=col).fill = PatternFill("solid", fgColor=section_colors["cross"])

    # Scrivi dati
    for row_idx, (data, fname) in enumerate(zip(data_list, filenames), 2):
        metadata = data.get("metadata", {})
        analysis = data.get("analysis", {})
        cross = data.get("cross_validation", {})

        col = 1
        ws.cell(row=row_idx, column=col, value=fname); col += 1
        ws.cell(row=row_idx, column=col, value=metadata.get("target_emotion", "")); col += 1
        ws.cell(row=row_idx, column=col, value=metadata.get("timestamp_iso", "")); col += 1
        ws.cell(row=row_idx, column=col, value=metadata.get("analysis_duration_seconds", 0)); col += 1
        ws.cell(row=row_idx, column=col, value=metadata.get("device", "")); col += 1

        # Hartmann
        h_scores = analysis.get("hartmann_ekman_7", {}).get("scores", {})
        for e in EKMAN_EMOTIONS:
            ws.cell(row=row_idx, column=col, value=h_scores.get(e, 0)); col += 1
        ws.cell(row=row_idx, column=col, value=analysis.get("hartmann_ekman_7", {}).get("dominant_emotion", "")); col += 1

        # GoEmotions 28
        g_scores = analysis.get("goemotions_28", {}).get("scores", {})
        for e in GOEMOTIONS_28:
            ws.cell(row=row_idx, column=col, value=g_scores.get(e, 0)); col += 1
        ws.cell(row=row_idx, column=col, value=analysis.get("goemotions_28", {}).get("dominant_emotion", "")); col += 1

        # GoEmotions → Ekman
        ge_scores = analysis.get("goemotions_28", {}).get("aggregated_ekman_7", {})
        for e in EKMAN_EMOTIONS:
            ws.cell(row=row_idx, column=col, value=ge_scores.get(e, 0)); col += 1
        ge_dominant = max(ge_scores, key=ge_scores.get) if ge_scores else ""
        ws.cell(row=row_idx, column=col, value=ge_dominant); col += 1

        # FEEL-IT
        f_scores = analysis.get("feelit_4", {}).get("scores", {})
        for e in FEELIT_EMOTIONS:
            ws.cell(row=row_idx, column=col, value=f_scores.get(e, 0)); col += 1
        ws.cell(row=row_idx, column=col, value=analysis.get("feelit_4", {}).get("dominant_emotion", "")); col += 1

        # Cross-validation
        ws.cell(row=row_idx, column=col, value=cross.get("is_concordant", "")); col += 1
        ws.cell(row=row_idx, column=col, value=cross.get("hartmann_dominant_shared", "")); col += 1
        ws.cell(row=row_idx, column=col, value=cross.get("feelit_dominant", "")); col += 1
        ws.cell(row=row_idx, column=col, value=cross.get("max_delta", 0)); col += 1

        shared = cross.get("shared_emotions_comparison", {})
        for e in ["anger", "fear", "joy", "sadness"]:
            ws.cell(row=row_idx, column=col, value=shared.get(e, {}).get("delta", 0)); col += 1

        # Applica bordi e formato numerico
        for c in range(1, len(headers) + 1):
            cell = ws.cell(row=row_idx, column=c)
            cell.border = THIN_BORDER
            cell.font = TEXT_FONT
            if isinstance(cell.value, float):
                cell.number_format = "0.0000"

    # Auto-width per tutte le colonne (con cap)
    for col_idx in range(1, len(headers) + 1):
        letter = get_column_letter(col_idx)
        header_len = len(str(ws.cell(row=1, column=col_idx).value or ""))
        ws.column_dimensions[letter].width = min(max(header_len + 2, 10), 20)

    # Freeze panes
    ws.freeze_panes = "B2"


def main():
    logger.info("Avvio aggregazione JSON → Excel")

    json_paths = select_json_files()
    if not json_paths:
        logger.info("Nessun file selezionato, uscita")
        return

    data_list = []
    filenames = []
    for path in sorted(json_paths):
        try:
            data = load_json(path)
            data_list.append(data)
            filenames.append(path.name)
            logger.info(f"Caricato: {path.name}")
        except Exception as e:
            logger.error(f"Errore caricamento {path.name}: {e}")

    if not data_list:
        logger.error("Nessun file caricato con successo")
        return

    wb = Workbook()
    build_sheet_testi(wb, data_list, filenames)
    build_sheet_analisi(wb, data_list, filenames)

    # Salva nella stessa cartella del primo JSON
    output_dir = json_paths[0].parent
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_path = output_dir / f"emotion_analysis_aggregate_{timestamp}.xlsx"
    wb.save(str(output_path))

    logger.info(f"Excel salvato: {output_path}")
    print(f"\nFile salvato: {output_path}")


if __name__ == "__main__":
    main()