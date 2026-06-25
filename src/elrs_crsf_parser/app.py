from __future__ import annotations

import argparse
import queue
import sys
import threading
import time
import tkinter as tk
from datetime import datetime
from tkinter import messagebox, ttk

from elrs_crsf_parser.crsf import CRSFParser, ticks_to_percent, ticks_to_us

try:
    import serial
    from serial.tools import list_ports
except Exception as exc:  # pragma: no cover - exercised only without pyserial
    serial = None
    list_ports = None
    SERIAL_IMPORT_ERROR = exc
else:
    SERIAL_IMPORT_ERROR = None


BAUD_RATES = ["420000", "400000", "115200", "921600", "460800", "250000", "57600"]
POLL_INTERVAL_MS = 40
DEFAULT_LANGUAGE = "zh"
LANGUAGE_OPTIONS = {
    "zh": "\u4e2d\u6587",
    "en": "English",
}
LANGUAGE_CODES = {label: code for code, label in LANGUAGE_OPTIONS.items()}
CHANNEL_BAR_COLORS = [
    "#2563EB",
    "#16A34A",
    "#EA580C",
    "#9333EA",
    "#0891B2",
    "#DC2626",
    "#65A30D",
    "#C026D3",
    "#0284C7",
    "#CA8A04",
    "#059669",
    "#E11D48",
    "#4F46E5",
    "#0D9488",
    "#B45309",
    "#7C3AED",
]
TEXT = {
    "en": {
        "title": "ELRS CRSF Channel Parser",
        "port": "Port",
        "refresh": "Refresh",
        "baud": "Baud",
        "language": "Language",
        "connect": "Connect",
        "disconnect": "Disconnect",
        "headers": ("CH", "Ticks", "Microseconds", "Percent", "Level"),
        "footer": "CRSF 0x16 only. Default baud rate is 420000. Values are updated when valid channel frames arrive.",
        "ready": "Ready",
        "pyserial_missing": "pyserial is not installed: {error}",
        "ports_found": "Found {count} serial port(s)",
        "no_ports": "No serial ports found",
        "connection_failed": "Connection failed: {error}",
        "connected": "Connected to {port} @ {baud}",
        "disconnected": "Disconnected",
        "serial_error": "Serial error: {error}",
        "last_frame_empty": "Last frame: --",
        "last_frame": "Last frame: {time}",
        "frames": "Frames: {frames} / CH: {channel_frames} / FPS: {fps:.1f}",
        "crc_errors": "CRC errors: {crc_errors}",
        "discarded": "Discarded bytes: {discarded_bytes} / bad len: {invalid_lengths}",
        "msg_pyserial_missing_title": "pyserial missing",
        "msg_no_port_title": "No port",
        "msg_no_port_body": "No serial port selected.",
        "msg_invalid_baud_title": "Invalid baud",
        "msg_invalid_baud_body": "Baud rate must be a number.",
        "msg_connection_failed_title": "Connection failed",
    },
    "zh": {
        "title": "ELRS CRSF 通道解析器",
        "port": "串口",
        "refresh": "刷新",
        "baud": "波特率",
        "language": "语言",
        "connect": "连接",
        "disconnect": "断开",
        "headers": ("通道", "原始值", "微秒", "百分比", "电平"),
        "footer": "仅解析 CRSF 0x16 通道帧。默认波特率 420000，收到有效通道帧后实时更新。",
        "ready": "就绪",
        "pyserial_missing": "未安装 pyserial：{error}",
        "ports_found": "找到 {count} 个串口",
        "no_ports": "未找到串口",
        "connection_failed": "连接失败：{error}",
        "connected": "已连接 {port} @ {baud}",
        "disconnected": "已断开",
        "serial_error": "串口错误：{error}",
        "last_frame_empty": "最后帧：--",
        "last_frame": "最后帧：{time}",
        "frames": "帧数：{frames} / 通道帧：{channel_frames} / FPS：{fps:.1f}",
        "crc_errors": "CRC 错误：{crc_errors}",
        "discarded": "丢弃字节：{discarded_bytes} / 长度错误：{invalid_lengths}",
        "msg_pyserial_missing_title": "缺少 pyserial",
        "msg_no_port_title": "未选择串口",
        "msg_no_port_body": "请先选择一个串口。",
        "msg_invalid_baud_title": "波特率无效",
        "msg_invalid_baud_body": "波特率必须是数字。",
        "msg_connection_failed_title": "连接失败",
    },
}


class ELRSCrsfApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.geometry("900x640")
        self.root.minsize(760, 560)

        self.parser = CRSFParser()
        self.events: queue.Queue[tuple[str, object]] = queue.Queue()
        self.stop_event = threading.Event()
        self.reader_thread: threading.Thread | None = None
        self.poll_after_id: str | None = None
        self.serial_port = None
        self.connected = False
        self.language_code = DEFAULT_LANGUAGE
        self.last_stats = self.parser.stats.copy()
        self.current_fps = 0.0
        self.fps_sample_time = time.monotonic()
        self.fps_sample_frames = 0
        self.last_frame_time: str | None = None
        self.status_key = "ready"
        self.status_kwargs: dict[str, object] = {}

        self.port_var = tk.StringVar()
        self.baud_var = tk.StringVar(value=BAUD_RATES[0])
        self.language_var = tk.StringVar(value=LANGUAGE_OPTIONS[self.language_code])
        self.status_var = tk.StringVar()
        self.frames_var = tk.StringVar()
        self.crc_var = tk.StringVar()
        self.discard_var = tk.StringVar()
        self.last_frame_var = tk.StringVar()

        self.channel_tick_vars: list[tk.StringVar] = []
        self.channel_us_vars: list[tk.StringVar] = []
        self.channel_percent_vars: list[tk.StringVar] = []
        self.channel_bars: list[ttk.Progressbar] = []
        self.header_labels: list[ttk.Label] = []

        self._configure_style()
        self._build_layout()
        self._apply_language()
        self.refresh_ports()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.poll_after_id = self.root.after(POLL_INTERVAL_MS, self._poll_events)

        if SERIAL_IMPORT_ERROR is not None:
            self._set_status("pyserial_missing", error=SERIAL_IMPORT_ERROR)
            self.connect_button.configure(state=tk.DISABLED)

    def tr(self, key: str, **kwargs: object) -> str:
        text = TEXT[self.language_code][key]
        if isinstance(text, tuple):
            raise TypeError(f"translation key {key} is not a text string")
        return text.format(**kwargs)

    def _set_status(self, key: str, **kwargs: object) -> None:
        self.status_key = key
        self.status_kwargs = kwargs
        self.status_var.set(self.tr(key, **kwargs))

    def _apply_language(self, *_args: object) -> None:
        selected_code = LANGUAGE_CODES.get(self.language_var.get(), self.language_code)
        self.language_code = selected_code
        self.language_var.set(LANGUAGE_OPTIONS[self.language_code])

        self.root.title(self.tr("title"))
        self.port_label.configure(text=self.tr("port"))
        self.refresh_button.configure(text=self.tr("refresh"))
        self.baud_label.configure(text=self.tr("baud"))
        self.language_label.configure(text=self.tr("language"))
        self._update_connection_button()

        headers = TEXT[self.language_code]["headers"]
        for label, text in zip(self.header_labels, headers):
            label.configure(text=text)

        self.footer_label.configure(text=self.tr("footer"))
        self.status_var.set(self.tr(self.status_key, **self.status_kwargs))
        self._update_stats(self.last_stats)
        self._update_last_frame_label()

    def _update_connection_button(self) -> None:
        self.connect_button.configure(
            text=self.tr("disconnect" if self.connected else "connect")
        )

    def _update_last_frame_label(self) -> None:
        if self.last_frame_time is None:
            self.last_frame_var.set(self.tr("last_frame_empty"))
        else:
            self.last_frame_var.set(self.tr("last_frame", time=self.last_frame_time))

    def _configure_style(self) -> None:
        style = ttk.Style()
        if "clam" in style.theme_names():
            style.theme_use("clam")
        for index, color in enumerate(CHANNEL_BAR_COLORS, start=1):
            style.configure(
                f"Channel{index:02d}.Horizontal.TProgressbar",
                thickness=14,
                background=color,
                lightcolor=color,
                darkcolor=color,
                troughcolor="#D6D2CA",
                bordercolor="#A6A29B",
            )
        style.configure("Status.TLabel", padding=(4, 2))
        style.configure("Header.TLabel", font=("Segoe UI", 10, "bold"))

    def _build_layout(self) -> None:
        outer = ttk.Frame(self.root, padding=14)
        outer.pack(fill=tk.BOTH, expand=True)

        controls = ttk.Frame(outer)
        controls.pack(fill=tk.X)

        self.port_label = ttk.Label(controls)
        self.port_label.grid(row=0, column=0, sticky=tk.W)
        self.port_combo = ttk.Combobox(
            controls,
            textvariable=self.port_var,
            state="readonly",
            width=22,
        )
        self.port_combo.grid(row=0, column=1, sticky=tk.W, padx=(8, 12))

        self.refresh_button = ttk.Button(controls, command=self.refresh_ports)
        self.refresh_button.grid(
            row=0, column=2, sticky=tk.W, padx=(0, 12)
        )

        self.baud_label = ttk.Label(controls)
        self.baud_label.grid(row=0, column=3, sticky=tk.W)
        self.baud_combo = ttk.Combobox(
            controls,
            textvariable=self.baud_var,
            values=BAUD_RATES,
            width=12,
        )
        self.baud_combo.grid(row=0, column=4, sticky=tk.W, padx=(8, 12))

        self.connect_button = ttk.Button(
            controls, command=self.toggle_connection
        )
        self.connect_button.grid(row=0, column=5, sticky=tk.W)

        self.language_label = ttk.Label(controls)
        self.language_label.grid(row=0, column=6, sticky=tk.W, padx=(18, 8))
        self.language_combo = ttk.Combobox(
            controls,
            textvariable=self.language_var,
            values=list(LANGUAGE_OPTIONS.values()),
            state="readonly",
            width=10,
        )
        self.language_combo.grid(row=0, column=7, sticky=tk.W)
        self.language_combo.bind("<<ComboboxSelected>>", self._apply_language)
        controls.columnconfigure(8, weight=1)

        status = ttk.Frame(outer, padding=(0, 12, 0, 10))
        status.pack(fill=tk.X)
        ttk.Label(status, textvariable=self.status_var, style="Status.TLabel").pack(
            side=tk.LEFT
        )
        ttk.Label(status, textvariable=self.frames_var, style="Status.TLabel").pack(
            side=tk.LEFT, padx=(16, 0)
        )
        ttk.Label(status, textvariable=self.crc_var, style="Status.TLabel").pack(
            side=tk.LEFT, padx=(16, 0)
        )
        ttk.Label(status, textvariable=self.discard_var, style="Status.TLabel").pack(
            side=tk.LEFT, padx=(16, 0)
        )
        ttk.Label(status, textvariable=self.last_frame_var, style="Status.TLabel").pack(
            side=tk.RIGHT
        )

        table = ttk.Frame(outer, padding=(0, 10, 0, 0))
        table.pack(fill=tk.BOTH, expand=True)
        for column in range(5):
            label = ttk.Label(table, style="Header.TLabel")
            label.grid(
                row=0, column=column, sticky=tk.W, padx=(4, 8), pady=(0, 8)
            )
            self.header_labels.append(label)

        for index in range(16):
            row = index + 1
            tick_var = tk.StringVar(value="--")
            us_var = tk.StringVar(value="--")
            percent_var = tk.StringVar(value="--")
            self.channel_tick_vars.append(tick_var)
            self.channel_us_vars.append(us_var)
            self.channel_percent_vars.append(percent_var)

            ttk.Label(table, text=f"CH{index + 1:02d}", width=7).grid(
                row=row, column=0, sticky=tk.W, padx=(4, 8), pady=3
            )
            ttk.Label(table, textvariable=tick_var, width=10).grid(
                row=row, column=1, sticky=tk.W, padx=(4, 8), pady=3
            )
            ttk.Label(table, textvariable=us_var, width=14).grid(
                row=row, column=2, sticky=tk.W, padx=(4, 8), pady=3
            )
            ttk.Label(table, textvariable=percent_var, width=10).grid(
                row=row, column=3, sticky=tk.W, padx=(4, 8), pady=3
            )
            bar = ttk.Progressbar(
                table,
                style=f"Channel{index + 1:02d}.Horizontal.TProgressbar",
                maximum=100,
                value=0,
            )
            bar.grid(row=row, column=4, sticky=tk.EW, padx=(4, 8), pady=3)
            self.channel_bars.append(bar)

        table.columnconfigure(4, weight=1)

        self.footer_label = ttk.Label(
            outer,
            foreground="#555555",
        )
        self.footer_label.pack(anchor=tk.W, pady=(10, 0))

    def refresh_ports(self) -> None:
        if list_ports is None:
            self.port_combo.configure(values=[])
            self.port_var.set("")
            return

        ports = [port.device for port in list_ports.comports()]
        self.port_combo.configure(values=ports)
        if ports:
            if self.port_var.get() not in ports:
                self.port_var.set(ports[0])
            self._set_status("ports_found", count=len(ports))
        else:
            self.port_var.set("")
            self._set_status("no_ports")

    def toggle_connection(self) -> None:
        if self.connected:
            self.disconnect()
        else:
            self.connect()

    def connect(self) -> None:
        if serial is None:
            messagebox.showerror(
                self.tr("msg_pyserial_missing_title"), str(SERIAL_IMPORT_ERROR)
            )
            return

        port = self.port_var.get().strip()
        if not port:
            messagebox.showwarning(
                self.tr("msg_no_port_title"), self.tr("msg_no_port_body")
            )
            return

        try:
            baud = int(self.baud_var.get().strip())
        except ValueError:
            messagebox.showwarning(
                self.tr("msg_invalid_baud_title"), self.tr("msg_invalid_baud_body")
            )
            return

        try:
            self.serial_port = serial.Serial(
                port=port,
                baudrate=baud,
                bytesize=serial.EIGHTBITS,
                parity=serial.PARITY_NONE,
                stopbits=serial.STOPBITS_ONE,
                timeout=0.05,
            )
        except Exception as exc:
            messagebox.showerror(self.tr("msg_connection_failed_title"), str(exc))
            self._set_status("connection_failed", error=exc)
            return

        self.parser.reset()
        self.last_stats = self.parser.stats.copy()
        self.current_fps = 0.0
        self.fps_sample_time = time.monotonic()
        self.fps_sample_frames = 0
        self.last_frame_time = None
        self.stop_event.clear()
        self.reader_thread = threading.Thread(target=self._reader_loop, daemon=True)
        self.reader_thread.start()
        self.connected = True
        self._update_connection_button()
        self.port_combo.configure(state=tk.DISABLED)
        self.baud_combo.configure(state=tk.DISABLED)
        self._set_status("connected", port=port, baud=baud)
        self._update_stats()
        self._update_last_frame_label()

    def disconnect(self) -> None:
        self.stop_event.set()
        if self.serial_port is not None:
            try:
                self.serial_port.close()
            except Exception:
                pass
            self.serial_port = None

        self.connected = False
        self._update_connection_button()
        self.port_combo.configure(state="readonly")
        self.baud_combo.configure(state=tk.NORMAL)
        self._set_status("disconnected")

    def _reader_loop(self) -> None:
        while not self.stop_event.is_set():
            try:
                if self.serial_port is None:
                    break
                data = self.serial_port.read(256)
            except Exception as exc:
                self.events.put(("error", str(exc)))
                break

            if not data:
                continue

            frames = self.parser.feed(data)
            self.events.put(("stats", self.parser.stats.copy()))
            for frame in frames:
                if frame.channels is not None:
                    self.events.put(("channels", frame.channels))

    def _poll_events(self) -> None:
        try:
            while True:
                event_type, payload = self.events.get_nowait()
                if event_type == "channels":
                    self._show_channels(payload)  # type: ignore[arg-type]
                elif event_type == "stats":
                    self._update_stats(payload)  # type: ignore[arg-type]
                elif event_type == "error":
                    self._set_status("serial_error", error=payload)
                    self.disconnect()
        except queue.Empty:
            pass

        self.poll_after_id = self.root.after(POLL_INTERVAL_MS, self._poll_events)

    def _show_channels(self, channels: tuple[int, ...]) -> None:
        for index, ticks in enumerate(channels):
            percent = ticks_to_percent(ticks)
            self.channel_tick_vars[index].set(str(ticks))
            self.channel_us_vars[index].set(f"{ticks_to_us(ticks):.1f} us")
            self.channel_percent_vars[index].set(f"{percent:.1f}%")
            self.channel_bars[index].configure(value=percent)
        now = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        self.last_frame_time = now
        self._update_last_frame_label()

    def _update_stats(self, stats=None) -> None:
        if stats is None:
            stats = self.parser.stats
        self.last_stats = stats
        now = time.monotonic()
        elapsed = now - self.fps_sample_time
        if elapsed >= 1.0:
            frame_delta = stats.frames - self.fps_sample_frames
            self.current_fps = frame_delta / elapsed
            self.fps_sample_time = now
            self.fps_sample_frames = stats.frames
        self.frames_var.set(
            self.tr(
                "frames",
                frames=stats.frames,
                channel_frames=stats.channel_frames,
                fps=self.current_fps,
            )
        )
        self.crc_var.set(self.tr("crc_errors", crc_errors=stats.crc_errors))
        self.discard_var.set(
            self.tr(
                "discarded",
                discarded_bytes=stats.discarded_bytes,
                invalid_lengths=stats.invalid_lengths,
            )
        )

    def on_close(self) -> None:
        if self.poll_after_id is not None:
            try:
                self.root.after_cancel(self.poll_after_id)
            except Exception:
                pass
            self.poll_after_id = None
        self.disconnect()
        self.root.after(60, self.root.destroy)


def run_app(smoke_test: bool = False, demo_frame: bool = False) -> None:
    root = tk.Tk()
    app = ELRSCrsfApp(root)
    if demo_frame:
        span = 1811 - 172
        app._show_channels(tuple(172 + round(span * index / 15) for index in range(16)))
    if smoke_test:
        root.update_idletasks()
        root.update()
        time.sleep(0.05)
        app.on_close()
        root.update()
        return
    root.mainloop()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="ELRS CRSF channel parser GUI")
    parser.add_argument(
        "--smoke-test",
        action="store_true",
        help="start and close the GUI immediately for build verification",
    )
    parser.add_argument(
        "--demo-frame",
        action="store_true",
        help="show a synthetic channel frame for visual UI verification",
    )
    args = parser.parse_args(argv)
    run_app(smoke_test=args.smoke_test, demo_frame=args.demo_frame)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
