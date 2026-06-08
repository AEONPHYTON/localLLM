# """
# analisi_esperimento.py: Analisi completa esperimento riconoscimento emotivo.
#
# Legge il foglio 'risultati' dall'Excel e genera un nuovo Excel con:
# - Sheet 1: Panoramica per prompt (accuracy, concordanza, statistiche)
# - Sheet 2: Panoramica per modello (accuracy media, ranking)
# - Sheet 3: Per categoria modello (piccoli <4B, medi 4-9B, commerciali)
# - Sheet 4: Solo risposte con somma=100 (dati puliti)
# - Sheet 5: Matrice confusione (emozione target vs emozione predetta)
# - Sheet 6: Confronto con FEEL-IT benchmark
#
# Uso: python analisi_esperimento.py
#      → seleziona il file Excel dell'esperimento
# """
# import json
# import logging
# import tkinter as tk
# from tkinter import filedialog
# from pathlib import Path
# from datetime import datetime
# from collections import Counter
#
# import pandas as pd
# import numpy as np
# from openpyxl import Workbook
# from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
# from openpyxl.utils import get_column_letter
# from openpyxl.utils.dataframe import dataframe_to_rows
#
# logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
# logger = logging.getLogger(__name__)
#
# # Stili
# H_FONT = Font(bold=True, color="FFFFFF", size=11)
# H_FILL = PatternFill("solid", fgColor="2F5496")
# GREEN_FILL = PatternFill("solid", fgColor="C6EFCE")
# RED_FILL = PatternFill("solid", fgColor="FFC7CE")
# YELLOW_FILL = PatternFill("solid", fgColor="FFEB9C")
# BORDER = Border(
#     left=Side(style="thin"), right=Side(style="thin"),
#     top=Side(style="thin"), bottom=Side(style="thin"),
# )
# CENTER = Alignment(horizontal="center", vertical="center")
# WRAP = Alignment(wrap_text=True, vertical="top")
#
# # Mapping target emotion per prompt (dal foglio Testi)
# PROMPT_TARGETS = {
#     1: "sadness", 2: "fear", 3: "anger", 4: "neutral",
#     5: "fear", 6: "sadness", 7: "joy", 8: "neutral",
#     9: "anger", 10: "anger", 11: "neutral", 12: "joy",
#     13: "sadness", 14: "fear", 15: "joy", 16: "joy",
# }
#
# # Mapping emozioni IT→colonna
# EMOTION_COLS = {
#     "anger": "Rabbia", "joy": "Gioia", "sadness": "Tristezza",
#     "fear": "Paura", "neutral": "Neutro",
# }
#
# # Classificazione modelli
# MODEL_CATEGORIES = {
#     "nemotron-3nano:4b": "locale_piccolo",
#     "deepseek-r1:1.5b": "locale_piccolo",
#     "deepseek-r1:7b": "locale_medio",
#     "tinyllama:1.1b": "locale_piccolo",
#     "phi3:mini": "locale_piccolo",
#     "phi3.5:latest": "locale_piccolo",
#     "nous-hermes2:latest": "locale_medio",
#     "zephyr:7b": "locale_medio",
#     "mistral:7b": "locale_medio",
#     "vicuna:13b-q4_K_M": "locale_medio",
#     "qwen2.5:7b": "locale_medio",
#     "qwen3.5:9b": "locale_medio",
#     "llama3.2:3b": "locale_piccolo",
#     "llama3.1:8b": "locale_medio",
#     "gemma2:2b": "locale_piccolo",
#     "gemma2:9b": "locale_medio",
#     "gemma4:e4b": "locale_medio",
#     # Commerciali
#     "Gemini 3 veloce": "commerciale",
#     "perplexity": "commerciale",
#     "Claude Sonnet  4.5": "commerciale",
#     "Claude Sonnet 4.5": "commerciale",
#     "Claude Sonnet 4.6": "commerciale",
#     "ChatGPT 5.3": "commerciale",
#     "DeepSeek Istant": "commerciale",
#     "DeepSeek Instant": "commerciale",
#     "Qwen 3.6 Plus automatico": "commerciale",
#     "Qwen 3.5 Plus automatico": "commerciale",
# }
#
#
# def select_file():
#     root = tk.Tk()
#     root.withdraw()
#     root.attributes("-topmost", True)
#     path = filedialog.askopenfilename(
#         title="Seleziona Excel esperimento",
#         filetypes=[("Excel files", "*.xlsx")],
#     )
#     root.destroy()
#     return Path(path) if path else None
#
#
# def load_data(filepath):
#     """Carica foglio risultati e Testi."""
#     # Leggi risultati senza header (la riga 0 è un header ripetuto nei dati)
#     df = pd.read_excel(filepath, sheet_name="risultati", header=None)
#     df.columns = ["Modello", "Prompt", "Rabbia", "Gioia", "Tristezza", "Paura", "Neutro", "totale", "extra"]
#     df = df.drop(columns=["extra"], errors="ignore")
#     # Rimuovi tutte le righe di intestazione ripetute
#     df = df[df["Prompt"].astype(str).str.strip() != "Prompt"]
#     df = df.dropna(subset=["Modello", "Prompt"])
#     # Converti colonne numeriche
#     for col in ["Prompt", "Rabbia", "Gioia", "Tristezza", "Paura", "Neutro", "totale"]:
#         df[col] = pd.to_numeric(df[col], errors="coerce")
#     df = df.dropna(subset=["Prompt"])
#     df["Prompt"] = df["Prompt"].astype(int)
#
#     # Aggiungi target emotion
#     df["target"] = df["Prompt"].map(PROMPT_TARGETS)
#     df["target_col"] = df["target"].map(EMOTION_COLS)
#
#     # Rimuovi righe con valori emozione tutti NaN
#     emo_cols = ["Rabbia", "Gioia", "Tristezza", "Paura", "Neutro"]
#     df = df.dropna(subset=emo_cols, how="all")
#     df[emo_cols] = df[emo_cols].fillna(0)
#     # Calcola emozione dominante
#     df["dominante"] = df[emo_cols].idxmax(axis=1)
#     df["dominante_en"] = df["dominante"].map({v: k for k, v in EMOTION_COLS.items()})
#
#     # Accuracy: dominante == target
#     df["corretto"] = (df["dominante"] == df["target_col"]).astype(int)
#
#     # Somma corretta
#     df["somma_ok"] = (df["totale"] == 100).astype(int)
#
#     # Score target: percentuale assegnata all'emozione target
#     df["score_target"] = df.apply(
#         lambda r: r[EMOTION_COLS.get(r["target"], "")] if EMOTION_COLS.get(r["target"], "") in r.index else 0,
#         axis=1
#     )
#
#     # Categoria modello
#     df["categoria"] = df["Modello"].map(MODEL_CATEGORIES).fillna("altro")
#
#     # Leggi Testi per FEEL-IT benchmark
#     try:
#         df_testi = pd.read_excel(filepath, sheet_name="Analisi")
#     except:
#         df_testi = None
#
#     return df, df_testi
#
#
# def style_sheet(ws, num_cols, num_rows):
#     """Applica stili base al foglio."""
#     for col in range(1, num_cols + 1):
#         cell = ws.cell(row=1, column=col)
#         cell.font = H_FONT
#         cell.fill = H_FILL
#         cell.alignment = CENTER
#         cell.border = BORDER
#     for row in range(2, num_rows + 1):
#         for col in range(1, num_cols + 1):
#             cell = ws.cell(row=row, column=col)
#             cell.border = BORDER
#             if isinstance(cell.value, float):
#                 cell.number_format = "0.00"
#
#
# def auto_width(ws, max_width=25):
#     for col in ws.columns:
#         max_len = max(len(str(cell.value or "")) for cell in col)
#         ws.column_dimensions[get_column_letter(col[0].column)].width = min(max_len + 2, max_width)
#
#
# def sheet_panoramica_prompt(wb, df):
#     """Sheet 1: una riga per prompt con statistiche aggregate."""
#     ws = wb.active
#     ws.title = "Per Prompt"
#
#     headers = [
#         "Prompt", "Target", "N Modelli", "Corretti", "Accuracy %",
#         "Somme Sbagliate", "Media Target %", "Mediana Target %",
#         "Dev St Target %", "Min Target %", "Max Target %",
#         "Moda Dominante", "Concordanza %",
#     ]
#     for col, h in enumerate(headers, 1):
#         ws.cell(row=1, column=col, value=h)
#
#     for i, prompt_id in enumerate(sorted(df["Prompt"].unique()), 2):
#         sub = df[df["Prompt"] == prompt_id]
#         target = PROMPT_TARGETS.get(prompt_id, "?")
#         n = len(sub)
#         corretti = sub["corretto"].sum()
#         accuracy = round(corretti / n * 100, 1) if n > 0 else 0
#         somme_err = n - sub["somma_ok"].sum()
#         media_t = round(sub["score_target"].mean(), 1)
#         mediana_t = round(sub["score_target"].median(), 1)
#         devst_t = round(sub["score_target"].std(), 1)
#         min_t = sub["score_target"].min()
#         max_t = sub["score_target"].max()
#         moda_dom = sub["dominante_en"].mode().iloc[0] if len(sub["dominante_en"].mode()) > 0 else "?"
#         concordanza = round(sub["dominante_en"].value_counts().iloc[0] / n * 100, 1) if n > 0 else 0
#
#         vals = [prompt_id, target, n, corretti, accuracy, somme_err,
#                 media_t, mediana_t, devst_t, min_t, max_t, moda_dom, concordanza]
#         for col, v in enumerate(vals, 1):
#             ws.cell(row=i, column=col, value=v)
#
#         # Colora accuracy
#         acc_cell = ws.cell(row=i, column=5)
#         if accuracy >= 80:
#             acc_cell.fill = GREEN_FILL
#         elif accuracy >= 50:
#             acc_cell.fill = YELLOW_FILL
#         else:
#             acc_cell.fill = RED_FILL
#
#     style_sheet(ws, len(headers), i)
#     auto_width(ws)
#
#
# def sheet_panoramica_modello(wb, df):
#     """Sheet 2: una riga per modello con accuracy su tutti i prompt."""
#     ws = wb.create_sheet("Per Modello")
#
#     headers = [
#         "Modello", "Categoria", "N Prompt", "Corretti", "Accuracy %",
#         "Somme Sbagliate", "Media Score Target %",
#         "Acc. Anger", "Acc. Joy", "Acc. Sadness", "Acc. Fear", "Acc. Neutral",
#     ]
#     for col, h in enumerate(headers, 1):
#         ws.cell(row=1, column=col, value=h)
#
#     models_sorted = df.groupby("Modello")["corretto"].mean().sort_values(ascending=False).index
#
#     for i, model in enumerate(models_sorted, 2):
#         sub = df[df["Modello"] == model]
#         n = len(sub)
#         corretti = sub["corretto"].sum()
#         accuracy = round(corretti / n * 100, 1) if n > 0 else 0
#         somme_err = n - sub["somma_ok"].sum()
#         media_score = round(sub["score_target"].mean(), 1)
#         cat = MODEL_CATEGORIES.get(model, "altro")
#
#         # Accuracy per emozione target
#         acc_per_emo = {}
#         for emo in ["anger", "joy", "sadness", "fear", "neutral"]:
#             emo_sub = sub[sub["target"] == emo]
#             if len(emo_sub) > 0:
#                 acc_per_emo[emo] = round(emo_sub["corretto"].mean() * 100, 1)
#             else:
#                 acc_per_emo[emo] = "-"
#
#         vals = [model, cat, n, corretti, accuracy, somme_err, media_score,
#                 acc_per_emo["anger"], acc_per_emo["joy"],
#                 acc_per_emo["sadness"], acc_per_emo["fear"], acc_per_emo["neutral"]]
#         for col, v in enumerate(vals, 1):
#             ws.cell(row=i, column=col, value=v)
#
#         acc_cell = ws.cell(row=i, column=5)
#         if accuracy >= 80:
#             acc_cell.fill = GREEN_FILL
#         elif accuracy >= 50:
#             acc_cell.fill = YELLOW_FILL
#         else:
#             acc_cell.fill = RED_FILL
#
#     style_sheet(ws, len(headers), i)
#     auto_width(ws)
#
#
# def sheet_per_categoria(wb, df):
#     """Sheet 3: statistiche aggregate per categoria modello."""
#     ws = wb.create_sheet("Per Categoria")
#
#     headers = [
#         "Categoria", "N Modelli", "N Risposte", "Accuracy %",
#         "Media Score Target %", "Somme Sbagliate %",
#         "Acc. Anger", "Acc. Joy", "Acc. Sadness", "Acc. Fear", "Acc. Neutral",
#     ]
#     for col, h in enumerate(headers, 1):
#         ws.cell(row=1, column=col, value=h)
#
#     row = 2
#     for cat in ["locale_piccolo", "locale_medio", "commerciale"]:
#         sub = df[df["categoria"] == cat]
#         if len(sub) == 0:
#             continue
#         n_modelli = sub["Modello"].nunique()
#         n_risposte = len(sub)
#         accuracy = round(sub["corretto"].mean() * 100, 1)
#         media_score = round(sub["score_target"].mean(), 1)
#         somme_err_pct = round((1 - sub["somma_ok"].mean()) * 100, 1)
#
#         acc_per_emo = {}
#         for emo in ["anger", "joy", "sadness", "fear", "neutral"]:
#             emo_sub = sub[sub["target"] == emo]
#             acc_per_emo[emo] = round(emo_sub["corretto"].mean() * 100, 1) if len(emo_sub) > 0 else "-"
#
#         vals = [cat, n_modelli, n_risposte, accuracy, media_score, somme_err_pct,
#                 acc_per_emo["anger"], acc_per_emo["joy"],
#                 acc_per_emo["sadness"], acc_per_emo["fear"], acc_per_emo["neutral"]]
#         for col, v in enumerate(vals, 1):
#             ws.cell(row=row, column=col, value=v)
#         row += 1
#
#     style_sheet(ws, len(headers), row - 1)
#     auto_width(ws)
#
#
# def sheet_dati_puliti(wb, df):
#     """Sheet 4: solo risposte con somma=100."""
#     ws = wb.create_sheet("Dati Puliti (somma=100)")
#
#     df_clean = df[df["somma_ok"] == 1].copy()
#     headers = [
#         "Modello", "Categoria", "Prompt", "Target",
#         "Rabbia", "Gioia", "Tristezza", "Paura", "Neutro",
#         "Dominante", "Corretto", "Score Target %",
#     ]
#     for col, h in enumerate(headers, 1):
#         ws.cell(row=1, column=col, value=h)
#
#     for i, (_, r) in enumerate(df_clean.iterrows(), 2):
#         vals = [r["Modello"], r["categoria"], r["Prompt"], r["target"],
#                 r["Rabbia"], r["Gioia"], r["Tristezza"], r["Paura"], r["Neutro"],
#                 r["dominante_en"], r["corretto"], r["score_target"]]
#         for col, v in enumerate(vals, 1):
#             ws.cell(row=i, column=col, value=v)
#
#     # Stats in fondo
#     row = i + 2
#     ws.cell(row=row, column=1, value="STATISTICHE DATI PULITI").font = Font(bold=True)
#     row += 1
#     ws.cell(row=row, column=1, value="Totale risposte pulite")
#     ws.cell(row=row, column=2, value=len(df_clean))
#     row += 1
#     ws.cell(row=row, column=1, value="Risposte escluse (somma≠100)")
#     ws.cell(row=row, column=2, value=len(df) - len(df_clean))
#     row += 1
#     ws.cell(row=row, column=1, value="Accuracy % (puliti)")
#     ws.cell(row=row, column=2, value=round(df_clean["corretto"].mean() * 100, 1))
#     row += 1
#     ws.cell(row=row, column=1, value="Media Score Target % (puliti)")
#     ws.cell(row=row, column=2, value=round(df_clean["score_target"].mean(), 1))
#
#     style_sheet(ws, len(headers), i)
#     auto_width(ws)
#
#
# def sheet_matrice_confusione(wb, df):
#     """Sheet 5: matrice confusione emozione target vs predetta."""
#     ws = wb.create_sheet("Matrice Confusione")
#
#     emotions = ["anger", "joy", "sadness", "fear", "neutral"]
#     emo_it = ["Rabbia", "Gioia", "Tristezza", "Paura", "Neutro"]
#
#     ws.cell(row=1, column=1, value="Target ↓ / Predetto →")
#     for col, e in enumerate(emo_it, 2):
#         ws.cell(row=1, column=col, value=e)
#     ws.cell(row=1, column=len(emo_it) + 2, value="Totale")
#     ws.cell(row=1, column=len(emo_it) + 3, value="Accuracy %")
#
#     for row_idx, (target, target_it) in enumerate(zip(emotions, emo_it), 2):
#         ws.cell(row=row_idx, column=1, value=target_it)
#         sub = df[df["target"] == target]
#         total = len(sub)
#
#         for col_idx, pred_it in enumerate(emo_it, 2):
#             count = len(sub[sub["dominante"] == pred_it])
#             cell = ws.cell(row=row_idx, column=col_idx, value=count)
#             # Evidenzia diagonale (corretti)
#             if col_idx - 2 == row_idx - 2:
#                 if count > 0:
#                     cell.fill = GREEN_FILL
#
#         ws.cell(row=row_idx, column=len(emo_it) + 2, value=total)
#         corretti = len(sub[sub["corretto"] == 1])
#         ws.cell(row=row_idx, column=len(emo_it) + 3,
#                 value=round(corretti / total * 100, 1) if total > 0 else 0)
#
#     style_sheet(ws, len(emo_it) + 3, len(emotions) + 1)
#     auto_width(ws)
#
#
# def sheet_confronto_feelit(wb, df, df_analisi):
#     """Sheet 6: confronto score modelli LLM vs FEEL-IT benchmark."""
#     ws = wb.create_sheet("Confronto FEEL-IT")
#
#     if df_analisi is None:
#         ws.cell(row=1, column=1, value="Foglio Analisi non disponibile")
#         return
#
#     headers = [
#         "Prompt", "Target", "FEEL-IT Dominant", "FEEL-IT Score %",
#         "Media LLM Score Target %", "Delta FEEL-IT vs LLM",
#         "LLM Accuracy %", "N Modelli Concordi con FEEL-IT",
#     ]
#     for col, h in enumerate(headers, 1):
#         ws.cell(row=1, column=col, value=h)
#
#     # Mappa FEEL-IT scores dal foglio Analisi
#     fi_map = {
#         "anger": "FI_anger", "fear": "FI_fear",
#         "joy": "FI_joy", "sadness": "FI_sadness",
#     }
#
#     for i, prompt_id in enumerate(sorted(df["Prompt"].unique()), 2):
#         target = PROMPT_TARGETS.get(prompt_id, "?")
#         sub = df[df["Prompt"] == prompt_id]
#
#         # FEEL-IT data
#         fi_row = df_analisi[df_analisi.iloc[:, 0] == prompt_id]
#         fi_dominant = ""
#         fi_score = 0
#         if len(fi_row) > 0 and target in fi_map:
#             fi_col = fi_map.get(target)
#             if fi_col in df_analisi.columns:
#                 fi_score = round(float(fi_row[fi_col].iloc[0] or 0) * 100, 1)
#             fi_dom_col = "FI_dominant" if "FI_dominant" in df_analisi.columns else None
#             if fi_dom_col:
#                 fi_dominant = fi_row[fi_dom_col].iloc[0] or ""
#
#         media_llm = round(sub["score_target"].mean(), 1)
#         delta = round(fi_score - media_llm, 1)
#         accuracy = round(sub["corretto"].mean() * 100, 1)
#
#         # Quanti modelli hanno stessa dominante di FEEL-IT
#         concordi = len(sub[sub["dominante_en"] == fi_dominant]) if fi_dominant else 0
#
#         vals = [prompt_id, target, fi_dominant, fi_score,
#                 media_llm, delta, accuracy, concordi]
#         for col, v in enumerate(vals, 1):
#             ws.cell(row=i, column=col, value=v)
#
#     style_sheet(ws, len(headers), i)
#     auto_width(ws)
#
#
# def main():
#     filepath = select_file()
#     if not filepath:
#         return
#
#     logger.info(f"Caricamento: {filepath}")
#     df, df_analisi = load_data(filepath)
#     logger.info(f"Righe caricate: {len(df)}")
#     logger.info(f"Modelli: {df['Modello'].nunique()}")
#     logger.info(f"Prompt: {df['Prompt'].nunique()}")
#
#     # Aggiorna PROMPT_TARGETS dal foglio Testi se possibile
#     try:
#         df_testi = pd.read_excel(filepath, sheet_name="Testi")
#         for _, row in df_testi.iterrows():
#             codice = row.get("codice")
#             target = row.get("Target Emotion")
#             if codice and target:
#                 PROMPT_TARGETS[int(codice)] = target
#         logger.info(f"Target aggiornati da foglio Testi: {PROMPT_TARGETS}")
#     except Exception as e:
#         logger.warning(f"Impossibile leggere foglio Testi: {e}")
#
#     # Ricalcola colonne derivate con target aggiornati
#     df["target"] = df["Prompt"].map(PROMPT_TARGETS)
#     df["target_col"] = df["target"].map(EMOTION_COLS)
#     df["corretto"] = (df["dominante"] == df["target_col"]).astype(int)
#     df["score_target"] = df.apply(
#         lambda r: r[EMOTION_COLS.get(r["target"], "")] if EMOTION_COLS.get(r["target"], "") in r.index else 0,
#         axis=1
#     )
#
#     wb = Workbook()
#     sheet_panoramica_prompt(wb, df)
#     sheet_panoramica_modello(wb, df)
#     sheet_per_categoria(wb, df)
#     sheet_dati_puliti(wb, df)
#     sheet_matrice_confusione(wb, df)
#     sheet_confronto_feelit(wb, df, df_analisi)
#
#     timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
#     output_path = filepath.parent / f"analisi_esperimento_{timestamp}.xlsx"
#     wb.save(str(output_path))
#     logger.info(f"Analisi salvata: {output_path}")
#     print(f"\nFile salvato: {output_path}")
#     print(f"\nRiepilogo:")
#     print(f"  Modelli: {df['Modello'].nunique()}")
#     print(f"  Prompt: {df['Prompt'].nunique()}")
#     print(f"  Risposte totali: {len(df)}")
#     print(f"  Accuracy complessiva: {round(df['corretto'].mean()*100,1)}%")
#     print(f"  Somme sbagliate: {len(df[df['somma_ok']==0])}")
#
#
# if __name__ == "__main__":
#     main()



