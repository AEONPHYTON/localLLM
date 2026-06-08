"""
MainWindow: Interfaccia grafica principale dell'applicazione.

Funzionalità:
- Multi-backend: Ollama e llama.cpp con selezione automatica
- Avvio/stop server llama.cpp integrato
- Dropdown context size per llama.cpp
- Preset parametri LLM per scenario d'uso
- Caricamento file testo nel prompt
- Pannello sessione con metriche RAM/VRAM in tempo reale
"""
import logging
import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox, filedialog
import threading
import subprocess
import json
import time
from pathlib import Path
from typing import Optional

from settings import (
    WINDOW_WIDTH, WINDOW_HEIGHT, WINDOW_TITLE,
    FONT_FAMILY, MESSAGE_FONT_SIZE, RESPONSE_FONT_SIZE,
    COLOR_FG, COLOR_ERROR, COLOR_SUCCESS, COLOR_TIMESTAMP,
    COLOR_SERVER_ON, COLOR_SERVER_OFF, COLOR_SERVER_STARTING,
    DEFAULT_TEMPERATURE, DEFAULT_TOP_K, DEFAULT_TOP_P, DEFAULT_MAX_TOKENS,
    CONVERSATION_SEPARATOR, PARAMETER_PRESETS,
    CONTEXT_SIZES, DEFAULT_CONTEXT_SIZE,
    LLAMACPP_SERVER_PATH, LLAMACPP_MODEL_PATH, LLAMACPP_LAUNCH_FLAGS
)
from llm_factory import LLMManagerFactory, BACKEND_OLLAMA, BACKEND_LLAMACPP
from base_llm_manager import BaseLLMManager
from conversation_manager import ConversationManager
from file_handler import FileHandler
from file_loader import FileLoader, FileLoadResult
from system_monitor import SystemMonitor, SystemMetrics
from validators import InputValidator

logger = logging.getLogger(__name__)

BACKEND_LABELS = {
    BACKEND_OLLAMA: "[Ollama]",
    BACKEND_LLAMACPP: "[llama.cpp]",
}


