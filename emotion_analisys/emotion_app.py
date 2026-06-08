"""
Emotion Stimulus Validator — Interfaccia Streamlit.

Tool per validazione emotiva di stimoli testuali.
Pipeline: Testo IT → Traduzione EN → Analisi multi-modello → Export JSON.

Esperimento Preliminare A: validazione capacità di riconoscimento emotivo.
Parte del Psichology Biolab — esperimenti pre-sperimentali.

Avvio: streamlit run emotion_app.py
"""
import streamlit as st
import json
import logging
from pathlib import Path
from datetime import datetime
import sys
from streamlit.web import cli as stcli

from emotion_analyzer import EmotionAnalyzer

# Configurazione logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# Directory output JSON
OUTPUT_DIR = Path("data/emotion_analyses")

# Emozioni target per dropdown
TARGET_EMOTIONS_EKMAN = [
    "anger", "disgust", "fear", "joy", "sadness", "surprise", "neutral"
]

# Colori per barre emozioni
EMOTION_COLORS = {
    "anger": "#E53935",
    "disgust": "#8E24AA",
    "fear": "#5E35B1",
    "joy": "#FDD835",
    "sadness": "#1E88E5",
    "surprise": "#FB8C00",
    "neutral": "#78909C",
}

# Colori GoEmotions (palette estesa)
GOEMOTIONS_COLORS = {
    "admiration": "#FFD54F", "amusement": "#FFB74D", "anger": "#E53935",
    "annoyance": "#EF5350", "approval": "#66BB6A", "caring": "#EC407A",
    "confusion": "#AB47BC", "curiosity": "#42A5F5", "desire": "#F06292",
    "disappointment": "#78909C", "disapproval": "#FF7043", "disgust": "#8E24AA",
    "embarrassment": "#CE93D8", "excitement": "#FFA726", "fear": "#5E35B1",
    "gratitude": "#26A69A", "grief": "#546E7A", "joy": "#FDD835",
    "love": "#F44336", "nervousness": "#7E57C2", "neutral": "#90A4AE",
    "optimism": "#9CCC65", "pride": "#FFCA28", "realization": "#29B6F6",
    "relief": "#26C6DA", "remorse": "#8D6E63", "sadness": "#1E88E5",
    "surprise": "#FB8C00",
}


def get_color(emotion: str) -> str:
    """Restituisce colore per emozione, con fallback grigio."""
    return (
            EMOTION_COLORS.get(emotion)
            or GOEMOTIONS_COLORS.get(emotion, "#B0BEC5")
    )


def render_emotion_bars(scores: dict, title: str, top_n: int = 0):
    """
    Renderizza barre orizzontali per score emozioni.

    Args:
        scores: Dict {emozione: probabilità}
        title: Titolo della sezione
        top_n: Se > 0 mostra solo le top N emozioni
    """
    if not scores:
        st.warning(f"{title}: nessun risultato disponibile")
        return

    st.markdown(f"#### {title}")

    display_scores = scores
    if top_n > 0:
        items = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        display_scores = dict(items[:top_n])

    for emotion, score in display_scores.items():
        percentage = score * 100
        color = get_color(emotion)

        col_label, col_bar, col_pct = st.columns([2, 6, 1])
        with col_label:
            st.markdown(
                f"<span style='font-size:14px; font-weight:600;'>"
                f"{emotion}</span>",
                unsafe_allow_html=True,
            )
        with col_bar:
            st.markdown(
                f"<div style='"
                f"background: linear-gradient(90deg, {color} {percentage}%, "
                f"#2d2d2d {percentage}%); "
                f"height: 22px; border-radius: 4px; margin-top: 4px;'>"
                f"</div>",
                unsafe_allow_html=True,
            )
        with col_pct:
            st.markdown(
                f"<span style='font-size:14px; font-weight:700;'>"
                f"{percentage:.1f}%</span>",
                unsafe_allow_html=True,
            )


def render_cross_validation(cross_val: dict):
    """Renderizza risultati cross-validazione IT↔EN."""
    if not cross_val:
        return

    st.markdown("#### Cross-Validazione IT ↔ EN")

    concordant = cross_val.get("is_concordant", False)
    if concordant:
        st.success(
            f"Concordante — Dominante condivisa: "
            f"**{cross_val['hartmann_dominant_shared']}** "
            f"(max Δ: {cross_val['max_delta']:.4f})"
        )
    else:
        st.error(
            f"Discordante — Hartmann(EN): "
            f"**{cross_val['hartmann_dominant_shared']}** vs "
            f"FEEL-IT(IT): **{cross_val['feelit_dominant']}** "
            f"(max Δ: {cross_val['max_delta']:.4f})"
        )

    comparison = cross_val.get("shared_emotions_comparison", {})
    cols = st.columns(4)
    for i, (emotion, vals) in enumerate(comparison.items()):
        with cols[i]:
            st.metric(
                label=emotion.capitalize(),
                value=f"{vals['hartmann_en']*100:.1f}% EN",
                delta=f"{vals['delta']*100:+.1f}% Δ",
                delta_color="inverse",
            )