"""
analisi_esperimento.py: Analisi completa esperimento riconoscimento emotivo.

Legge il foglio 'risultati' dall'Excel e genera un nuovo Excel con:
- Sheet 1: Panoramica per prompt (accuracy, concordanza, statistiche)
- Sheet 2: Panoramica per modello (accuracy media, ranking)
- Sheet 3: Per categoria modello (piccoli <4B, medi 4-9B, commerciali)
- Sheet 4: Solo risposte con somma=100 (dati puliti)
- Sheet 5: Matrice confusione (emozione target vs emozione predetta)
- Sheet 6: Confronto con FEEL-IT benchmark

Uso: python analisi_esperimento.py
     → seleziona il file Excel dell'esperimento
"""
import json
import logging
import tkinter as tk
from tkinter import filedialog
from pathlib import Path
from datetime import datetime
from collections import Counter

import pandas as pd
import numpy as np
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.utils.dataframe import dataframe_to_rows

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

# Stili
H_FONT = Font(bold=True, color="FFFFFF", size=11)
H_FILL = PatternFill("solid", fgColor="2F5496")
GREEN_FILL = PatternFill("solid", fgColor="C6EFCE")
RED_FILL = PatternFill("solid", fgColor="FFC7CE")
YELLOW_FILL = PatternFill("solid", fgColor="FFEB9C")
BORDER = Border(
    left=Side(style="thin"), right=Side(style="thin"),
    top=Side(style="thin"), bottom=Side(style="thin"),
)
CENTER = Alignment(horizontal="center", vertical="center")
WRAP = Alignment(wrap_text=True, vertical="top")

