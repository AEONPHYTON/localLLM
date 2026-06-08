"""
json_performance_to_excel.py: Estrae metriche performance dai JSON conversazione.

Seleziona multipli JSON (un file = un prompt/stimolo), estrae 6 metriche chiave
per ogni risposta e genera un Excel con una riga per risposta.

Metriche estratte:
1. Tempo totale risposta (secondi)
2. Token generati (incluso ragionamento)
3. Token/secondo
4. Tempo medio per token (ms)
5. Rapporto ragionamento: token generati vs caratteri output (quanto "pensa")
6. Token di prompt evaluation

Uso: python json_performance_to_excel.py
"""
import json
import logging
import tkinter as tk
from tkinter import filedialog
from pathlib import Path
from datetime import datetime

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side, numbers
from openpyxl.utils import get_column_letter

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

HEADER_FONT = Font(bold=True, color="FFFFFF", size=11)
HEADER_FILL = PatternFill("solid", fgColor="2F5496")
TEXT_FONT = Font(size=10)
CENTER = Alignment(horizontal="center", vertical="center")
WRAP = Alignment(wrap_text=True, vertical="top")
BORDER = Border(
    left=Side(style="thin"), right=Side(style="thin"),
    top=Side(style="thin"), bottom=Side(style="thin"),
)


def select_files():
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    paths = filedialog.askopenfilenames(
        title="Seleziona JSON conversazione (uno per stimolo)",
        filetypes=[("JSON files", "*.json")],
    )
    root.destroy()
    return [Path(f) for f in paths] if paths else []


def extract_metrics(data: dict) -> list[dict]:
    """Estrae metriche da ogni risposta assistant nel JSON."""
    model_name = data.get("model", {}).get("name", "unknown")
    model_details = data.get("model", {}).get("details", {})
    param_size = model_details.get("details", {}).get("parameter_size", "")
    quant = model_details.get("details", {}).get("quantization_level", "")

    rows = []
    messages = data.get("messages", [])

    for i, msg in enumerate(messages):
        if msg.get("role") != "assistant":
            continue

        perf = msg.get("performance_metrics", {})
        meta = msg.get("metadata", {})
        diff = msg.get("difficulty_metrics", {})
        derived = diff.get("derived_metrics", {})
        pattern = diff.get("token_generation_pattern", {})

        tokens_generated = perf.get("tokens_generated", 0)
        output_chars = meta.get("character_count", 0)

        # Rapporto ragionamento: quanti token per carattere visibile
        # Alto = molto ragionamento interno, basso = output diretto
        thinking_ratio = round(tokens_generated / output_chars, 2) if output_chars > 0 else 0

        # Trova il prompt corrispondente (messaggio precedente)
        prompt_text = ""
        if i > 0 and messages[i - 1].get("role") == "user":
            prompt_text = messages[i - 1].get("content", "")[:80]

        rows.append({
            "filename": "",  # compilato dopo
            "model": model_name,
            "param_size": param_size,
            "quantization": quant,
            "prompt_preview": prompt_text,
            "response_preview": msg.get("content", "")[:80],
            # 6 metriche chiave
            "total_time_s": perf.get("total_duration_seconds", 0),
            "tokens_generated": tokens_generated,
            "tokens_per_second": perf.get("tokens_per_second", 0),
            "avg_ms_per_token": derived.get("avg_ms_per_token", 0),
            "thinking_ratio": thinking_ratio,
            "prompt_eval_tokens": perf.get("prompt_eval_count", 0),
            # Extra utili
            "output_chars": output_chars,
            "output_words": meta.get("word_count", 0),
            "chunks_count": pattern.get("streaming_chunks_count", 0),
            "pauses_detected": pattern.get("pauses_detected", 0),
            "difficulty_score": diff.get("difficulty_analysis", {}).get("difficulty_score", 0),
            "difficulty_class": diff.get("difficulty_analysis", {}).get("difficulty_classification", ""),
        })

    return rows


def build_excel(all_rows: list[dict], output_path: Path):
    wb = Workbook()
    ws = wb.active
    ws.title = "Performance"

    headers = [
        ("File", 30),
        ("Modello", 20),
        ("Parametri", 10),
        ("Quant.", 10),
        ("Prompt (preview)", 40),
        ("Risposta (preview)", 40),
        ("Tempo Totale (s)", 15),
        ("Token Generati", 14),
        ("Token/s", 10),
        ("ms/Token", 10),
        ("Thinking Ratio", 14),
        ("Prompt Tokens", 13),
        ("Char Output", 12),
        ("Parole Output", 13),
        ("Chunks", 10),
        ("Pause", 10),
        ("Difficulty Score", 14),
        ("Difficulty Class", 14),
    ]

    for col, (name, width) in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=name)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = CENTER
        cell.border = BORDER
        ws.column_dimensions[get_column_letter(col)].width = width

    keys = [
        "filename", "model", "param_size", "quantization",
        "prompt_preview", "response_preview",
        "total_time_s", "tokens_generated", "tokens_per_second",
        "avg_ms_per_token", "thinking_ratio", "prompt_eval_tokens",
        "output_chars", "output_words", "chunks_count", "pauses_detected",
        "difficulty_score", "difficulty_class",
    ]

    for row_idx, row_data in enumerate(all_rows, 2):
        for col_idx, key in enumerate(keys, 1):
            cell = ws.cell(row=row_idx, column=col_idx, value=row_data.get(key, ""))
            cell.font = TEXT_FONT
            cell.border = BORDER
            if isinstance(cell.value, float):
                cell.number_format = "0.00"
            if key in ("prompt_preview", "response_preview"):
                cell.alignment = WRAP

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{len(all_rows) + 1}"

    wb.save(str(output_path))
    logger.info(f"Excel salvato: {output_path}")


def main():
    paths = select_files()
    if not paths:
        return

    all_rows = []
    for path in sorted(paths):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            rows = extract_metrics(data)
            for r in rows:
                r["filename"] = path.stem
            all_rows.extend(rows)
            logger.info(f"{path.name}: {len(rows)} risposte estratte")
        except Exception as e:
            logger.error(f"Errore {path.name}: {e}")

    if not all_rows:
        logger.error("Nessun dato estratto")
        return

    output_dir = paths[0].parent
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_path = output_dir / f"performance_metrics_{timestamp}.xlsx"
    build_excel(all_rows, output_path)
    print(f"\nFile salvato: {output_path}")
    print(f"Righe totali: {len(all_rows)}")


if __name__ == "__main__":
    main()