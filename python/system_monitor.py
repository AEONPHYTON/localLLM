"""
SystemMonitor: Lettura metriche sistema in tempo reale.
Fornisce RAM, VRAM, e stato server per il pannello sessione della GUI.
"""
import logging
import threading
import time
from typing import Optional, Callable, Dict

logger = logging.getLogger(__name__)


class SystemMetrics:
    """Snapshot metriche sistema in un dato momento."""

    def __init__(self):
        self.ram_total_gb: float = 0.0
        self.ram_used_gb: float = 0.0
        self.ram_available_gb: float = 0.0
        self.ram_percent: float = 0.0

        self.vram_total_mb: float = 0.0
        self.vram_used_mb: float = 0.0
        self.vram_free_mb: float = 0.0
        self.vram_percent: float = 0.0
        self.gpu_name: str = "N/A"

        self.cpu_percent: float = 0.0
        self.timestamp: float = time.time()

    def vram_available(self) -> bool:
        return self.vram_total_mb > 0


class SystemMonitor:
    """
    Monitora risorse sistema in background.

    Usa un thread daemon che aggiorna le metriche ogni N secondi
    e notifica la GUI tramite callback — evita di bloccare il thread UI.
    """

    def __init__(self, update_interval_seconds: float = 3.0):
        self._interval = update_interval_seconds
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._callback: Optional[Callable[[SystemMetrics], None]] = None
        self._last_metrics = SystemMetrics()
        self._lock = threading.Lock()

        # Verifica disponibilità librerie al costruttore
        self._psutil_available = self._check_psutil()
        self._gputil_available = self._check_gputil()

        if not self._psutil_available:
            logger.warning("psutil non disponibile — metriche RAM limitate. Installa: pip install psutil")
        if not self._gputil_available:
            logger.warning("GPUtil non disponibile — metriche VRAM non disponibili. Installa: pip install gputil")

    def _check_psutil(self) -> bool:
        try:
            import psutil
            return True
        except ImportError:
            return False

    # def _check_gputil(self) -> bool:
    #     try:
    #         import GPUtil
    #         return True
    #     except ImportError:
    #         return False
    def _check_gputil(self) -> bool:
        try:
            from pynvml import nvmlInit, nvmlShutdown
            nvmlInit()
            nvmlShutdown()
            return True
        except Exception:
            return False

    def start(self, callback: Callable[[SystemMetrics], None]):
        """
        Avvia il monitoraggio in background.

        Args:
            callback: Funzione chiamata ad ogni aggiornamento con le nuove metriche.
                      Viene eseguita nel thread monitor — usare root.after() per
                      aggiornare la UI Tkinter in modo thread-safe.
        """
        if self._running:
            return

        self._callback = callback
        self._running = True
        self._thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self._thread.start()
        logger.info("SystemMonitor avviato")

    def stop(self):
        """Ferma il monitoraggio."""
        self._running = False
        logger.info("SystemMonitor fermato")

    def get_last_metrics(self) -> SystemMetrics:
        """Restituisce l'ultimo snapshot metriche (thread-safe)."""
        with self._lock:
            return self._last_metrics

    def _monitor_loop(self):
        """Loop principale monitoraggio — gira in thread daemon."""
        while self._running:
            try:
                metrics = self._collect_metrics()
                with self._lock:
                    self._last_metrics = metrics
                if self._callback:
                    self._callback(metrics)
            except Exception as e:
                logger.error(f"Errore raccolta metriche: {e}")
            time.sleep(self._interval)

    def _collect_metrics(self) -> SystemMetrics:
        """Raccoglie snapshot metriche correnti."""
        metrics = SystemMetrics()

        # --- RAM ---
        if self._psutil_available:
            try:
                import psutil
                vm = psutil.virtual_memory()
                metrics.ram_total_gb = round(vm.total / (1024 ** 3), 2)
                metrics.ram_used_gb = round(vm.used / (1024 ** 3), 2)
                metrics.ram_available_gb = round(vm.available / (1024 ** 3), 2)
                metrics.ram_percent = vm.percent
                metrics.cpu_percent = psutil.cpu_percent(interval=None)
            except Exception as e:
                logger.debug(f"Errore lettura RAM: {e}")


        # --- VRAM ---
        if self._gputil_available:
            try:
                from pynvml import nvmlInit, nvmlDeviceGetHandleByIndex, \
                    nvmlDeviceGetMemoryInfo, nvmlDeviceGetName, nvmlShutdown
                nvmlInit()
                handle = nvmlDeviceGetHandleByIndex(0)
                info = nvmlDeviceGetMemoryInfo(handle)
                name = nvmlDeviceGetName(handle)
                metrics.gpu_name = name if isinstance(name, str) else name.decode()
                metrics.vram_total_mb = round(info.total / 1024**2, 1)
                metrics.vram_used_mb = round(info.used / 1024**2, 1)
                metrics.vram_free_mb = round(info.free / 1024**2, 1)
                metrics.vram_percent = round(
                    (info.used / info.total * 100) if info.total > 0 else 0, 1
                )
                nvmlShutdown()
            except Exception as e:
                logger.debug(f"Errore lettura VRAM: {e}")

        return metrics