# Mapping target emotion per prompt (dal foglio Testi)
PROMPT_TARGETS = {
    1: "sadness", 2: "fear", 3: "anger", 4: "neutral",
    5: "fear", 6: "sadness", 7: "joy", 8: "neutral",
    9: "anger", 10: "anger", 11: "neutral", 12: "joy",
    13: "sadness", 14: "fear", 15: "joy", 16: "joy",
}

# Mapping emozioni IT→colonna
EMOTION_COLS = {
    "anger": "Rabbia", "joy": "Gioia", "sadness": "Tristezza",
    "fear": "Paura", "neutral": "Neutro",
}

# Classificazione modelli
MODEL_CATEGORIES = {
    "nemotron-3nano:4b": "locale_piccolo",
    "deepseek-r1:1.5b": "locale_piccolo",
    "deepseek-r1:7b": "locale_medio",
    "tinyllama:1.1b": "locale_piccolo",
    "phi3:mini": "locale_piccolo",
    "phi3.5:latest": "locale_piccolo",
    "nous-hermes2:latest": "locale_medio",
    "zephyr:7b": "locale_medio",
    "mistral:7b": "locale_medio",
    "vicuna:13b-q4_K_M": "locale_medio",
    "qwen2.5:7b": "locale_medio",
    "qwen3.5:9b": "locale_medio",
    "llama3.2:3b": "locale_piccolo",
    "llama3.1:8b": "locale_medio",
    "gemma2:2b": "locale_piccolo",
    "gemma2:9b": "locale_medio",
    "gemma4:e4b": "locale_medio",
    # Commerciali
    "Gemini 3 veloce": "commerciale",
    "perplexity": "commerciale",
    "Claude Sonnet  4.5": "commerciale",
    "Claude Sonnet 4.5": "commerciale",
    "Claude Sonnet 4.6": "commerciale",
    "ChatGPT 5.3": "commerciale",
    "DeepSeek Istant": "commerciale",
    "DeepSeek Instant": "commerciale",
    "Qwen 3.6 Plus automatico": "commerciale",
    "Qwen 3.5 Plus automatico": "commerciale",
}