def render_concordance_summary(result: dict):
    """
    Mostra sommario concordanza tra i 3 modelli.
    Identifica l'emozione dominante per ogni modello.
    """
    analysis = result.get("analysis", {})

    dominants = {}
    hartmann = analysis.get("hartmann_ekman_7", {})
    if hartmann.get("dominant_emotion"):
        dominants["Hartmann (EN, 7)"] = hartmann["dominant_emotion"]

    goemotions = analysis.get("goemotions_28", {})
    if goemotions.get("dominant_emotion"):
        dominants["GoEmotions (EN, 28)"] = goemotions["dominant_emotion"]
    # Aggiungi anche dominante aggregata Ekman
    agg = goemotions.get("aggregated_ekman_7")
    if agg:
        dominants["GoEmotions→Ekman (EN, 7)"] = max(agg, key=agg.get)

    feelit = analysis.get("feelit_4", {})
    if feelit.get("dominant_emotion"):
        dominants["FEEL-IT (IT, 4)"] = feelit["dominant_emotion"]

    st.markdown("#### Sommario Emozioni Dominanti")
    cols = st.columns(len(dominants))
    for i, (model_name, emotion) in enumerate(dominants.items()):
        with cols[i]:
            color = get_color(emotion)
            st.markdown(
                f"<div style='text-align:center; padding:12px; "
                f"border:2px solid {color}; border-radius:8px;'>"
                f"<div style='font-size:12px; color:#aaa;'>{model_name}</div>"
                f"<div style='font-size:22px; font-weight:700; "
                f"color:{color};'>{emotion}</div>"
                f"</div>",
                unsafe_allow_html=True,
            )


# ==================== MAIN APP ====================