class MainWindow:
    """Finestra principale applicazione Local LLM GUI."""

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title(WINDOW_TITLE)
        self.root.geometry(f"{WINDOW_WIDTH}x{WINDOW_HEIGHT}")

        # Backend e manager
        self.current_manager: Optional[BaseLLMManager] = None
        self.current_backend: str = BACKEND_OLLAMA

        # Stato server llama.cpp
        self._llamacpp_process: Optional[subprocess.Popen] = None
        self._server_status: str = "off"  # off | starting | on

        # File caricato corrente
        self._loaded_file: Optional[FileLoadResult] = None

        # Core components
        self.conversation = ConversationManager()
        self.file_handler = FileHandler()
        self.validator = InputValidator()
        self.system_monitor = SystemMonitor(update_interval_seconds=3.0)

        # Flag threading
        self.is_generating = False
        self.current_response = ""

        # Configurazione modelli
        self.models_config = self._load_models_config()
        self.available_models = []

        # Context size corrente (solo per llama.cpp)
        self._current_context_size = DEFAULT_CONTEXT_SIZE

        # Setup UI
        self._setup_ui()
        self._update_message_token_count()

        # Avvia monitoraggio sistema
        self.system_monitor.start(self._on_metrics_update)

        # Inizializza backend
        self._initialize_backends()

        # Cleanup alla chiusura
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        logger.info("MainWindow inizializzata")

    # =========================================================================
    # SETUP UI
    # =========================================================================

    def _setup_ui(self):
        """Costruisce il layout principale a due colonne."""
        self.root.columnconfigure(0, weight=0)  # Colonna sinistra: fissa
        self.root.columnconfigure(1, weight=1)  # Colonna destra: espandibile
        self.root.rowconfigure(0, weight=1)

        self._setup_left_panel()
        self._setup_right_panel()

    def _setup_left_panel(self):
        """Pannello sinistro: controlli, parametri, server, sessione."""
        left = ttk.Frame(self.root, padding="8", width=320)
        left.grid(row=0, column=0, sticky=(tk.N, tk.S, tk.W), padx=(8, 4), pady=8)
        left.grid_propagate(False)
        left.columnconfigure(0, weight=1)

        row = 0

        # --- Selezione Modello ---
        ttk.Label(left, text="Modello:", font=(FONT_FAMILY, 9, "bold")).grid(
            row=row, column=0, sticky=tk.W, pady=(0, 2))
        row += 1

        model_frame = ttk.Frame(left)
        model_frame.grid(row=row, column=0, sticky=(tk.W, tk.E), pady=(0, 4))
        model_frame.columnconfigure(0, weight=1)
        row += 1

        self.model_combo = ttk.Combobox(model_frame, state='readonly')
        self.model_combo.grid(row=0, column=0, sticky=(tk.W, tk.E))
        self.model_combo.bind('<<ComboboxSelected>>', self._on_model_changed)

        self.backend_label = ttk.Label(
            model_frame, text="[--]", foreground="#888888",
            font=(FONT_FAMILY, 8, "bold")
        )
        self.backend_label.grid(row=1, column=0, sticky=tk.W, pady=(2, 0))

        ttk.Separator(left, orient='horizontal').grid(
            row=row, column=0, sticky=(tk.W, tk.E), pady=6)
        row += 1

        # --- Server llama.cpp ---
        server_label_frame = ttk.LabelFrame(left, text="Server llama.cpp", padding="6")
        server_label_frame.grid(row=row, column=0, sticky=(tk.W, tk.E), pady=(0, 6))
        server_label_frame.columnconfigure(1, weight=1)
        row += 1

        # Indicatore stato + pulsante
        self.server_status_canvas = tk.Canvas(
            server_label_frame, width=14, height=14, highlightthickness=0,
            bg=self.root.cget('bg')
        )
        self.server_status_canvas.grid(row=0, column=0, padx=(0, 6))
        self._draw_server_indicator(COLOR_SERVER_OFF)

        self.server_status_label = ttk.Label(
            server_label_frame, text="Non attivo", foreground=COLOR_SERVER_OFF
        )
        self.server_status_label.grid(row=0, column=1, sticky=tk.W)

        self.server_btn = tk.Button(
            server_label_frame, text="Avvia Server",
            command=self._on_toggle_server,
            font=(FONT_FAMILY, 9, "bold"),
            bg="#2196F3", fg="white",
            activebackground="#0b7dda",
            cursor="hand2", relief=tk.RAISED, bd=2, width=16
        )
        self.server_btn.grid(row=1, column=0, columnspan=2, pady=(6, 0), sticky=tk.W)

        # Context size dropdown
        ctx_frame = ttk.Frame(server_label_frame)
        ctx_frame.grid(row=2, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(6, 0))

        ttk.Label(ctx_frame, text="Context:").pack(side=tk.LEFT)
        self.context_combo = ttk.Combobox(
            ctx_frame,
            values=[str(s) for s in CONTEXT_SIZES],
            state='readonly', width=8
        )
        self.context_combo.set(str(DEFAULT_CONTEXT_SIZE))
        self.context_combo.pack(side=tk.LEFT, padx=(6, 0))
        self.context_combo.bind('<<ComboboxSelected>>', self._on_context_size_changed)

        ttk.Label(ctx_frame, text="token", foreground="#888888").pack(side=tk.LEFT, padx=(4, 0))

        ttk.Separator(left, orient='horizontal').grid(
            row=row, column=0, sticky=(tk.W, tk.E), pady=6)
        row += 1

        # Context size per Ollama
        ollama_ctx_frame = ttk.Frame(server_label_frame)
        ollama_ctx_frame.grid(row=3, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(4, 0))

        ttk.Label(ollama_ctx_frame, text="Ollama ctx:").pack(side=tk.LEFT)
        self.ollama_context_combo = ttk.Combobox(
            ollama_ctx_frame,
            values=[str(s) for s in CONTEXT_SIZES],
            state='readonly', width=8
        )
        self.ollama_context_combo.set(str(DEFAULT_CONTEXT_SIZE))
        self.ollama_context_combo.pack(side=tk.LEFT, padx=(6, 0))

        self.ollama_ctx_max_label = ttk.Label(
            ollama_ctx_frame, text="max: --", foreground="#888888",
            font=(FONT_FAMILY, 8)
        )
        self.ollama_ctx_max_label.pack(side=tk.LEFT, padx=(6, 0))

        # --- Preset Parametri ---
        preset_frame = ttk.LabelFrame(left, text="Preset Parametri", padding="6")
        preset_frame.grid(row=row, column=0, sticky=(tk.W, tk.E), pady=(0, 6))
        preset_frame.columnconfigure(0, weight=1)
        row += 1

        # Pulsanti preset in griglia 2x2
        btn_grid = ttk.Frame(preset_frame)
        btn_grid.grid(row=0, column=0, sticky=(tk.W, tk.E))

        preset_colors = ["#607D8B", "#4CAF50", "#FF9800", "#9C27B0"]

        for i, preset in enumerate(PARAMETER_PRESETS):
            r, c = divmod(i, 2)
            btn = tk.Button(
                btn_grid,
                text=preset["label"],
                command=lambda p=preset: self._apply_preset(p),
                font=(FONT_FAMILY, 9),
                bg=preset_colors[i], fg="white",
                activebackground=preset_colors[i],
                cursor="hand2", relief=tk.RAISED, bd=1, width=10
            )
            btn.grid(row=r, column=c, padx=2, pady=2, sticky=(tk.W, tk.E))
            # Tooltip con descrizione
            self._add_tooltip(btn, preset["description"])

            # Toggle thinking mode (solo llama.cpp / Qwen3.6)
            self.thinking_mode_var = tk.BooleanVar(value=False)
            self.thinking_checkbox = ttk.Checkbutton(
                preset_frame,
                text="Disabilita Thinking (/no_think)",
                variable=self.thinking_mode_var
            )
            self.thinking_checkbox.grid(row=3, column=0, sticky=tk.W, pady=(4, 0))


        # Campi parametri
        params_frame = ttk.Frame(preset_frame)
        # params_frame.grid(row=1, column=0, sticky=(tk.W, tk.E), pady=(8, 0))
        params_frame.grid(row=2, column=0, sticky=(tk.W, tk.E), pady=(8, 0))

        fields = [
            ("Temperatura:", "temp_entry", str(DEFAULT_TEMPERATURE)),
            ("Top-K:", "topk_entry", str(DEFAULT_TOP_K)),
            ("Top-P:", "topp_entry", str(DEFAULT_TOP_P)),
            ("Max Tokens:", "maxtokens_entry", ""),
        ]

        for i, (label, attr, default) in enumerate(fields):
            ttk.Label(params_frame, text=label, width=10, anchor=tk.E).grid(
                row=i, column=0, sticky=tk.E, pady=2, padx=(0, 4))
            entry = ttk.Entry(params_frame, width=10)
            if default:
                entry.insert(0, default)
            entry.grid(row=i, column=1, sticky=tk.W, pady=2)
            setattr(self, attr, entry)

        ttk.Separator(left, orient='horizontal').grid(
            row=row, column=0, sticky=(tk.W, tk.E), pady=6)
        row += 1

        # --- Caricamento File ---
        file_frame = ttk.LabelFrame(left, text="Carica File nel Prompt", padding="6")
        file_frame.grid(row=row, column=0, sticky=(tk.W, tk.E), pady=(0, 6))
        file_frame.columnconfigure(0, weight=1)
        row += 1

        file_btn_frame = ttk.Frame(file_frame)
        file_btn_frame.grid(row=0, column=0, sticky=(tk.W, tk.E))

        self.load_file_btn = tk.Button(
            file_btn_frame, text="Sfoglia...",
            command=self._on_load_file,
            font=(FONT_FAMILY, 9), bg="#607D8B", fg="white",
            activebackground="#455A64",
            cursor="hand2", relief=tk.RAISED, bd=1
        )
        self.load_file_btn.pack(side=tk.LEFT)

        self.clear_file_btn = tk.Button(
            file_btn_frame, text="✕ Rimuovi",
            command=self._on_clear_file,
            font=(FONT_FAMILY, 9), bg="#757575", fg="white",
            cursor="hand2", relief=tk.RAISED, bd=1,
            state=tk.DISABLED
        )
        self.clear_file_btn.pack(side=tk.LEFT, padx=(4, 0))

        self.file_info_label = ttk.Label(
            file_frame,
            text="Nessun file caricato",
            foreground="#888888",
            font=(FONT_FAMILY, 8),
            wraplength=280
        )
        self.file_info_label.grid(row=1, column=0, sticky=tk.W, pady=(4, 0))

        self.file_token_label = ttk.Label(
            file_frame, text="", foreground="#888888",
            font=(FONT_FAMILY, 8)
        )
        self.file_token_label.grid(row=2, column=0, sticky=tk.W)

        ttk.Separator(left, orient='horizontal').grid(
            row=row, column=0, sticky=(tk.W, tk.E), pady=6)
        row += 1

        # --- Pannello Sessione ---
        session_frame = ttk.LabelFrame(left, text="Sessione", padding="6")
        session_frame.grid(row=row, column=0, sticky=(tk.W, tk.E), pady=(0, 6))
        session_frame.columnconfigure(1, weight=1)
        row += 1

        # Token usati / disponibili
        ttk.Label(session_frame, text="Token usati:", font=(FONT_FAMILY, 8)).grid(
            row=0, column=0, sticky=tk.W, pady=1)
        self.tokens_used_label = ttk.Label(
            session_frame, text="0 / 0", font=(FONT_FAMILY, 8), foreground="#aaaaaa"
        )
        self.tokens_used_label.grid(row=0, column=1, sticky=tk.E)

        # Barra token
        self.token_progress = ttk.Progressbar(
            session_frame, length=280, mode='determinate', maximum=100
        )
        self.token_progress.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(2, 6))

        # Tok/s
        ttk.Label(session_frame, text="Velocità:", font=(FONT_FAMILY, 8)).grid(
            row=2, column=0, sticky=tk.W, pady=1)
        self.toks_label = ttk.Label(
            session_frame, text="-- tok/s", font=(FONT_FAMILY, 8), foreground="#aaaaaa"
        )
        self.toks_label.grid(row=2, column=1, sticky=tk.E)

        # Separatore
        ttk.Separator(session_frame, orient='horizontal').grid(
            row=3, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=4)

        # RAM
        ttk.Label(session_frame, text="RAM:", font=(FONT_FAMILY, 8)).grid(
            row=4, column=0, sticky=tk.W, pady=1)
        self.ram_label = ttk.Label(
            session_frame, text="-- / -- GB", font=(FONT_FAMILY, 8), foreground="#aaaaaa"
        )
        self.ram_label.grid(row=4, column=1, sticky=tk.E)

        self.ram_progress = ttk.Progressbar(
            session_frame, length=280, mode='determinate', maximum=100
        )
        self.ram_progress.grid(row=5, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(2, 4))

        # VRAM
        ttk.Label(session_frame, text="VRAM:", font=(FONT_FAMILY, 8)).grid(
            row=6, column=0, sticky=tk.W, pady=1)
        self.vram_label = ttk.Label(
            session_frame, text="-- / -- MB", font=(FONT_FAMILY, 8), foreground="#aaaaaa"
        )
        self.vram_label.grid(row=6, column=1, sticky=tk.E)

        self.vram_progress = ttk.Progressbar(
            session_frame, length=280, mode='determinate', maximum=100
        )
        self.vram_progress.grid(row=7, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(2, 0))

        # --- Pannello Monitoraggio Generazione ---
        monitor_frame = ttk.LabelFrame(left, text="Monitor Generazione", padding="6")
        monitor_frame.grid(row=row, column=0, sticky=(tk.W, tk.E), pady=(0, 6))
        monitor_frame.columnconfigure(1, weight=1)
        row += 1

        # Fase corrente (Thinking / Risposta / Completato)
        ttk.Label(monitor_frame, text="Fase:", font=(FONT_FAMILY, 8)).grid(
            row=0, column=0, sticky=tk.W, pady=1)
        self.monitor_phase_label = ttk.Label(
            monitor_frame, text="In attesa",
            font=(FONT_FAMILY, 8, "bold"), foreground="#888888"
        )
        self.monitor_phase_label.grid(row=0, column=1, sticky=tk.E)

        # Barra avanzamento token (indeterminate durante thinking, determinate durante risposta)
        self.monitor_progress = ttk.Progressbar(
            monitor_frame, length=280, mode='indeterminate'
        )
        self.monitor_progress.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(2, 4))

        # Contatori thinking / risposta
        ttk.Label(monitor_frame, text="Thinking:", font=(FONT_FAMILY, 8)).grid(
            row=2, column=0, sticky=tk.W, pady=1)
        self.monitor_thinking_label = ttk.Label(
            monitor_frame, text="0 token", font=(FONT_FAMILY, 8), foreground="#aaaaaa"
        )
        self.monitor_thinking_label.grid(row=2, column=1, sticky=tk.E)

        ttk.Label(monitor_frame, text="Risposta:", font=(FONT_FAMILY, 8)).grid(
            row=3, column=0, sticky=tk.W, pady=1)
        self.monitor_response_label = ttk.Label(
            monitor_frame, text="0 token", font=(FONT_FAMILY, 8), foreground="#aaaaaa"
        )
        self.monitor_response_label.grid(row=3, column=1, sticky=tk.E)

        ttk.Label(monitor_frame, text="Velocità:", font=(FONT_FAMILY, 8)).grid(
            row=4, column=0, sticky=tk.W, pady=1)
        self.monitor_speed_label = ttk.Label(
            monitor_frame, text="-- tok/s", font=(FONT_FAMILY, 8), foreground="#aaaaaa"
        )
        self.monitor_speed_label.grid(row=4, column=1, sticky=tk.E)

        ttk.Label(monitor_frame, text="Tempo:", font=(FONT_FAMILY, 8)).grid(
            row=5, column=0, sticky=tk.W, pady=1)
        self.monitor_time_label = ttk.Label(
            monitor_frame, text="0s", font=(FONT_FAMILY, 8), foreground="#aaaaaa"
        )
        self.monitor_time_label.grid(row=5, column=1, sticky=tk.E)

        ttk.Separator(monitor_frame, orient='horizontal').grid(
            row=6, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=4)

        # Log eventi ultimi N eventi — scrollabile
        ttk.Label(monitor_frame, text="Log eventi:", font=(FONT_FAMILY, 8)).grid(
            row=7, column=0, columnspan=2, sticky=tk.W, pady=(0, 2))

        self.monitor_log = tk.Text(
            monitor_frame, height=6, width=36,
            font=("Consolas", 7),
            bg="#1a1a1a", fg="#cccccc",
            state='disabled',
            wrap=tk.WORD
        )
        self.monitor_log.grid(row=8, column=0, columnspan=2, sticky=(tk.W, tk.E))

        # Tag colori per il log
        self.monitor_log.tag_config("thinking", foreground="#FFB74D")
        self.monitor_log.tag_config("responding", foreground="#81C784")
        self.monitor_log.tag_config("done", foreground="#64B5F6")
        self.monitor_log.tag_config("error", foreground="#EF5350")
        self.monitor_log.tag_config("info", foreground="#888888")

    def _setup_right_panel(self):
        """Pannello destro: titolo, messaggio, conversazione, status."""
        right = ttk.Frame(self.root, padding="8")
        right.grid(row=0, column=1, sticky=(tk.N, tk.S, tk.E, tk.W), padx=(4, 8), pady=8)
        right.columnconfigure(0, weight=1)
        right.rowconfigure(3, weight=1)  # Area conversazione espandibile

        row = 0

        # --- Titolo ---
        title_frame = ttk.Frame(right)
        title_frame.grid(row=row, column=0, sticky=(tk.W, tk.E), pady=(0, 4))
        title_frame.columnconfigure(1, weight=1)
        row += 1

        ttk.Label(title_frame, text="Titolo:").grid(row=0, column=0, sticky=tk.W, padx=(0, 6))
        self.title_entry = ttk.Entry(title_frame)
        self.title_entry.grid(row=0, column=1, sticky=(tk.W, tk.E))

        # --- Messaggio ---
        msg_frame = ttk.Frame(right)
        msg_frame.grid(row=row, column=0, sticky=(tk.W, tk.E), pady=(0, 4))
        msg_frame.columnconfigure(0, weight=1)
        row += 1

        self.message_text = scrolledtext.ScrolledText(
            msg_frame, height=5,
            font=(FONT_FAMILY, MESSAGE_FONT_SIZE),
            wrap=tk.WORD
        )
        self.message_text.grid(row=0, column=0, sticky=(tk.W, tk.E))
        self.message_text.bind('<KeyRelease>', self._update_message_token_count)

        self.message_tokens_label = ttk.Label(
            msg_frame, text="Token stimati: ~0 (≈ 0 caratteri)",
            foreground="#666666", font=(FONT_FAMILY, 8)
        )
        self.message_tokens_label.grid(row=1, column=0, sticky=tk.W, pady=(2, 0))

        # --- Pulsanti Azione ---
        btn_frame = ttk.Frame(right)
        btn_frame.grid(row=row, column=0, sticky=(tk.W, tk.E), pady=(4, 4))
        row += 1

        self.generate_btn = tk.Button(
            btn_frame, text="Genera Risposta",
            command=self._on_generate,
            width=20, height=2,
            font=(FONT_FAMILY, 10, "bold"),
            bg="#4CAF50", fg="white",
            activebackground="#45a049",
            cursor="hand2", relief=tk.RAISED, bd=2
        )
        self.generate_btn.pack(side=tk.LEFT, padx=(0, 8))

        self.save_btn = tk.Button(
            btn_frame, text="Salva",
            command=self._on_save,
            width=12, height=2,
            font=(FONT_FAMILY, 10, "bold"),
            bg="#2196F3", fg="white",
            activebackground="#0b7dda",
            cursor="hand2", relief=tk.RAISED, bd=2
        )
        self.save_btn.pack(side=tk.LEFT, padx=(0, 8))

        self.reset_btn = tk.Button(
            btn_frame, text="Reset",
            command=self._on_reset,
            width=12, height=2,
            font=(FONT_FAMILY, 10, "bold"),
            bg="#f44336", fg="white",
            activebackground="#da190b",
            cursor="hand2", relief=tk.RAISED, bd=2
        )
        self.reset_btn.pack(side=tk.LEFT)

        # --- Area Conversazione ---
        conv_frame = ttk.Frame(right)
        conv_frame.grid(row=row, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(0, 4))
        conv_frame.columnconfigure(0, weight=1)
        conv_frame.rowconfigure(1, weight=1)
        row += 1

        self.conversation_tokens_label = ttk.Label(
            conv_frame,
            text="Token totali: 0 | Ultima risposta: 0",
            foreground="#666666", font=(FONT_FAMILY, 8)
        )
        self.conversation_tokens_label.grid(row=0, column=0, sticky=tk.W, pady=(0, 2))

        self.response_text = scrolledtext.ScrolledText(
            conv_frame, height=20,
            font=(FONT_FAMILY, RESPONSE_FONT_SIZE),
            wrap=tk.WORD, state='disabled'
        )
        self.response_text.grid(row=1, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        self.response_text.tag_config("timestamp", foreground=COLOR_TIMESTAMP)
        self.response_text.tag_config("separator", foreground=COLOR_TIMESTAMP)

        # --- Status Bar ---
        status_frame = ttk.Frame(right)
        status_frame.grid(row=row, column=0, sticky=(tk.W, tk.E))
        row += 1

        ttk.Label(status_frame, text="Context Length:").pack(side=tk.LEFT)
        self.max_tokens_display = ttk.Entry(status_frame, width=12, state='readonly')
        self.max_tokens_display.pack(side=tk.LEFT, padx=(4, 12))

        self.status_label = ttk.Label(status_frame, text="")
        self.status_label.pack(side=tk.LEFT)

    # =========================================================================
    # SERVER llama.cpp
    # =========================================================================

    def _on_toggle_server(self):
        """Avvia o ferma il server llama.cpp."""
        if self._server_status == "on":
            self._stop_llamacpp_server()
        elif self._server_status == "off":
            self._start_llamacpp_server()

    def _start_llamacpp_server(self):
        """Avvia llama.cpp server in subprocess."""
        context_size = int(self.context_combo.get())

        cmd = [
            LLAMACPP_SERVER_PATH,
            "-m", LLAMACPP_MODEL_PATH,
            "-c", str(context_size),
            "--host", "127.0.0.1",
            "--port", "8080",
        ]
        # Aggiunge flag dal settings
        for flag in LLAMACPP_LAUNCH_FLAGS.split():
            cmd.append(flag)

        self._set_server_status("starting")
        logger.info(f"Avvio llama.cpp: {' '.join(cmd)}")

        def start_thread():
            try:
                self._llamacpp_process = subprocess.Popen(
                    cmd,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, 'CREATE_NO_WINDOW') else 0
                )

                # Attende fino a 60 secondi per il caricamento modello
                llamacpp_manager = LLMManagerFactory.create(BACKEND_LLAMACPP)
                for _ in range(60):
                    time.sleep(1)
                    if llamacpp_manager.check_service():
                        self.root.after(0, lambda: self._set_server_status("on"))
                        self.root.after(0, lambda: self._show_status("llama.cpp server attivo", COLOR_SUCCESS))
                        # Ricarica dropdown modelli
                        self.root.after(0, self._refresh_llamacpp_model)
                        return

                # Timeout
                self.root.after(0, lambda: self._set_server_status("off"))
                self.root.after(0, lambda: self._show_status("Timeout avvio server", COLOR_ERROR))

            except FileNotFoundError:
                self.root.after(0, lambda: self._set_server_status("off"))
                self.root.after(0, lambda: self._show_status(
                    f"llama-server.exe non trovato: {LLAMACPP_SERVER_PATH}", COLOR_ERROR
                ))
            except Exception as e:
                logger.error(f"Errore avvio llama.cpp: {e}")
                self.root.after(0, lambda: self._set_server_status("off"))

        threading.Thread(target=start_thread, daemon=True).start()

    def _stop_llamacpp_server(self):
        """Ferma il server llama.cpp."""
        if self._llamacpp_process:
            try:
                self._llamacpp_process.terminate()
                self._llamacpp_process = None
                logger.info("llama.cpp server fermato")
            except Exception as e:
                logger.error(f"Errore stop server: {e}")

        self._set_server_status("off")
        self._show_status("Server llama.cpp fermato", COLOR_SUCCESS)

    def _set_server_status(self, status: str):
        """Aggiorna indicatore visivo stato server."""
        self._server_status = status

        if status == "on":
            color = COLOR_SERVER_ON
            text = "Attivo"
            btn_text = "Ferma Server"
            btn_color = "#f44336"
        elif status == "starting":
            color = COLOR_SERVER_STARTING
            text = "Avvio in corso..."
            btn_text = "Avvio..."
            btn_color = "#FF9800"
        else:
            color = COLOR_SERVER_OFF
            text = "Non attivo"
            btn_text = "Avvia Server"
            btn_color = "#2196F3"

        self._draw_server_indicator(color)
        self.server_status_label.config(text=text, foreground=color)
        self.server_btn.config(
            text=btn_text, bg=btn_color,
            state=tk.DISABLED if status == "starting" else tk.NORMAL
        )

    def _draw_server_indicator(self, color: str):
        """Disegna cerchio colorato come indicatore stato."""
        self.server_status_canvas.delete("all")
        self.server_status_canvas.create_oval(2, 2, 12, 12, fill=color, outline=color)

    def _on_context_size_changed(self, event):
        """Callback cambio context size — aggiorna models.json display."""
        self._current_context_size = int(self.context_combo.get())
        logger.info(f"Context size impostata: {self._current_context_size} token")
        self._show_status(
            f"Context: {self._current_context_size} token. Riavvia server per applicare.",
            COLOR_SERVER_STARTING
        )

    def _refresh_llamacpp_model(self):
        """Aggiunge il modello llama.cpp al dropdown dopo avvio server."""
        current_values = list(self.model_combo['values'])
        for model in self.models_config.get("models", []):
            if model.get("backend") == BACKEND_LLAMACPP and model["name"] not in current_values:
                current_values.insert(0, model["name"])

        self.model_combo['values'] = current_values
        if current_values:
            self.model_combo.current(0)
            self._on_model_changed(None)

    # =========================================================================
    # PRESET PARAMETRI
    # =========================================================================

    def _apply_preset(self, preset: dict):
        """Applica preset parametri ai campi temperatura/top-k/top-p."""
        self.temp_entry.delete(0, tk.END)
        self.temp_entry.insert(0, str(preset["temperature"]))

        self.topk_entry.delete(0, tk.END)
        self.topk_entry.insert(0, str(preset["top_k"]))

        self.topp_entry.delete(0, tk.END)
        self.topp_entry.insert(0, str(preset["top_p"]))

        self._show_status(
            f"Preset '{preset['label']}' applicato — {preset['description']}",
            COLOR_SUCCESS
        )

    # =========================================================================
    # CARICAMENTO FILE
    # =========================================================================

    def _on_load_file(self):
        """Apre dialog selezione file e carica il contenuto."""
        filepath = filedialog.askopenfilename(
            title="Seleziona file da caricare nel prompt",
            filetypes=FileLoader.get_file_dialog_types()
        )

        if not filepath:
            return

        result = FileLoader.load(filepath)

        if not result.success:
            messagebox.showerror("Errore caricamento file", result.error_message)
            return

        self._loaded_file = result
        self._update_file_ui(result)
        self._show_status(
            f"File caricato: {result.filename} (~{result.estimated_tokens} token)",
            COLOR_SUCCESS
        )

    def _on_clear_file(self):
        """Rimuove il file caricato."""
        self._loaded_file = None
        self.file_info_label.config(text="Nessun file caricato", foreground="#888888")
        self.file_token_label.config(text="")
        self.clear_file_btn.config(state=tk.DISABLED)

    def _update_file_ui(self, result: FileLoadResult):
        """Aggiorna UI con info file caricato."""
        self.file_info_label.config(
            text=f"{result.filename} ({result.file_type})",
            foreground="#aaddaa"
        )

        # Colore token in base alla quantità
        token_color = "#2d862d" if result.estimated_tokens < 500 else \
                      "#b8860b" if result.estimated_tokens < 2000 else "#cc4444"

        self.file_token_label.config(
            text=f"~{result.estimated_tokens:,} token ({result.char_count:,} caratteri)",
            foreground=token_color
        )
        self.clear_file_btn.config(state=tk.NORMAL)

    # =========================================================================
    # MONITORAGGIO GENERAZIONE (callback da LlamaCppManager)
    # =========================================================================

    def _on_generation_event(self, event):
        """
        Callback chiamato da LlamaCppManager ad ogni chunk.
        Schedulato nel thread UI tramite root.after — thread-safe.
        """
        from llama_cpp_manager import PHASE_THINKING, PHASE_RESPONDING, PHASE_DONE, PHASE_ERROR
        self.root.after(0, lambda e=event: self._update_monitor_ui(e))

    def _update_monitor_ui(self, event):
        """Aggiorna pannello monitor con i dati dell'evento corrente."""
        from llama_cpp_manager import PHASE_THINKING, PHASE_RESPONDING, PHASE_DONE, PHASE_ERROR

        # --- Fase e colori ---
        if event.phase == PHASE_THINKING:
            phase_text = "🧠 Thinking..."
            phase_color = "#FFB74D"
            log_tag = "thinking"
        elif event.phase == PHASE_RESPONDING:
            phase_text = "✍ Risposta in corso"
            phase_color = "#81C784"
            log_tag = "responding"
        elif event.phase == PHASE_DONE:
            phase_text = "✓ Completato" if not event.is_truncated else "⚠ Troncato"
            phase_color = "#64B5F6" if not event.is_truncated else "#FF7043"
            log_tag = "done"
        elif event.phase == PHASE_ERROR:
            phase_text = "✕ Errore"
            phase_color = "#EF5350"
            log_tag = "error"
        else:
            phase_text = "In attesa"
            phase_color = "#888888"
            log_tag = "info"

        self.monitor_phase_label.config(text=phase_text, foreground=phase_color)

        # --- Barra progresso ---
        if event.phase == PHASE_THINKING:
            if self.monitor_progress['mode'] != 'indeterminate':
                self.monitor_progress.config(mode='indeterminate')
                self.monitor_progress.start(50)
        elif event.phase == PHASE_RESPONDING:
            if self.monitor_progress['mode'] != 'determinate':
                self.monitor_progress.stop()
                self.monitor_progress.config(mode='determinate', maximum=100)
            # Progresso risposta relativo al context disponibile
            if self._current_context_size > 0:
                pct = min(100, event.tokens_so_far / self._current_context_size * 100)
                self.monitor_progress['value'] = pct
        elif event.phase in (PHASE_DONE, PHASE_ERROR):
            self.monitor_progress.stop()
            self.monitor_progress.config(mode='determinate')
            self.monitor_progress['value'] = 100 if event.phase == PHASE_DONE else 0

        # --- Contatori ---
        self.monitor_thinking_label.config(
            text=f"{event.thinking_tokens:,} token",
            foreground="#FFB74D" if event.thinking_tokens > 0 else "#aaaaaa"
        )
        self.monitor_response_label.config(
            text=f"{event.response_tokens:,} token",
            foreground="#81C784" if event.response_tokens > 0 else "#aaaaaa"
        )

        if event.tokens_per_second > 0:
            self.monitor_speed_label.config(
                text=f"{event.tokens_per_second:.1f} tok/s",
                foreground="#64B5F6"
            )
            # Aggiorna anche tok/s nel pannello sessione
            self.toks_label.config(
                text=f"{event.tokens_per_second:.1f} tok/s",
                foreground="#44cc44"
            )

        if event.elapsed_seconds > 0:
            self.monitor_time_label.config(
                text=f"{event.elapsed_seconds:.1f}s",
                foreground="#aaaaaa"
            )

        # --- Log eventi (solo milestone, non ogni chunk) ---
        log_text = None

        if event.phase == PHASE_THINKING and event.thinking_tokens % 100 == 0 and event.thinking_tokens > 0:
            log_text = f"[{event.elapsed_seconds:.0f}s] Thinking: {event.thinking_tokens} tok"
        elif event.phase == PHASE_RESPONDING and event.response_tokens == 1:
            log_text = f"[{event.elapsed_seconds:.0f}s] → Inizio risposta ({event.thinking_tokens} tok thinking)"
        elif event.phase == PHASE_RESPONDING and event.response_tokens % 100 == 0:
            log_text = f"[{event.elapsed_seconds:.0f}s] Risposta: {event.response_tokens} tok"
        elif event.phase == PHASE_DONE:
            if event.is_truncated:
                log_text = f"[{event.elapsed_seconds:.0f}s] ⚠ TRONCATO — aumenta context"
            else:
                log_text = (
                    f"[{event.elapsed_seconds:.0f}s] ✓ Fine — "
                    f"think:{event.thinking_tokens} resp:{event.response_tokens} "
                    f"@ {event.tokens_per_second:.1f} tok/s"
                )
        elif event.phase == PHASE_ERROR:
            log_text = f"ERRORE: {event.chunk_text[:50]}"

        if log_text:
            self._append_monitor_log(log_text, log_tag)

    def _append_monitor_log(self, text: str, tag: str = "info"):
        """Aggiunge riga al log monitor mantenendo massimo 50 righe."""
        self.monitor_log.config(state='normal')
        self.monitor_log.insert(tk.END, text + "\n", tag)

        # Mantieni max 50 righe
        lines = int(self.monitor_log.index('end-1c').split('.')[0])
        if lines > 50:
            self.monitor_log.delete('1.0', '2.0')

        self.monitor_log.see(tk.END)
        self.monitor_log.config(state='disabled')

    def _reset_monitor(self):
        """Azzera il pannello monitor per una nuova generazione."""
        self.monitor_phase_label.config(text="In attesa", foreground="#888888")
        self.monitor_progress.stop()
        self.monitor_progress.config(mode='indeterminate')
        self.monitor_thinking_label.config(text="0 token", foreground="#aaaaaa")
        self.monitor_response_label.config(text="0 token", foreground="#aaaaaa")
        self.monitor_speed_label.config(text="-- tok/s", foreground="#aaaaaa")
        self.monitor_time_label.config(text="0s", foreground="#aaaaaa")
        self.monitor_log.config(state='normal')
        self.monitor_log.delete('1.0', tk.END)
        self.monitor_log.config(state='disabled')

    def _on_metrics_update(self, metrics: SystemMetrics):
        """Callback aggiornamento metriche — schedulato nel thread UI."""
        self.root.after(0, lambda m=metrics: self._update_metrics_ui(m))

    def _update_metrics_ui(self, metrics: SystemMetrics):
        """Aggiorna pannello sessione con nuove metriche."""
        # RAM
        if metrics.ram_total_gb > 0:
            self.ram_label.config(
                text=f"{metrics.ram_used_gb:.1f} / {metrics.ram_total_gb:.1f} GB  "
                     f"({metrics.ram_percent:.0f}%)"
            )
            self.ram_progress['value'] = metrics.ram_percent

        # VRAM
        if metrics.vram_available():
            self.vram_label.config(
                text=f"{metrics.vram_used_mb:.0f} / {metrics.vram_total_mb:.0f} MB  "
                     f"({metrics.vram_percent:.0f}%)"
            )
            self.vram_progress['value'] = metrics.vram_percent
        else:
            self.vram_label.config(text="GPUtil non installato")

    def _update_session_tokens(self, tokens_used: int, context_size: int):
        """Aggiorna barra token usati/disponibili."""
        percent = min(100, (tokens_used / context_size * 100) if context_size > 0 else 0)
        self.tokens_used_label.config(text=f"{tokens_used:,} / {context_size:,}")
        self.token_progress['value'] = percent

    # =========================================================================
    # INIZIALIZZAZIONE BACKEND
    # =========================================================================

    def _load_models_config(self) -> dict:
        try:
            config_path = Path(__file__).parent / "models.json"
            with open(config_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Errore caricamento models.json: {e}")
            return {"models": []}

    def _get_model_backend(self, model_name: str) -> str:
        for model in self.models_config.get("models", []):
            if model["name"] == model_name:
                return model.get("backend", BACKEND_OLLAMA)
        return BACKEND_OLLAMA

    def _initialize_backends(self):
        """Inizializza backend disponibili in thread separato."""
        def init():
            valid_models = []

            # Ollama
            ollama_manager = LLMManagerFactory.create(BACKEND_OLLAMA)
            if ollama_manager and ollama_manager.start_service():
                ollama_models = ollama_manager.get_available_models()
                for model in self.models_config.get("models", []):
                    if (model.get("backend", BACKEND_OLLAMA) == BACKEND_OLLAMA
                            and model["name"] in ollama_models):
                        valid_models.append(model["name"])

            # llama.cpp — controlla se già attivo (avviato prima della GUI)
            llamacpp_manager = LLMManagerFactory.create(BACKEND_LLAMACPP)
            if llamacpp_manager and llamacpp_manager.check_service():
                for model in self.models_config.get("models", []):
                    if model.get("backend") == BACKEND_LLAMACPP:
                        valid_models.insert(0, model["name"])
                self.root.after(0, lambda: self._set_server_status("on"))

            if not valid_models:
                self.root.after(0, lambda: self._show_status(
                    "Nessun modello disponibile. Avvia Ollama o il server llama.cpp.",
                    COLOR_ERROR
                ))
                return

            self.root.after(0, lambda: self._update_model_dropdown(valid_models))

        threading.Thread(target=init, daemon=True).start()

    def _update_model_dropdown(self, models: list):
        self.model_combo['values'] = models
        if models:
            self.model_combo.current(0)
            self._on_model_changed(None)

    def _on_model_changed(self, event):
        model_name = self.model_combo.get()
        if not model_name:
            return

        backend = self._get_model_backend(model_name)
        self.current_backend = backend
        self.current_manager = LLMManagerFactory.create(backend)

        self.conversation.set_model(model_name)
        self._update_max_tokens_display(model_name)
        self._update_backend_indicator(backend)

        # Mostra/nascondi context dropdown (solo rilevante per llama.cpp)
        logger.info(f"Modello: {model_name} | Backend: {backend}")

        if backend == BACKEND_OLLAMA:
            def fetch_ctx():
                max_ctx = self.current_manager.get_model_context_length(model_name)
                if max_ctx:
                    sizes = sorted(set([s for s in CONTEXT_SIZES if s <= max_ctx] + [max_ctx]))
                    self.root.after(0, lambda: self.ollama_context_combo.config(
                        values=[str(s) for s in sizes]
                    ))
                    self.root.after(0, lambda: self.ollama_ctx_max_label.config(
                        text=f"max: {max_ctx:,}"
                    ))
            threading.Thread(target=fetch_ctx, daemon=True).start()

    def _update_backend_indicator(self, backend: str):
        label = BACKEND_LABELS.get(backend, backend)
        color = COLOR_SERVER_ON if backend == BACKEND_OLLAMA else "#4488ff"
        self.backend_label.config(text=label, foreground=color)

    def _update_max_tokens_display(self, model_name: str):
        for model in self.models_config.get("models", []):
            if model["name"] == model_name:
                context_length = model.get("context_length", 0)
                self.max_tokens_display.config(state='normal')
                self.max_tokens_display.delete(0, tk.END)
                self.max_tokens_display.insert(0, f"{context_length:,}")
                self.max_tokens_display.config(state='readonly')
                break

    # =========================================================================
    # GENERAZIONE RISPOSTA
    # =========================================================================

    def _on_generate(self):
        if self.is_generating:
            self._show_status("Generazione già in corso...", COLOR_ERROR)
            return

        if self.current_manager is None:
            self._show_status("Nessun backend disponibile", COLOR_ERROR)
            return

        message = self.message_text.get("1.0", tk.END).strip()
        if not message:
            self._show_status("Inserire un messaggio", COLOR_ERROR)
            return

        all_valid, values, errors = self.validator.validate_all_parameters(
            self.temp_entry.get(),
            self.topk_entry.get(),
            self.topp_entry.get(),
            self.maxtokens_entry.get()
        )

        if not all_valid:
            self._show_status(f"Errori validazione: {', '.join(errors)}", COLOR_ERROR)
            return

        temperature = values.get('temperature', DEFAULT_TEMPERATURE)
        top_k = values.get('top_k', DEFAULT_TOP_K)
        top_p = values.get('top_p', DEFAULT_TOP_P)
        max_tokens = values.get('max_tokens', None)

        # Costruisce prompt con file se presente
        # if self._loaded_file:
        #     prompt = FileLoader.build_prompt_with_file(message, self._loaded_file)
        # else:
        #     prompt = message

        if self._loaded_file:
            prompt = FileLoader.build_prompt_with_file(message, self._loaded_file)
        else:
            prompt = message

        # Disabilita thinking mode se checkbox deselezionato
        if self.thinking_mode_var.get():
            prompt = " /no_think" + prompt

        self.conversation.set_parameters(temperature, top_k, top_p, max_tokens)
        self.conversation.add_user_message(message)

        display_msg = f"Messaggio: {message}"
        if self._loaded_file:
            display_msg += f"\n[File allegato: {self._loaded_file.filename}]"
        self._append_to_conversation(display_msg, is_user=True)

        self.message_text.delete("1.0", tk.END)

        # Resetta pannello monitor e collega callback se backend è llama.cpp
        self._reset_monitor()
        if self.current_backend == BACKEND_LLAMACPP:
            from llama_cpp_manager import LlamaCppManager
            if isinstance(self.current_manager, LlamaCppManager):
                self.current_manager.set_generation_callback(self._on_generation_event)
                self._append_monitor_log("Generazione avviata...", "info")

        self._generate_response_async(prompt, temperature, top_k, top_p, max_tokens)

    def _generate_response_async(
        self, prompt: str, temperature: float,
        top_k: int, top_p: float, max_tokens: Optional[int]
    ):
        def generate():
            self.is_generating = True
            self.current_response = ""
            generation_start = time.time()

            self.root.after(0, lambda: self.generate_btn.config(state='disabled'))
            self.root.after(0, lambda: self._show_status(
                f"Generazione... {BACKEND_LABELS.get(self.current_backend, '')}",
                COLOR_SUCCESS
            ))

            try:
                model = self.model_combo.get()
                context = self.current_manager.get_last_context()

                model_info = self.current_manager.get_model_info(model)
                if model_info:
                    model_config = next(
                        (m for m in self.models_config.get("models", []) if m["name"] == model),
                        None
                    )
                    self.conversation.set_model_details({
                        "name": model,
                        "backend": self.current_backend,
                        "size_gb": model_config.get("size_gb") if model_config else None,
                        "context_length": model_config.get("context_length") if model_config else None,
                        "details": model_info.get("details", {}),
                    })


                stream_kwargs = dict(
                    model=model, prompt=prompt, context=context,
                    temperature=temperature, top_k=top_k,
                    top_p=top_p, max_tokens=max_tokens,
                )
                if self.current_backend == BACKEND_LLAMACPP:
                    stream_kwargs["thinking_enabled"] = self.thinking_mode_var.get()
                else:
                    stream_kwargs["num_ctx"] = int(self.ollama_context_combo.get())

                for chunk_text, _ in self.current_manager.generate_stream(**stream_kwargs):
                # stream_kwargs = dict(
                #     model=model, prompt=prompt, context=context,
                #     temperature=temperature, top_k=top_k,
                #     top_p=top_p, max_tokens=max_tokens,
                # )
                # if self.current_backend == BACKEND_LLAMACPP:
                #     stream_kwargs["thinking_enabled"] = self.thinking_mode_var.get()
                #
                # for chunk_text, _ in self.current_manager.generate_stream(**stream_kwargs):

                # thinking = (
                #     self.thinking_mode_var.get() == False
                #     if self.current_backend == BACKEND_LLAMACPP
                #     else True
                # )
                #
                # for chunk_text, _ in self.current_manager.generate_stream(
                #         model=model, prompt=prompt, context=context,
                #         temperature=temperature, top_k=top_k,
                #         top_p=top_p, max_tokens=max_tokens,
                #         thinking_enabled=thinking
                # ):
                # for chunk_text, _ in self.current_manager.generate_stream(
                #     model=model, prompt=prompt, context=context,
                #     temperature=temperature, top_k=top_k,
                #     top_p=top_p, max_tokens=max_tokens
                # ):
                    self.current_response += chunk_text
                    self.root.after(0, lambda c=chunk_text: self._append_chunk(c))

                generation_duration = time.time() - generation_start
                final_metrics = self.current_manager.get_last_metrics()

                performance_metrics = {
                    "generation_duration_seconds": round(generation_duration, 3),
                    "response_length_chars": len(self.current_response),
                    "backend": self.current_backend,
                }
                if final_metrics:
                    performance_metrics.update({
                        "total_duration_seconds": final_metrics.get("total_duration_seconds"),
                        "tokens_generated": final_metrics.get("eval_count"),
                        "tokens_per_second": final_metrics.get("tokens_per_second"),
                    })

                self.conversation.add_assistant_message(
                    content=self.current_response,
                    generation_params={
                        "temperature": temperature, "top_k": top_k,
                        "top_p": top_p, "max_tokens": max_tokens,
                        "backend": self.current_backend,
                    },
                    performance_metrics=performance_metrics,
                    token_count=final_metrics.get("eval_count") if final_metrics else None
                )

                # Aggiorna metriche aggregate
                if final_metrics and final_metrics.get("eval_count"):
                    if self.conversation.total_tokens_generated is None:
                        self.conversation.total_tokens_generated = 0
                    self.conversation.total_tokens_generated += final_metrics["eval_count"]

                if self.conversation.total_duration_seconds is None:
                    self.conversation.total_duration_seconds = 0
                self.conversation.total_duration_seconds += generation_duration

                self.root.after(0, self._update_conversation_token_count)

                # Aggiorna tok/s nel pannello sessione
                if final_metrics and final_metrics.get("tokens_per_second"):
                    tps = final_metrics["tokens_per_second"]
                    self.root.after(0, lambda t=tps: self.toks_label.config(
                        text=f"{t} tok/s", foreground=COLOR_SUCCESS
                    ))

                # Aggiorna barra token usati
                if final_metrics and final_metrics.get("eval_count"):
                    # context_size = self._current_context_size if self.current_backend == BACKEND_LLAMACPP else 0
                    if self.current_backend == BACKEND_LLAMACPP:
                        context_size = self._current_context_size
                    else:
                        # Prendi context length dal modello corrente
                        model_config = next(
                            (m for m in self.models_config.get("models", []) if m["name"] == self.model_combo.get()),
                            None
                        )
                        context_size = model_config.get("context_length", 0) if model_config else 0
                    if context_size > 0:
                        #tokens_used = final_metrics["eval_count"]
                        tokens_used = self.conversation.total_tokens_generated or 0
                        self.root.after(0, lambda u=tokens_used, c=context_size:
                                        self._update_session_tokens(u, c))

                status = f"Completato {BACKEND_LABELS.get(self.current_backend, '')} ({len(self.current_response)} char"
                if final_metrics and final_metrics.get("tokens_per_second"):
                    status += f", {final_metrics['tokens_per_second']} tok/s"
                status += ")"
                self.root.after(0, lambda s=status: self._show_status(s, COLOR_SUCCESS))

            except Exception as e:
                logger.error(f"Errore generazione: {e}")
                err = str(e)
                self.root.after(0, lambda msg=err: self._show_status(f"Errore: {msg}", COLOR_ERROR))
                # self.root.after(0, lambda: self._show_status(f"Errore: {str(e)}", COLOR_ERROR))
            finally:
                self.is_generating = False
                self.root.after(0, lambda: self.generate_btn.config(state='normal'))

        threading.Thread(target=generate, daemon=True).start()

    # =========================================================================
    # UI HELPERS
    # =========================================================================

    def _append_to_conversation(self, text: str, is_user: bool = False):
        self.response_text.config(state='normal')
        if self.response_text.get("1.0", tk.END).strip():
            self.response_text.insert(tk.END, "\n" + CONVERSATION_SEPARATOR + "\n", "separator")
        from datetime import datetime
        self.response_text.insert(
            tk.END, f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}]\n", "timestamp"
        )
        self.response_text.insert(tk.END, text + "\n")
        if is_user:
            self.response_text.insert(tk.END, "\nRisposta: ")
        self.response_text.see(tk.END)
        self.response_text.config(state='disabled')

    def _append_chunk(self, chunk: str):
        self.response_text.config(state='normal')
        self.response_text.insert(tk.END, chunk)
        self.response_text.see(tk.END)
        self.response_text.config(state='disabled')

    def _on_save(self):
        if self.conversation.is_empty():
            self._show_status("Nessuna conversazione da salvare", COLOR_ERROR)
            return
        title = self.title_entry.get().strip() or self.conversation.title
        self.conversation.title = title
        json_path, txt_path = self.file_handler.save_conversation(
            self.conversation.to_dict(),
            self.conversation.get_conversation_text(include_timestamps=True),
            title
        )
        if json_path and txt_path:
            self._show_status(f"Salvata: {title}", COLOR_SUCCESS)
        else:
            self._show_status("Errore salvataggio", COLOR_ERROR)

    def _on_reset(self):
        if not self.conversation.is_empty():
            response = messagebox.askyesnocancel(
                "Reset", "Salvare prima di resettare?\n\nSì=Salva  No=Resetta  Annulla=Nulla"
            )
            if response is None:
                return
            if response:
                self._on_save()

        self.conversation.clear()
        if self.current_manager:
            self.current_manager.clear_context()

        self.message_text.delete("1.0", tk.END)
        self.response_text.config(state='normal')
        self.response_text.delete("1.0", tk.END)
        self.response_text.config(state='disabled')
        self.title_entry.delete(0, tk.END)

        self._apply_preset(PARAMETER_PRESETS[1])  # Reset a preset Bilanciato
        self.maxtokens_entry.delete(0, tk.END)
        self._on_clear_file()

        self.conversation = ConversationManager()
        self.conversation.set_model(self.model_combo.get())

        self._update_message_token_count()
        self.conversation_tokens_label.config(text="Token totali: 0 | Ultima risposta: 0")
        self.toks_label.config(text="-- tok/s", foreground="#aaaaaa")
        self.token_progress['value'] = 0
        self._reset_monitor()
        self._show_status("Conversazione resettata", COLOR_SUCCESS)

    def _show_status(self, message: str, color: str = COLOR_FG):
        self.status_label.config(text=message, foreground=color)

    def _show_error(self, message: str):
        self._show_status(message, COLOR_ERROR)
        messagebox.showerror("Errore", message)

    def _estimate_tokens(self, text: str) -> int:
        if not text.strip():
            return 0
        return max(1, int(len(text) / 4.5))

    def _update_message_token_count(self, event=None):
        text = self.message_text.get("1.0", tk.END).strip()
        char_count = len(text)
        token_estimate = self._estimate_tokens(text)
        color = "#2d862d" if token_estimate < 200 else \
                "#b8860b" if token_estimate < 800 else "#d2691e"
        self.message_tokens_label.config(
            text=f"Token stimati: ~{token_estimate} (≈ {char_count} caratteri)",
            foreground=color
        )

    def _update_conversation_token_count(self):
        total = self.conversation.total_tokens_generated or 0
        last = 0
        if self.conversation.messages:
            last_msg = self.conversation.messages[-1]
            if last_msg.role == "assistant" and last_msg.token_count:
                last = last_msg.token_count
        self.conversation_tokens_label.config(
            text=f"Token totali: {total:,} | Ultima risposta: {last:,}"
        )

    def _add_tooltip(self, widget, text: str):
        """Aggiunge tooltip semplice a un widget."""
        tooltip_window = None

        def show(event):
            nonlocal tooltip_window
            x = widget.winfo_rootx() + 20
            y = widget.winfo_rooty() + widget.winfo_height() + 4
            tooltip_window = tk.Toplevel(widget)
            tooltip_window.wm_overrideredirect(True)
            tooltip_window.wm_geometry(f"+{x}+{y}")
            label = tk.Label(
                tooltip_window, text=text,
                background="#ffffe0", relief=tk.SOLID, borderwidth=1,
                font=(FONT_FAMILY, 8), padx=6, pady=3
            )
            label.pack()

        def hide(event):
            nonlocal tooltip_window
            if tooltip_window:
                tooltip_window.destroy()
                tooltip_window = None

        widget.bind("<Enter>", show)
        widget.bind("<Leave>", hide)

    def _on_close(self):
        """Cleanup alla chiusura: ferma server e monitor."""
        self.system_monitor.stop()
        if self._llamacpp_process:
            try:
                self._llamacpp_process.terminate()
            except Exception:
                pass
        self.root.destroy()