def select_file():
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    path = filedialog.askopenfilename(
        title="Seleziona Excel esperimento",
        filetypes=[("Excel files", "*.xlsx")],
    )
    root.destroy()
    return Path(path) if path else None


def load_data(filepath):
    """Carica foglio risultati e Testi."""
    # Leggi risultati senza header (la riga 0 è un header ripetuto nei dati)
    df = pd.read_excel(filepath, sheet_name="risultati", header=None)
    df.columns = ["Modello", "Prompt", "Rabbia", "Gioia", "Tristezza", "Paura", "Neutro", "totale", "extra"]
    df = df.drop(columns=["extra"], errors="ignore")
    # Rimuovi tutte le righe di intestazione ripetute
    df = df[df["Prompt"].astype(str).str.strip() != "Prompt"]
    df = df.dropna(subset=["Modello", "Prompt"])
    # Converti colonne numeriche
    for col in ["Prompt", "Rabbia", "Gioia", "Tristezza", "Paura", "Neutro", "totale"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna(subset=["Prompt"])
    df["Prompt"] = df["Prompt"].astype(int)

    # Aggiungi target emotion
    df["target"] = df["Prompt"].map(PROMPT_TARGETS)
    df["target_col"] = df["target"].map(EMOTION_COLS)

    # Rimuovi righe con valori emozione tutti NaN
    emo_cols = ["Rabbia", "Gioia", "Tristezza", "Paura", "Neutro"]
    df = df.dropna(subset=emo_cols, how="all")
    df[emo_cols] = df[emo_cols].fillna(0)
    # Calcola emozione dominante
    df["dominante"] = df[emo_cols].idxmax(axis=1)
    df["dominante_en"] = df["dominante"].map({v: k for k, v in EMOTION_COLS.items()})

    # Accuracy: dominante == target
    df["corretto"] = (df["dominante"] == df["target_col"]).astype(int)

    # Somma corretta
    df["somma_ok"] = (df["totale"] == 100).astype(int)

    # Score target: percentuale assegnata all'emozione target
    df["score_target"] = df.apply(
        lambda r: r[EMOTION_COLS.get(r["target"], "")] if EMOTION_COLS.get(r["target"], "") in r.index else 0,
        axis=1
    )

    # Categoria modello
    df["categoria"] = df["Modello"].map(MODEL_CATEGORIES).fillna("altro")

    # Leggi Testi per FEEL-IT benchmark
    try:
        df_testi = pd.read_excel(filepath, sheet_name="Analisi")
    except:
        df_testi = None

    return df, df_testi


def style_sheet(ws, num_cols, num_rows):
    """Applica stili base al foglio."""
    for col in range(1, num_cols + 1):
        cell = ws.cell(row=1, column=col)
        cell.font = H_FONT
        cell.fill = H_FILL
        cell.alignment = CENTER
        cell.border = BORDER
    for row in range(2, num_rows + 1):
        for col in range(1, num_cols + 1):
            cell = ws.cell(row=row, column=col)
            cell.border = BORDER
            if isinstance(cell.value, float):
                cell.number_format = "0.00"


def auto_width(ws, max_width=25):
    for col in ws.columns:
        max_len = max(len(str(cell.value or "")) for cell in col)
        ws.column_dimensions[get_column_letter(col[0].column)].width = min(max_len + 2, max_width)


def sheet_panoramica_prompt(wb, df):
    """Sheet 1: una riga per prompt con statistiche aggregate."""
    ws = wb.active
    ws.title = "Per Prompt"

    headers = [
        "Prompt", "Target", "N Modelli", "Corretti", "Accuracy %",
        "Somme Sbagliate", "Media Target %", "Mediana Target %",
        "Dev St Target %", "Min Target %", "Max Target %",
        "Moda Dominante", "Concordanza %",
    ]
    for col, h in enumerate(headers, 1):
        ws.cell(row=1, column=col, value=h)

    for i, prompt_id in enumerate(sorted(df["Prompt"].unique()), 2):
        sub = df[df["Prompt"] == prompt_id]
        target = PROMPT_TARGETS.get(prompt_id, "?")
        n = len(sub)
        corretti = sub["corretto"].sum()
        accuracy = round(corretti / n * 100, 1) if n > 0 else 0
        somme_err = n - sub["somma_ok"].sum()
        media_t = round(sub["score_target"].mean(), 1)
        mediana_t = round(sub["score_target"].median(), 1)
        devst_t = round(sub["score_target"].std(), 1)
        min_t = sub["score_target"].min()
        max_t = sub["score_target"].max()
        moda_dom = sub["dominante_en"].mode().iloc[0] if len(sub["dominante_en"].mode()) > 0 else "?"
        concordanza = round(sub["dominante_en"].value_counts().iloc[0] / n * 100, 1) if n > 0 else 0

        vals = [prompt_id, target, n, corretti, accuracy, somme_err,
                media_t, mediana_t, devst_t, min_t, max_t, moda_dom, concordanza]
        for col, v in enumerate(vals, 1):
            ws.cell(row=i, column=col, value=v)

        # Colora accuracy
        acc_cell = ws.cell(row=i, column=5)
        if accuracy >= 80:
            acc_cell.fill = GREEN_FILL
        elif accuracy >= 50:
            acc_cell.fill = YELLOW_FILL
        else:
            acc_cell.fill = RED_FILL

    style_sheet(ws, len(headers), i)
    auto_width(ws)


def sheet_panoramica_modello(wb, df):
    """Sheet 2: una riga per modello con accuracy su tutti i prompt."""
    ws = wb.create_sheet("Per Modello")

    headers = [
        "Modello", "Categoria", "N Prompt", "Corretti", "Accuracy %",
        "Somme Sbagliate", "Media Score Target %",
        "Acc. Anger", "Acc. Joy", "Acc. Sadness", "Acc. Fear", "Acc. Neutral",
    ]
    for col, h in enumerate(headers, 1):
        ws.cell(row=1, column=col, value=h)

    models_sorted = df.groupby("Modello")["corretto"].mean().sort_values(ascending=False).index

    for i, model in enumerate(models_sorted, 2):
        sub = df[df["Modello"] == model]
        n = len(sub)
        corretti = sub["corretto"].sum()
        accuracy = round(corretti / n * 100, 1) if n > 0 else 0
        somme_err = n - sub["somma_ok"].sum()
        media_score = round(sub["score_target"].mean(), 1)
        cat = MODEL_CATEGORIES.get(model, "altro")

        # Accuracy per emozione target
        acc_per_emo = {}
        for emo in ["anger", "joy", "sadness", "fear", "neutral"]:
            emo_sub = sub[sub["target"] == emo]
            if len(emo_sub) > 0:
                acc_per_emo[emo] = round(emo_sub["corretto"].mean() * 100, 1)
            else:
                acc_per_emo[emo] = "-"

        vals = [model, cat, n, corretti, accuracy, somme_err, media_score,
                acc_per_emo["anger"], acc_per_emo["joy"],
                acc_per_emo["sadness"], acc_per_emo["fear"], acc_per_emo["neutral"]]
        for col, v in enumerate(vals, 1):
            ws.cell(row=i, column=col, value=v)

        acc_cell = ws.cell(row=i, column=5)
        if accuracy >= 80:
            acc_cell.fill = GREEN_FILL
        elif accuracy >= 50:
            acc_cell.fill = YELLOW_FILL
        else:
            acc_cell.fill = RED_FILL

    style_sheet(ws, len(headers), i)
    auto_width(ws)


def sheet_per_categoria(wb, df):
    """Sheet 3: statistiche aggregate per categoria modello."""
    ws = wb.create_sheet("Per Categoria")

    headers = [
        "Categoria", "N Modelli", "N Risposte", "Accuracy %",
        "Media Score Target %", "Somme Sbagliate %",
        "Acc. Anger", "Acc. Joy", "Acc. Sadness", "Acc. Fear", "Acc. Neutral",
    ]
    for col, h in enumerate(headers, 1):
        ws.cell(row=1, column=col, value=h)

    row = 2
    for cat in ["locale_piccolo", "locale_medio", "commerciale"]:
        sub = df[df["categoria"] == cat]
        if len(sub) == 0:
            continue
        n_modelli = sub["Modello"].nunique()
        n_risposte = len(sub)
        accuracy = round(sub["corretto"].mean() * 100, 1)
        media_score = round(sub["score_target"].mean(), 1)
        somme_err_pct = round((1 - sub["somma_ok"].mean()) * 100, 1)

        acc_per_emo = {}
        for emo in ["anger", "joy", "sadness", "fear", "neutral"]:
            emo_sub = sub[sub["target"] == emo]
            acc_per_emo[emo] = round(emo_sub["corretto"].mean() * 100, 1) if len(emo_sub) > 0 else "-"

        vals = [cat, n_modelli, n_risposte, accuracy, media_score, somme_err_pct,
                acc_per_emo["anger"], acc_per_emo["joy"],
                acc_per_emo["sadness"], acc_per_emo["fear"], acc_per_emo["neutral"]]
        for col, v in enumerate(vals, 1):
            ws.cell(row=row, column=col, value=v)
        row += 1

    style_sheet(ws, len(headers), row - 1)
    auto_width(ws)


def sheet_dati_puliti(wb, df):
    """Sheet 4: solo risposte con somma=100."""
    ws = wb.create_sheet("Dati Puliti (somma=100)")

    df_clean = df[df["somma_ok"] == 1].copy()
    headers = [
        "Modello", "Categoria", "Prompt", "Target",
        "Rabbia", "Gioia", "Tristezza", "Paura", "Neutro",
        "Dominante", "Corretto", "Score Target %",
    ]
    for col, h in enumerate(headers, 1):
        ws.cell(row=1, column=col, value=h)

    for i, (_, r) in enumerate(df_clean.iterrows(), 2):
        vals = [r["Modello"], r["categoria"], r["Prompt"], r["target"],
                r["Rabbia"], r["Gioia"], r["Tristezza"], r["Paura"], r["Neutro"],
                r["dominante_en"], r["corretto"], r["score_target"]]
        for col, v in enumerate(vals, 1):
            ws.cell(row=i, column=col, value=v)

    # Stats in fondo
    row = i + 2
    ws.cell(row=row, column=1, value="STATISTICHE DATI PULITI").font = Font(bold=True)
    row += 1
    ws.cell(row=row, column=1, value="Totale risposte pulite")
    ws.cell(row=row, column=2, value=len(df_clean))
    row += 1
    ws.cell(row=row, column=1, value="Risposte escluse (somma≠100)")
    ws.cell(row=row, column=2, value=len(df) - len(df_clean))
    row += 1
    ws.cell(row=row, column=1, value="Accuracy % (puliti)")
    ws.cell(row=row, column=2, value=round(df_clean["corretto"].mean() * 100, 1))
    row += 1
    ws.cell(row=row, column=1, value="Media Score Target % (puliti)")
    ws.cell(row=row, column=2, value=round(df_clean["score_target"].mean(), 1))

    style_sheet(ws, len(headers), i)
    auto_width(ws)


def sheet_matrice_confusione(wb, df):
    """Sheet 5: matrice confusione emozione target vs predetta."""
    ws = wb.create_sheet("Matrice Confusione")

    emotions = ["anger", "joy", "sadness", "fear", "neutral"]
    emo_it = ["Rabbia", "Gioia", "Tristezza", "Paura", "Neutro"]

    ws.cell(row=1, column=1, value="Target ↓ / Predetto →")
    for col, e in enumerate(emo_it, 2):
        ws.cell(row=1, column=col, value=e)
    ws.cell(row=1, column=len(emo_it) + 2, value="Totale")
    ws.cell(row=1, column=len(emo_it) + 3, value="Accuracy %")

    for row_idx, (target, target_it) in enumerate(zip(emotions, emo_it), 2):
        ws.cell(row=row_idx, column=1, value=target_it)
        sub = df[df["target"] == target]
        total = len(sub)

        for col_idx, pred_it in enumerate(emo_it, 2):
            count = len(sub[sub["dominante"] == pred_it])
            cell = ws.cell(row=row_idx, column=col_idx, value=count)
            # Evidenzia diagonale (corretti)
            if col_idx - 2 == row_idx - 2:
                if count > 0:
                    cell.fill = GREEN_FILL

        ws.cell(row=row_idx, column=len(emo_it) + 2, value=total)
        corretti = len(sub[sub["corretto"] == 1])
        ws.cell(row=row_idx, column=len(emo_it) + 3,
                value=round(corretti / total * 100, 1) if total > 0 else 0)

    style_sheet(ws, len(emo_it) + 3, len(emotions) + 1)
    auto_width(ws)


def sheet_confronto_feelit(wb, df, df_analisi):
    """Sheet 6: confronto score modelli LLM vs FEEL-IT benchmark."""
    ws = wb.create_sheet("Confronto FEEL-IT")

    if df_analisi is None:
        ws.cell(row=1, column=1, value="Foglio Analisi non disponibile")
        return

    headers = [
        "Prompt", "Target", "FEEL-IT Dominant", "FEEL-IT Score %",
        "Media LLM Score Target %", "Delta FEEL-IT vs LLM",
        "LLM Accuracy %", "N Modelli Concordi con FEEL-IT",
    ]
    for col, h in enumerate(headers, 1):
        ws.cell(row=1, column=col, value=h)

    # Mappa FEEL-IT scores dal foglio Analisi
    fi_map = {
        "anger": "FI_anger", "fear": "FI_fear",
        "joy": "FI_joy", "sadness": "FI_sadness",
    }

    for i, prompt_id in enumerate(sorted(df["Prompt"].unique()), 2):
        target = PROMPT_TARGETS.get(prompt_id, "?")
        sub = df[df["Prompt"] == prompt_id]

        # FEEL-IT data
        fi_row = df_analisi[df_analisi.iloc[:, 0] == prompt_id]
        fi_dominant = ""
        fi_score = 0
        if len(fi_row) > 0 and target in fi_map:
            fi_col = fi_map.get(target)
            if fi_col in df_analisi.columns:
                fi_score = round(float(fi_row[fi_col].iloc[0] or 0) * 100, 1)
            fi_dom_col = "FI_dominant" if "FI_dominant" in df_analisi.columns else None
            if fi_dom_col:
                fi_dominant = fi_row[fi_dom_col].iloc[0] or ""

        media_llm = round(sub["score_target"].mean(), 1)
        delta = round(fi_score - media_llm, 1)
        accuracy = round(sub["corretto"].mean() * 100, 1)

        # Quanti modelli hanno stessa dominante di FEEL-IT
        concordi = len(sub[sub["dominante_en"] == fi_dominant]) if fi_dominant else 0

        vals = [prompt_id, target, fi_dominant, fi_score,
                media_llm, delta, accuracy, concordi]
        for col, v in enumerate(vals, 1):
            ws.cell(row=i, column=col, value=v)

    style_sheet(ws, len(headers), i)
    auto_width(ws)


def sheet_test_statistici(wb, df, df_analisi):
    """
    Sheet 7: Test statistici per pubblicazione scientifica.
    1. Fleiss' Kappa (inter-rater agreement tra modelli)
    2. Chi-quadrato / Kruskal-Wallis (differenza tra categorie)
    3. Correlazione Spearman (dimensione modello → accuracy)
    4. Analisi errori per emozione (pattern di confusione)
    5. Correlazione ranking LLM vs FEEL-IT per prompt
    6. Intervalli di confidenza al 95%
    """
    from scipy import stats

    ws = wb.create_sheet("Test Statistici")
    row = 1

    def write_section(title, start_row):
        ws.cell(row=start_row, column=1, value=title)
        ws.cell(row=start_row, column=1).font = Font(bold=True, size=13, color="FFFFFF")
        ws.cell(row=start_row, column=1).fill = PatternFill("solid", fgColor="1F4E79")
        for c in range(1, 8):
            ws.cell(row=start_row, column=c).fill = PatternFill("solid", fgColor="1F4E79")
        return start_row + 1

    def write_kv(r, key, value, note=""):
        ws.cell(row=r, column=1, value=key).font = Font(bold=True)
        ws.cell(row=r, column=2, value=value)
        if note:
            ws.cell(row=r, column=3, value=note).font = Font(italic=True, color="666666")
        return r + 1

    # ================================================================
    # 1. FLEISS' KAPPA — Inter-rater agreement
    # ================================================================
    row = write_section("1. Fleiss' Kappa — Concordanza tra modelli", row)
    row = write_kv(row, "Descrizione", "",
                   "Misura quanto i modelli concordano tra loro (0=caso, 1=perfetto)")

    # Costruisci matrice per Fleiss' Kappa
    # Righe = prompt (items), Colonne = categorie emozione
    # Ogni cella = quanti modelli hanno assegnato quella categoria a quel prompt
    emotions_list = ["anger", "joy", "sadness", "fear", "neutral"]
    n_raters = df["Modello"].nunique()

    fleiss_matrix = []
    for prompt_id in sorted(df["Prompt"].unique()):
        sub = df[df["Prompt"] == prompt_id]
        counts = []
        for emo in emotions_list:
            emo_it = EMOTION_COLS[emo]
            counts.append(len(sub[sub["dominante"] == emo_it]))
        fleiss_matrix.append(counts)

    fleiss_matrix = np.array(fleiss_matrix, dtype=float)

    # Calcolo Fleiss' Kappa manuale
    N_items = fleiss_matrix.shape[0]  # prompt
    k = fleiss_matrix.shape[1]        # categorie
    n = fleiss_matrix.sum(axis=1)     # rater per item

    # P_i per ogni item
    P_i = np.zeros(N_items)
    for i in range(N_items):
        n_i = n[i]
        if n_i <= 1:
            P_i[i] = 0
        else:
            P_i[i] = (np.sum(fleiss_matrix[i] ** 2) - n_i) / (n_i * (n_i - 1))

    P_bar = np.mean(P_i)

    # P_e (probabilità attesa per caso)
    total_ratings = fleiss_matrix.sum()
    p_j = fleiss_matrix.sum(axis=0) / total_ratings
    P_e = np.sum(p_j ** 2)

    # Kappa
    if P_e == 1:
        kappa = 1.0
    else:
        kappa = (P_bar - P_e) / (1 - P_e)

    # Interpretazione
    if kappa < 0:
        kappa_interp = "Peggio del caso"
    elif kappa < 0.20:
        kappa_interp = "Scarsa"
    elif kappa < 0.40:
        kappa_interp = "Discreta"
    elif kappa < 0.60:
        kappa_interp = "Moderata"
    elif kappa < 0.80:
        kappa_interp = "Sostanziale"
    else:
        kappa_interp = "Quasi perfetta"

    row = write_kv(row, "Fleiss' Kappa", round(kappa, 4))
    row = write_kv(row, "Interpretazione", kappa_interp, "Landis & Koch (1977)")
    row = write_kv(row, "P_bar (concordanza osservata)", round(P_bar, 4))
    row = write_kv(row, "P_e (concordanza attesa)", round(P_e, 4))
    row = write_kv(row, "N items (prompt)", N_items)
    row = write_kv(row, "N raters (modelli)", int(n[0]) if len(set(n)) == 1 else f"variabile ({int(n.min())}-{int(n.max())})")

    # Kappa per categoria
    row += 1
    row = write_kv(row, "Kappa per categoria modello:", "")
    for cat in ["locale_piccolo", "locale_medio", "commerciale"]:
        sub_cat = df[df["categoria"] == cat]
        if len(sub_cat) == 0:
            continue
        n_raters_cat = sub_cat["Modello"].nunique()
        fm = []
        for prompt_id in sorted(sub_cat["Prompt"].unique()):
            sub_p = sub_cat[sub_cat["Prompt"] == prompt_id]
            counts = [len(sub_p[sub_p["dominante"] == EMOTION_COLS[e]]) for e in emotions_list]
            fm.append(counts)
        fm = np.array(fm, dtype=float)
        n_cat = fm.sum(axis=1)
        P_i_cat = np.zeros(fm.shape[0])
        for i in range(fm.shape[0]):
            ni = n_cat[i]
            if ni > 1:
                P_i_cat[i] = (np.sum(fm[i] ** 2) - ni) / (ni * (ni - 1))
        P_bar_cat = np.mean(P_i_cat)
        total_cat = fm.sum()
        p_j_cat = fm.sum(axis=0) / total_cat if total_cat > 0 else np.zeros(k)
        P_e_cat = np.sum(p_j_cat ** 2)
        kappa_cat = (P_bar_cat - P_e_cat) / (1 - P_e_cat) if P_e_cat != 1 else 1.0
        row = write_kv(row, f"  {cat} (n={n_raters_cat})", round(kappa_cat, 4))

    row += 1

    # ================================================================
    # 2. KRUSKAL-WALLIS — Differenza tra categorie
    # ================================================================
    row = write_section("2. Kruskal-Wallis — Differenza accuracy tra categorie", row)
    row = write_kv(row, "Descrizione", "",
                   "Test non-parametrico: le 3 categorie hanno accuracy significativamente diversa?")

    groups = []
    group_labels = []
    for cat in ["locale_piccolo", "locale_medio", "commerciale"]:
        sub = df[df["categoria"] == cat]
        if len(sub) > 0:
            # Accuracy per modello in questa categoria
            acc_per_model = sub.groupby("Modello")["corretto"].mean() * 100
            groups.append(acc_per_model.values)
            group_labels.append(cat)

    if len(groups) >= 2:
        h_stat, p_value_kw = stats.kruskal(*groups)
        row = write_kv(row, "H statistic", round(h_stat, 4))
        row = write_kv(row, "p-value", round(p_value_kw, 6))
        sig = "Sì (p < 0.05)" if p_value_kw < 0.05 else "No (p ≥ 0.05)"
        row = write_kv(row, "Significativo?", sig)

        for label, g in zip(group_labels, groups):
            row = write_kv(row, f"  {label}", f"media={round(np.mean(g),1)}%, n={len(g)}")

        # Post-hoc: Mann-Whitney pairwise
        row += 1
        row = write_kv(row, "Post-hoc Mann-Whitney (pairwise):", "")
        for i in range(len(groups)):
            for j in range(i + 1, len(groups)):
                u_stat, p_mw = stats.mannwhitneyu(groups[i], groups[j], alternative="two-sided")
                row = write_kv(row, f"  {group_labels[i]} vs {group_labels[j]}",
                               f"U={round(u_stat,2)}, p={round(p_mw,6)}")
    else:
        row = write_kv(row, "Risultato", "Meno di 2 categorie, test non applicabile")

    row += 1

    # ================================================================
    # 3. CORRELAZIONE SPEARMAN — Dimensione modello → accuracy
    # ================================================================
    row = write_section("3. Spearman — Correlazione dimensione modello vs accuracy", row)
    row = write_kv(row, "Descrizione", "",
                   "Modelli più grandi riconoscono meglio le emozioni?")

    # Mapping dimensione approssimativa in miliardi di parametri
    MODEL_SIZE_B = {
        "tinyllama:1.1b": 1.1, "deepseek-r1:1.5b": 1.5,
        "gemma2:2b": 2.6, "phi3.5:latest": 3.8, "phi3:mini": 3.8,
        "llama3.2:3b": 3.0, "nemotron-3nano:4b": 4.0,
        "nous-hermes2:latest": 7.0, "zephyr:7b": 7.0, "mistral:7b": 7.0,
        "qwen2.5:7b": 7.0, "deepseek-r1:7b": 7.6, "llama3.1:8b": 8.0,
        "gemma2:9b": 9.0, "gemma4:e4b": 9.6, "qwen3.5:9b": 9.7,
        "vicuna:13b-q4_K_M": 13.0,
    }

    sizes = []
    accuracies = []
    model_names_for_corr = []
    for model in df["Modello"].unique():
        if model in MODEL_SIZE_B:
            size = MODEL_SIZE_B[model]
            acc = df[df["Modello"] == model]["corretto"].mean() * 100
            sizes.append(size)
            accuracies.append(acc)
            model_names_for_corr.append(model)

    if len(sizes) >= 3:
        rho, p_spearman = stats.spearmanr(sizes, accuracies)
        row = write_kv(row, "Spearman rho", round(rho, 4))
        row = write_kv(row, "p-value", round(p_spearman, 6))
        sig = "Sì (p < 0.05)" if p_spearman < 0.05 else "No (p ≥ 0.05)"
        row = write_kv(row, "Significativo?", sig)
        if rho > 0.5:
            interp = "Correlazione positiva forte: modelli più grandi → più accurati"
        elif rho > 0.2:
            interp = "Correlazione positiva moderata"
        elif rho > -0.2:
            interp = "Nessuna correlazione lineare"
        else:
            interp = "Correlazione negativa"
        row = write_kv(row, "Interpretazione", interp)

        row += 1
        row = write_kv(row, "Dettaglio modelli locali:", "")
        ws.cell(row=row, column=1, value="Modello").font = Font(bold=True)
        ws.cell(row=row, column=2, value="Parametri (B)").font = Font(bold=True)
        ws.cell(row=row, column=3, value="Accuracy %").font = Font(bold=True)
        row += 1
        for m, s, a in sorted(zip(model_names_for_corr, sizes, accuracies), key=lambda x: x[1]):
            ws.cell(row=row, column=1, value=m)
            ws.cell(row=row, column=2, value=s)
            ws.cell(row=row, column=3, value=round(a, 1))
            row += 1
    else:
        row = write_kv(row, "Risultato", "Dati insufficienti per correlazione")

    row += 1

    # ================================================================
    # 4. ANALISI ERRORI PER EMOZIONE
    # ================================================================
    row = write_section("4. Pattern di confusione per emozione", row)
    row = write_kv(row, "Descrizione", "",
                   "Quali emozioni vengono sistematicamente confuse con quali?")

    for target_emo in ["anger", "joy", "sadness", "fear", "neutral"]:
        sub = df[df["target"] == target_emo]
        errori = sub[sub["corretto"] == 0]
        if len(errori) == 0:
            row = write_kv(row, f"{target_emo}", "Nessun errore")
            continue

        confusioni = errori["dominante_en"].value_counts()
        tot_errori = len(errori)
        tot_risposte = len(sub)
        row = write_kv(row, f"{target_emo}",
                       f"{tot_errori} errori su {tot_risposte} ({round(tot_errori/tot_risposte*100,1)}%)")
        for conf_emo, count in confusioni.items():
            row = write_kv(row, f"  → confuso con {conf_emo}",
                           f"{count} volte ({round(count/tot_errori*100,1)}% degli errori)")

    row += 1

    # ================================================================
    # 5. CORRELAZIONE RANKING LLM vs FEEL-IT
    # ================================================================
    row = write_section("5. Spearman — Ranking emozioni LLM vs FEEL-IT per prompt", row)
    row = write_kv(row, "Descrizione", "",
                   "Per ogni prompt, l'ordine delle emozioni dato dai LLM correla con FEEL-IT?")

    fi_map = {"anger": "FI_anger", "fear": "FI_fear", "joy": "FI_joy", "sadness": "FI_sadness"}
    fi_emotions = ["anger", "fear", "joy", "sadness"]

    if df_analisi is not None:
        rhos_per_prompt = []
        for prompt_id in sorted(df["Prompt"].unique()):
            target = PROMPT_TARGETS.get(prompt_id, "?")
            sub = df[df["Prompt"] == prompt_id]

            # Media LLM per le 4 emozioni condivise con FEEL-IT
            llm_means = []
            fi_scores = []
            fi_row = df_analisi[df_analisi.iloc[:, 0] == prompt_id]

            valid = True
            for emo in fi_emotions:
                emo_it = EMOTION_COLS[emo]
                llm_means.append(sub[emo_it].mean())
                fi_col = fi_map[emo]
                if fi_col in df_analisi.columns and len(fi_row) > 0:
                    val = fi_row[fi_col].iloc[0]
                    fi_scores.append(float(val) * 100 if val else 0)
                else:
                    valid = False
                    break

            if valid and len(llm_means) >= 3:
                rho_p, p_p = stats.spearmanr(llm_means, fi_scores)
                rhos_per_prompt.append(rho_p)
                row = write_kv(row, f"Prompt {prompt_id} ({target})",
                               f"rho={round(rho_p, 3)}, p={round(p_p, 4)}")

        if rhos_per_prompt:
            row += 1
            row = write_kv(row, "Rho medio across prompts", round(np.mean(rhos_per_prompt), 4))
            row = write_kv(row, "Rho mediano", round(np.median(rhos_per_prompt), 4))
    else:
        row = write_kv(row, "Risultato", "Foglio Analisi non disponibile")

    row += 1

    # ================================================================
    # 6. INTERVALLI DI CONFIDENZA 95%
    # ================================================================
    row = write_section("6. Intervalli di confidenza 95% — Accuracy", row)
    row = write_kv(row, "Descrizione", "",
                   "Margine d'errore sull'accuracy osservata (Wilson interval per proporzioni)")

    def wilson_ci(successes, n, z=1.96):
        """Intervallo di Wilson per proporzione binomiale."""
        if n == 0:
            return 0, 0, 0
        p_hat = successes / n
        denom = 1 + z ** 2 / n
        center = (p_hat + z ** 2 / (2 * n)) / denom
        margin = z * np.sqrt((p_hat * (1 - p_hat) + z ** 2 / (4 * n)) / n) / denom
        return round(p_hat * 100, 1), round((center - margin) * 100, 1), round((center + margin) * 100, 1)

    # CI per accuracy complessiva
    total_n = len(df)
    total_correct = df["corretto"].sum()
    acc, ci_low, ci_high = wilson_ci(total_correct, total_n)
    row = write_kv(row, "Accuracy complessiva", f"{acc}% [CI 95%: {ci_low}% - {ci_high}%]",
                   f"n={total_n}")

    # CI per categoria
    row += 1
    row = write_kv(row, "Per categoria:", "")
    for cat in ["locale_piccolo", "locale_medio", "commerciale"]:
        sub = df[df["categoria"] == cat]
        if len(sub) == 0:
            continue
        n_cat = len(sub)
        correct_cat = sub["corretto"].sum()
        acc_c, ci_l, ci_h = wilson_ci(correct_cat, n_cat)
        row = write_kv(row, f"  {cat}", f"{acc_c}% [CI 95%: {ci_l}% - {ci_h}%]",
                       f"n={n_cat}")

    # CI per emozione target
    row += 1
    row = write_kv(row, "Per emozione target:", "")
    for emo in ["anger", "joy", "sadness", "fear", "neutral"]:
        sub = df[df["target"] == emo]
        if len(sub) == 0:
            continue
        n_emo = len(sub)
        correct_emo = sub["corretto"].sum()
        acc_e, ci_l, ci_h = wilson_ci(correct_emo, n_emo)
        row = write_kv(row, f"  {emo}", f"{acc_e}% [CI 95%: {ci_l}% - {ci_h}%]",
                       f"n={n_emo}")

    # CI per modello
    row += 1
    row = write_kv(row, "Per modello (top 10 e bottom 5):", "")
    model_acc = df.groupby("Modello").agg(
        correct=("corretto", "sum"), total=("corretto", "count")
    ).sort_values("correct", ascending=False)

    display_models = list(model_acc.head(10).index) + list(model_acc.tail(5).index)
    for model in dict.fromkeys(display_models):  # preserva ordine, rimuovi duplicati
        r = model_acc.loc[model]
        acc_m, ci_l, ci_h = wilson_ci(r["correct"], r["total"])
        row = write_kv(row, f"  {model}", f"{acc_m}% [CI 95%: {ci_l}% - {ci_h}%]",
                       f"n={int(r['total'])}")

    auto_width(ws, max_width=50)


def main():
    filepath = select_file()
    if not filepath:
        return

    logger.info(f"Caricamento: {filepath}")
    df, df_analisi = load_data(filepath)
    logger.info(f"Righe caricate: {len(df)}")
    logger.info(f"Modelli: {df['Modello'].nunique()}")
    logger.info(f"Prompt: {df['Prompt'].nunique()}")

    # Aggiorna PROMPT_TARGETS dal foglio Testi se possibile
    try:
        df_testi = pd.read_excel(filepath, sheet_name="Testi")
        for _, row in df_testi.iterrows():
            codice = row.get("codice")
            target = row.get("Target Emotion")
            if codice and target:
                PROMPT_TARGETS[int(codice)] = target
        logger.info(f"Target aggiornati da foglio Testi: {PROMPT_TARGETS}")
    except Exception as e:
        logger.warning(f"Impossibile leggere foglio Testi: {e}")

    # Ricalcola colonne derivate con target aggiornati
    df["target"] = df["Prompt"].map(PROMPT_TARGETS)
    df["target_col"] = df["target"].map(EMOTION_COLS)
    df["corretto"] = (df["dominante"] == df["target_col"]).astype(int)
    df["score_target"] = df.apply(
        lambda r: r[EMOTION_COLS.get(r["target"], "")] if EMOTION_COLS.get(r["target"], "") in r.index else 0,
        axis=1
    )

    wb = Workbook()
    sheet_panoramica_prompt(wb, df)
    sheet_panoramica_modello(wb, df)
    sheet_per_categoria(wb, df)
    sheet_dati_puliti(wb, df)
    sheet_matrice_confusione(wb, df)
    sheet_confronto_feelit(wb, df, df_analisi)
    sheet_test_statistici(wb, df, df_analisi)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_path = filepath.parent / f"analisi_esperimento_{timestamp}.xlsx"
    wb.save(str(output_path))
    logger.info(f"Analisi salvata: {output_path}")
    print(f"\nFile salvato: {output_path}")
    print(f"\nRiepilogo:")
    print(f"  Modelli: {df['Modello'].nunique()}")
    print(f"  Prompt: {df['Prompt'].nunique()}")
    print(f"  Risposte totali: {len(df)}")
    print(f"  Accuracy complessiva: {round(df['corretto'].mean()*100,1)}%")
    print(f"  Somme sbagliate: {len(df[df['somma_ok']==0])}")


if __name__ == "__main__":
    main()