def main():
    st.set_page_config(
        page_title="Emotion Stimulus Validator",
        page_icon="🧠",
        layout="wide",
    )

    st.title("Emotion Stimulus Validator")
    st.caption(
        "Validazione emotiva multi-modello per stimoli sperimentali — "
        "Psichology Biolab"
    )

    # Inizializzazione analyzer in session state (persistente)
    if "analyzer" not in st.session_state:
        st.session_state.analyzer = EmotionAnalyzer()
        st.session_state.models_loaded = False
        st.session_state.translation = None
        st.session_state.analysis_result = None

    analyzer: EmotionAnalyzer = st.session_state.analyzer

    # ========== SIDEBAR: Stato modelli e configurazione ==========
    with st.sidebar:
        st.header("Configurazione")

        # Caricamento modelli
        if not st.session_state.models_loaded:
            if st.button("Carica Modelli", type="primary", use_container_width=True):
                with st.spinner("Caricamento modelli in corso... (primo avvio ~2 min)"):
                    results = analyzer.load_all_models()
                    st.session_state.models_loaded = all(results.values())

                for model_name, loaded in results.items():
                    if loaded:
                        st.success(f"{model_name}")
                    else:
                        st.error(f"{model_name} — ERRORE")

        # Stato modelli
        st.subheader("Stato Modelli")
        model_status = analyzer.get_loaded_models()
        model_display_names = {
            "translator": "MarianMT (IT→EN)",
            "hartmann": "Hartmann (Ekman 7)",
            "goemotions": "GoEmotions (28)",
            "feelit": "FEEL-IT (IT 4)",
        }
        for key, display in model_display_names.items():
            status = "🟢" if model_status.get(key) else "🔴"
            st.markdown(f"{status} {display}")

        st.divider()

        # Emozione target
        st.subheader("Emozione Target")
        target_emotion = st.selectbox(
            "Emozione che il testo dovrebbe elicitare:",
            options=TARGET_EMOTIONS_EKMAN,
            index=3,  # default: joy
        )

        st.divider()
        st.subheader("Info")
        st.markdown(
            "**Flusso:**\n"
            "1. Scrivi testo italiano\n"
            "2. Traduci → verifica traduzione\n"
            "3. Analizza → 3 modelli in parallelo\n"
            "4. Esporta JSON\n\n"
            "**Hartmann** e **GoEmotions** analizzano la traduzione EN.\n"
            "**FEEL-IT** analizza l'originale IT.\n"
            "La cross-validazione confronta i risultati."
        )

    # ========== MAIN: Input e Analisi ==========

    # Input testo
    text_it = st.text_area(
        "Testo italiano da analizzare",
        height=180,
        placeholder=(
            "Inserisci qui il testo emotivo da validare...\n"
            "Il testo verrà tradotto in inglese per Hartmann e GoEmotions,\n"
            "e analizzato in italiano da FEEL-IT."
        ),
    )

    if text_it:
        word_count = len(text_it.split())
        char_count = len(text_it)
        st.caption(f"Parole: {word_count} | Caratteri: {char_count}")

    # Riga pulsanti
    col_translate, col_analyze, col_export = st.columns(3)

    with col_translate:
        btn_translate = st.button(
            "Traduci IT → EN",
            disabled=not model_status.get("translator") or not text_it,
            use_container_width=True,
        )

    with col_analyze:
        btn_analyze = st.button(
            "Analizza Emozioni",
            type="primary",
            disabled=not st.session_state.models_loaded or not text_it,
            use_container_width=True,
        )

    with col_export:
        btn_export = st.button(
            "Esporta JSON",
            disabled=st.session_state.analysis_result is None,
            use_container_width=True,
        )

    st.divider()

    # ========== TRADUZIONE ==========
    if btn_translate:
        with st.spinner("Traduzione in corso..."):
            translation = analyzer.translate_it_to_en(text_it)
            if translation:
                st.session_state.translation = translation
            else:
                st.error("Errore durante la traduzione")

    if st.session_state.translation:
        st.markdown("**Traduzione EN:**")
        st.info(st.session_state.translation)

    # ========== ANALISI ==========
    if btn_analyze:
        with st.spinner("Analisi emotiva in corso..."):
            result = analyzer.analyze_full(text_it)
            if result:
                # Aggiungi emozione target ai metadati
                result["metadata"]["target_emotion"] = target_emotion
                st.session_state.analysis_result = result
                st.session_state.translation = result["text"]["translated_en"]
            else:
                st.error("Errore durante l'analisi")

    # ========== RISULTATI ==========
    if st.session_state.analysis_result:
        result = st.session_state.analysis_result
        analysis = result["analysis"]
        target = result["metadata"].get("target_emotion", "")

        # Sommario concordanza
        render_concordance_summary(result)

        st.divider()

        # Target emotion check
        if target:
            hartmann_scores = analysis["hartmann_ekman_7"].get("scores", {})
            target_score = hartmann_scores.get(target, 0)
            if target_score >= 0.8:
                st.success(
                    f"Target '{target}' raggiunto: "
                    f"{target_score*100:.1f}% (Hartmann) — VALIDATO"
                )
            elif target_score >= 0.5:
                st.warning(
                    f"Target '{target}' parziale: "
                    f"{target_score*100:.1f}% (Hartmann) — riscrittura consigliata"
                )
            else:
                st.error(
                    f"Target '{target}' non raggiunto: "
                    f"{target_score*100:.1f}% (Hartmann) — riscrittura necessaria"
                )

        # Due colonne: Hartmann | FEEL-IT
        col_left, col_right = st.columns(2)

        with col_left:
            render_emotion_bars(
                analysis["hartmann_ekman_7"].get("scores"),
                "Hartmann — Ekman 7 (EN)",
            )

        with col_right:
            render_emotion_bars(
                analysis["feelit_4"].get("scores"),
                "FEEL-IT — 4 emozioni (IT)",
            )

        st.divider()

        # GoEmotions: top 10 + aggregazione Ekman
        col_go_detail, col_go_ekman = st.columns(2)

        with col_go_detail:
            render_emotion_bars(
                analysis["goemotions_28"].get("scores"),
                "GoEmotions — Top 10 (EN)",
                top_n=10,
            )

        with col_go_ekman:
            render_emotion_bars(
                analysis["goemotions_28"].get("aggregated_ekman_7"),
                "GoEmotions → Ekman 7 (aggregato)",
            )

        st.divider()

        # Cross-validazione
        render_cross_validation(result.get("cross_validation"))

        st.divider()

        # Durata analisi
        duration = result["metadata"].get("analysis_duration_seconds", 0)
        st.caption(
            f"Analisi completata in {duration:.2f}s | "
            f"Device: {result['metadata'].get('device', 'unknown')}"
        )

    # ========== EXPORT ==========
    if btn_export and st.session_state.analysis_result:
        filepath = EmotionAnalyzer.export_to_json(
            st.session_state.analysis_result, OUTPUT_DIR
        )
        if filepath:
            st.success(f"JSON esportato: {filepath}")

            # Offri download diretto
            json_str = json.dumps(
                st.session_state.analysis_result, indent=2, ensure_ascii=False
            )
            st.download_button(
                label="Download JSON",
                data=json_str,
                file_name=filepath.name,
                mime="application/json",
            )
        else:
            st.error("Errore durante l'export")


if __name__ == "__main__":
    main()
    # sys.argv = ["streamlit", "run", __file__]
    # stcli.main()

# python -m streamlit run emotion_app.py
