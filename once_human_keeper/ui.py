"""Tk user interface for Once Human AFK Keeper."""

import queue
import threading
import time
import tkinter as tk
from tkinter import messagebox, ttk

from . import bindings, engine, win32

APP_TITLE = win32.APP_TITLE
CYCLE_SECONDS = engine.CYCLE_SECONDS

BG = "#0f0f13"
PANEL = "#17171e"
PANEL2 = "#20202a"
PANEL3 = "#2a2a36"
BORDER = "#2e2e3a"
FG = "#f4f4f7"
MUTED = "#9a9aa8"
ACCENT = "#8b7bff"
ACCENT_DIM = "#2b2554"
ACCENT_HOVER = "#3a326e"
GREEN = "#43d17c"
GREEN_HOVER = "#5ce695"
RED = "#e5484d"
RED_HOVER = "#ff7a7e"
AMBER = "#f5b544"
LOG_BG = "#0b0b0f"
LOG_FG = "#c9c9d6"


class ActionToggle(tk.Button):
    def __init__(self, master, binding, variable, command):
        super().__init__(
            master,
            relief="flat",
            bd=0,
            highlightthickness=1,
            highlightbackground=BORDER,
            anchor="center",
            font=("Segoe UI", 10, "bold"),
            pady=8,
            cursor="hand2",
            activeforeground=FG,
        )
        self.binding = binding
        self.variable = variable
        self.on_change = command
        self.configure(command=self._toggle)
        self._refresh()

    def _toggle(self):
        self.variable.set(not self.variable.get())
        self._refresh()
        self.on_change()

    def _refresh(self):
        enabled = self.variable.get()
        self.configure(
            text=("\u25cf  " if enabled else "\u25cb  ") + self.binding.label(),
            bg=ACCENT_DIM if enabled else PANEL2,
            fg=FG if enabled else MUTED,
            activebackground=ACCENT_HOVER if enabled else PANEL3,
            highlightbackground=ACCENT if enabled else BORDER,
            disabledforeground=FG if enabled else MUTED,
        )


class BindingDialog(tk.Toplevel):
    def __init__(self, parent, slot_label, on_key, on_mouse, on_close):
        super().__init__(parent)
        self.on_key = on_key
        self.on_mouse = on_mouse
        self.on_close_callback = on_close
        self.title("Set input slot")
        self.configure(bg=BG)
        self.resizable(False, False)
        self.transient(parent)
        body = tk.Frame(self, bg=BG, padx=22, pady=18)
        body.pack(fill="both", expand=True)
        tk.Label(
            body,
            text="Set " + slot_label,
            bg=BG,
            fg=FG,
            font=("Segoe UI", 12, "bold"),
        ).pack(anchor="w")
        tk.Label(
            body,
            text="Press any key, or choose a mouse button. Press Esc to cancel.",
            bg=BG,
            fg=MUTED,
            font=("Segoe UI", 9),
        ).pack(anchor="w", pady=(4, 10))
        self.status = tk.Label(
            body, text="Waiting for a key...", bg=BG, fg=ACCENT, font=("Segoe UI", 10)
        )
        self.status.pack(anchor="w", pady=(0, 10))
        mouse_row = tk.Frame(body, bg=BG)
        mouse_row.pack(fill="x")
        for button, label in (
            ("left", "Left Click"),
            ("right", "Right Click"),
            ("middle", "Middle Click"),
        ):
            tk.Button(
                mouse_row,
                text=label,
                command=lambda value=button: self._choose_mouse(value),
                bg=PANEL2,
                fg=FG,
                activebackground=PANEL3,
                activeforeground=FG,
                relief="flat",
                bd=0,
                font=("Segoe UI", 9, "bold"),
                padx=10,
                pady=6,
                cursor="hand2",
                highlightthickness=0,
            ).pack(side="left", padx=(0, 6))
        self.bind("<KeyPress>", self._on_key)
        self.protocol("WM_DELETE_WINDOW", self._cancel)
        self.update_idletasks()
        px = parent.winfo_rootx()
        py = parent.winfo_rooty()
        pw = parent.winfo_width()
        ph = parent.winfo_height()
        width = 440
        height = 210
        self.geometry(
            "{}x{}+{}+{}".format(
                width,
                height,
                px + max(0, (pw - width) // 2),
                py + max(0, (ph - height) // 2),
            )
        )
        self.attributes("-topmost", True)
        self.lift()
        self.focus_force()
        self.grab_set()

    def _on_key(self, event):
        if event.keysym == "Escape":
            self._cancel()
            return
        parsed = bindings.key_from_tk_event(event)
        if not parsed:
            self.status.configure(
                text="Use a normal key: letters, digits, F-keys, arrows, etc."
            )
            return
        vk, name = parsed
        self.on_key(vk, name)
        self._close()

    def _choose_mouse(self, button):
        self.on_mouse(button)
        self._close()

    def _cancel(self):
        self._close()

    def _close(self):
        try:
            self.grab_release()
        except tk.TclError:
            pass
        self.on_close_callback()
        self.destroy()


class App:
    def __init__(self, selftest=False):
        self.selftest = selftest
        self.closed = False
        self.running = False
        self.capturing = False
        self.worker = None
        self.hotkey_manager = None
        self.active_config = None
        self.target_hwnd = None
        self.target_title = ""
        self.events = queue.Queue()
        self.panic_event = threading.Event()
        self.settings = bindings.load_settings(bindings.settings_path())

        self.root = tk.Tk()
        self.root.title(APP_TITLE)
        self.root.configure(bg=BG)
        self.root.resizable(True, True)

        self.action_vars = {
            slot: tk.BooleanVar(value=self.settings.bindings[slot].enabled)
            for slot in bindings.SLOT_ORDER
        }
        self.mode_var = tk.StringVar(value=self.settings.mode)
        self.gap_var = tk.StringVar(value=format_gap(self.settings.gap))
        self.jitter_var = tk.BooleanVar(value=self.settings.jitter)
        self.background_var = tk.BooleanVar(value=self.settings.background_enabled)
        self.method_var = tk.StringVar(value=self.settings.background_method)
        self.target_var = tk.StringVar(value="Once Human not found - press Find.")

        self._build_styles()
        self._build_ui()
        self._refresh_mode_ui()
        self._refresh_jitter_button()
        self._refresh_background_ui()
        self._set_controls_enabled(True)
        self._update_pacing()
        self.gap_var.trace_add("write", lambda *_args: self._update_pacing())

        win32.enable_dark_titlebar(self.root.winfo_id())
        self.root.update_idletasks()
        width = max(560, min(700, self.root.winfo_reqwidth()))
        height = max(720, min(980, self.root.winfo_reqheight()))
        screen_height = self.root.winfo_screenheight()
        height = min(height, max(620, screen_height - 90))
        self.root.geometry("{}x{}".format(width, height))
        self.root.minsize(540, 660)

        if selftest:
            self.root.withdraw()
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self._append_log("Ready. Looking for the Once Human window...")
        self.root.after(150, self._initial_find)
        self.root.after(80, self._tick)

    def _build_styles(self):
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure(
            "Keeper.Horizontal.TProgressbar",
            troughcolor=PANEL2,
            background=ACCENT,
            bordercolor=PANEL2,
            lightcolor=ACCENT,
            darkcolor=ACCENT,
            borderwidth=0,
            thickness=5,
        )

    def _build_ui(self):
        body = tk.Frame(self.root, bg=BG, padx=18, pady=12)
        body.pack(fill="both", expand=True)

        tk.Label(body, text=APP_TITLE, bg=BG, fg=FG, font=("Segoe UI", 15, "bold")).pack(
            anchor="w"
        )
        tk.Label(
            body,
            text="Repeats your chosen input for Once Human, focused or in the background.",
            bg=BG,
            fg=MUTED,
            font=("Segoe UI", 9),
        ).pack(anchor="w", pady=(2, 0))

        self._section_label(body, "ACTIONS", (10, 5))
        grid = tk.Frame(body, bg=BG)
        grid.pack(fill="x")
        grid.columnconfigure(0, weight=1, uniform="actions")
        grid.columnconfigure(1, weight=1, uniform="actions")
        self.action_buttons = {}
        self.set_key_buttons = {}
        for index, slot in enumerate(bindings.SLOT_ORDER):
            binding = self.settings.bindings[slot]
            cell = tk.Frame(grid, bg=BG)
            cell.grid(row=index // 2, column=index % 2, sticky="nsew", padx=3, pady=3)
            cell.columnconfigure(0, weight=1)
            toggle = ActionToggle(
                cell, binding, self.action_vars[slot], lambda s=slot: self._on_action_change(s)
            )
            toggle.grid(row=0, column=0, sticky="nsew")
            self.action_buttons[slot] = toggle
            set_button = tk.Button(
                cell,
                text="Set",
                command=lambda s=slot: self._open_binding_dialog(s),
                bg=PANEL2,
                fg=MUTED,
                activebackground=PANEL3,
                activeforeground=FG,
                relief="flat",
                bd=0,
                font=("Segoe UI", 8, "bold"),
                padx=7,
                pady=8,
                cursor="hand2",
                highlightthickness=0,
            )
            set_button.grid(row=0, column=1, sticky="ns", padx=(3, 0))
            self.set_key_buttons[slot] = set_button
        tk.Label(
            body,
            text="All four slots can be set to any key or mouse button. Silent background mode sends keys only.",
            bg=BG,
            fg=MUTED,
            font=("Segoe UI", 8),
            anchor="w",
            wraplength=500,
            justify="left",
        ).pack(fill="x", pady=(4, 0))

        self._section_label(body, "TIMING", (10, 5))
        mode_row = tk.Frame(body, bg=BG)
        mode_row.pack(fill="x")
        self.mode_buttons = {}
        for value, label in (("cycle", "Spread over 60s"), ("gap", "Fixed gap")):
            button = tk.Radiobutton(
                mode_row,
                text=label,
                variable=self.mode_var,
                value=value,
                indicatoron=0,
                command=self._on_mode_change,
                relief="flat",
                bd=0,
                highlightthickness=0,
                font=("Segoe UI", 9, "bold"),
                padx=10,
                pady=6,
                cursor="hand2",
                activeforeground=FG,
                selectcolor=ACCENT_DIM,
            )
            button.pack(side="left", fill="x", expand=True, padx=(0, 6) if value == "cycle" else 0)
            self.mode_buttons[value] = button

        pace_row = tk.Frame(body, bg=BG)
        pace_row.pack(fill="x", pady=(7, 0))
        self.gap_label = tk.Label(pace_row, text="Gap", bg=BG, fg=MUTED, font=("Segoe UI", 9))
        self.gap_label.pack(side="left")
        self.gap_spin = tk.Spinbox(
            pace_row,
            from_=5,
            to=60,
            increment=5,
            width=5,
            textvariable=self.gap_var,
            bg=PANEL2,
            fg=FG,
            insertbackground=FG,
            disabledbackground=PANEL,
            disabledforeground=MUTED,
            buttonbackground=PANEL3,
            relief="flat",
            bd=0,
            highlightthickness=1,
            highlightbackground=BORDER,
            highlightcolor=ACCENT,
            justify="center",
            font=("Segoe UI", 9),
        )
        self.gap_spin.pack(side="left", padx=(8, 5))
        self.gap_unit = tk.Label(pace_row, text="sec", bg=BG, fg=MUTED, font=("Segoe UI", 9))
        self.gap_unit.pack(side="left")
        self.jitter_btn = tk.Button(
            pace_row,
            text="Jitter: ON",
            command=self._toggle_jitter,
            bg=PANEL2,
            fg=MUTED,
            activebackground=PANEL3,
            activeforeground=FG,
            relief="flat",
            bd=0,
            font=("Segoe UI", 9, "bold"),
            padx=10,
            pady=5,
            cursor="hand2",
            highlightthickness=0,
        )
        self.jitter_btn.pack(side="right")

        self.pacing_label = tk.Label(
            body,
            text="",
            bg=BG,
            fg=MUTED,
            font=("Segoe UI", 9),
            anchor="w",
            justify="left",
            wraplength=500,
        )
        self.pacing_label.pack(fill="x", pady=(6, 0))

        self._section_label(body, "BACKGROUND", (10, 5))
        background_row = tk.Frame(body, bg=BG)
        background_row.pack(fill="x")
        self.background_btn = tk.Button(
            background_row,
            text="Background: ON",
            command=self._toggle_background,
            bg=PANEL2,
            fg=MUTED,
            activebackground=PANEL3,
            activeforeground=FG,
            relief="flat",
            bd=0,
            font=("Segoe UI", 9, "bold"),
            padx=10,
            pady=5,
            cursor="hand2",
            highlightthickness=0,
        )
        self.background_btn.pack(side="left")
        self.method_buttons = {}
        for method, label in (
            ("silent", "Silent (no focus)"),
            ("focus_flash", "Focus flash (reliable)"),
        ):
            button = tk.Radiobutton(
                background_row,
                text=label,
                variable=self.method_var,
                value=method,
                indicatoron=0,
                command=self._on_method_change,
                relief="flat",
                bd=0,
                highlightthickness=0,
                font=("Segoe UI", 8, "bold"),
                padx=8,
                pady=5,
                cursor="hand2",
                activeforeground=FG,
                selectcolor=ACCENT_DIM,
            )
            button.pack(side="left", padx=(8 if method == "silent" else 4, 0))
            self.method_buttons[method] = button
        self.background_hint = tk.Label(
            body,
            text="",
            bg=BG,
            fg=MUTED,
            font=("Segoe UI", 8),
            anchor="w",
            justify="left",
            wraplength=500,
        )
        self.background_hint.pack(fill="x", pady=(4, 0))

        self._section_label(body, "ONCE HUMAN WINDOW", (10, 3))
        self.target_label = tk.Label(
            body,
            textvariable=self.target_var,
            bg=BG,
            fg=MUTED,
            font=("Segoe UI", 10, "bold"),
            anchor="w",
            justify="left",
            wraplength=500,
        )
        self.target_label.pack(fill="x")
        target_row = tk.Frame(body, bg=BG)
        target_row.pack(fill="x", pady=(5, 0))
        self.find_btn = tk.Button(
            target_row,
            text="Find Once Human",
            command=self._find_game,
            bg=ACCENT_DIM,
            fg=FG,
            activebackground=ACCENT_HOVER,
            activeforeground=FG,
            relief="flat",
            bd=0,
            font=("Segoe UI", 9, "bold"),
            padx=12,
            pady=6,
            cursor="hand2",
            highlightthickness=0,
        )
        self.find_btn.pack(side="left")
        tk.Label(
            target_row,
            text="Only the ONCE_HUMAN window is accepted.",
            bg=BG,
            fg=MUTED,
            font=("Segoe UI", 8),
        ).pack(side="left", padx=(10, 0))

        self.start_btn = tk.Button(
            body,
            text="Start (F8)",
            command=lambda: self.start(notify=True),
            bg=GREEN,
            fg="#06210f",
            activebackground=GREEN_HOVER,
            activeforeground="#06210f",
            relief="flat",
            bd=0,
            font=("Segoe UI", 13, "bold"),
            pady=9,
            cursor="hand2",
            highlightthickness=0,
        )
        self.start_btn.pack(fill="x", pady=(12, 6))

        control_row = tk.Frame(body, bg=BG)
        control_row.pack(fill="x")
        self.test_btn = self._secondary_button(control_row, "Test selected (3s)", self._test)
        self.test_btn.pack(side="left")
        tk.Label(
            control_row,
            text="Ctrl+Alt+F9 stop",
            bg=BG,
            fg=MUTED,
            font=("Segoe UI", 8),
        ).pack(side="right")

        card = tk.Frame(
            body,
            bg=PANEL,
            highlightthickness=1,
            highlightbackground=BORDER,
            padx=12,
            pady=8,
        )
        card.pack(fill="x", pady=(10, 0))
        top = tk.Frame(card, bg=PANEL)
        top.pack(fill="x")
        self.state_dot = tk.Label(top, text="\u25cf", bg=PANEL, fg=MUTED, font=("Segoe UI", 12))
        self.state_dot.pack(side="left")
        self.state_label = tk.Label(top, text="IDLE", bg=PANEL, fg=FG, font=("Segoe UI", 10, "bold"))
        self.state_label.pack(side="left", padx=(6, 0))
        self.summary_label = tk.Label(top, text="", bg=PANEL, fg=MUTED, font=("Segoe UI", 8))
        self.summary_label.pack(side="right")
        self.detail_label = tk.Label(
            card,
            text="Once Human is detected automatically. Choose inputs, then press Start or F8.",
            bg=PANEL,
            fg=MUTED,
            font=("Segoe UI", 9),
            anchor="w",
            justify="left",
            wraplength=500,
        )
        self.detail_label.pack(fill="x", pady=(2, 6))
        self.progress = ttk.Progressbar(
            card,
            style="Keeper.Horizontal.TProgressbar",
            mode="determinate",
            maximum=100.0,
            value=0.0,
        )
        self.progress.pack(fill="x")

        self._section_label(body, "ACTIVITY", (10, 5))
        log_wrap = tk.Frame(body, bg=BORDER, padx=1, pady=1)
        log_wrap.pack(fill="both", expand=True)
        self.log_text = tk.Text(
            log_wrap,
            height=4,
            bg=LOG_BG,
            fg=LOG_FG,
            insertbackground=FG,
            font=("Consolas", 8),
            bd=0,
            padx=8,
            pady=6,
            wrap="word",
            state="disabled",
        )
        self.log_text.pack(fill="both", expand=True)

        tk.Label(
            body,
            text=(
                "Hotkeys: Ctrl+Alt+F8 toggle  \u00b7  Ctrl+Alt+F9 stop  \u00b7  "
                "Ctrl+Alt+F10 show  \u00b7  Ctrl+Alt+Shift+F12 exit\n"
                "Only ONCE_HUMAN is targeted. Silent mode never changes focus but may be "
                "ignored by the game; focus flash works but interrupts.\n"
                "Once Human runs elevated, so accept the UAC prompt when the app starts."
            ),
            bg=BG,
            fg="#6f6f7d",
            font=("Segoe UI", 8),
            wraplength=520,
            justify="left",
            anchor="w",
        ).pack(fill="x", pady=(6, 0))

    def _section_label(self, parent, text, pady):
        label = tk.Label(parent, text=text, bg=BG, fg=MUTED, font=("Segoe UI", 8, "bold"))
        label.pack(anchor="w", pady=pady)
        return label

    def _secondary_button(self, parent, text, command):
        return tk.Button(
            parent,
            text=text,
            command=command,
            bg=PANEL2,
            fg=FG,
            activebackground=PANEL3,
            activeforeground=FG,
            relief="flat",
            bd=0,
            font=("Segoe UI", 9, "bold"),
            padx=12,
            pady=6,
            cursor="hand2",
            highlightthickness=0,
        )

    def _enabled_bindings(self):
        return [
            self.settings.bindings[slot]
            for slot in bindings.SLOT_ORDER
            if self.action_vars[slot].get()
        ]

    def _parse_gap(self):
        try:
            value = float(self.gap_var.get())
        except (TypeError, ValueError):
            return None
        if 5.0 <= value <= 60.0:
            return float(value)
        return None

    def _refresh_mode_ui(self):
        for value, button in self.mode_buttons.items():
            selected = self.mode_var.get() == value
            button.configure(
                bg=ACCENT_DIM if selected else PANEL2,
                selectcolor=ACCENT_DIM if selected else PANEL2,
                fg=FG if selected else MUTED,
                activebackground=ACCENT_HOVER if selected else PANEL3,
            )
        self._refresh_gap_state()
        self._update_pacing()

    def _refresh_gap_state(self):
        cycle_mode = self.mode_var.get() == "cycle"
        self.gap_spin.configure(state="disabled" if cycle_mode or self.running else "normal")
        color = MUTED if cycle_mode else FG
        self.gap_label.configure(fg=color)
        self.gap_unit.configure(fg=color)

    def _refresh_jitter_button(self):
        enabled = self.jitter_var.get()
        self.jitter_btn.configure(
            text="Jitter: " + ("ON" if enabled else "OFF"),
            bg=ACCENT_DIM if enabled else PANEL2,
            fg=FG if enabled else MUTED,
        )

    def _toggle_jitter(self):
        if self.running:
            return
        self.jitter_var.set(not self.jitter_var.get())
        self._refresh_jitter_button()
        self._update_pacing()

    def _refresh_background_ui(self):
        enabled = self.background_var.get()
        self.background_btn.configure(
            text="Background: " + ("ON" if enabled else "OFF"),
            bg=ACCENT_DIM if enabled else PANEL2,
            fg=FG if enabled else MUTED,
        )
        for method, button in self.method_buttons.items():
            selected = self.method_var.get() == method
            button.configure(
                state="normal" if enabled and not self.running else "disabled",
                bg=ACCENT_DIM if selected else PANEL2,
                selectcolor=ACCENT_DIM if selected else PANEL2,
                fg=FG if selected else MUTED,
                activebackground=ACCENT_HOVER if selected else PANEL3,
                disabledforeground=FG if selected else MUTED,
            )
        if not enabled:
            hint = "Sends only while Once Human is focused."
        elif self.method_var.get() == "focus_flash":
            hint = (
                "Reliably sends real input, but briefly brings Once Human fullscreen "
                "and interrupts other work. Waits for a typing pause first."
            )
        else:
            hint = (
                "Posts keys to Once Human without changing focus. Your other apps and "
                "typing are untouched, but Once Human may ignore these messages."
            )
        self.background_hint.configure(text=hint)

    def _toggle_background(self):
        if self.running:
            return
        self.background_var.set(not self.background_var.get())
        self._refresh_background_ui()
        self._update_pacing()

    def _on_method_change(self):
        self._refresh_background_ui()
        self._update_pacing()

    def _on_mode_change(self):
        self._refresh_mode_ui()

    def _on_action_change(self, slot):
        self.settings.bindings[slot].enabled = self.action_vars[slot].get()
        self._update_pacing()

    def _open_binding_dialog(self, slot):
        if self.running or self.capturing:
            return
        binding = self.settings.bindings[slot]
        self.capturing = True

        def apply():
            self._refresh_binding_labels()
            self._append_log("Set {} to {}.".format(slot, binding.label()))
            self._save_settings()

        def on_key(vk, name):
            binding.kind = "key"
            binding.vk = vk
            binding.name = name
            apply()

        def on_mouse(button):
            binding.kind = "mouse"
            binding.button = button
            apply()

        def closed():
            self.capturing = False

        label = "Slot " + slot[-1] + " (" + binding.label() + ")"
        try:
            BindingDialog(self.root, label, on_key, on_mouse, closed)
        except Exception:
            self.capturing = False
            raise

    def _refresh_binding_labels(self):
        for slot, button in self.action_buttons.items():
            button.binding = self.settings.bindings[slot]
            button._refresh()

    def _update_pacing(self):
        if not hasattr(self, "pacing_label"):
            return
        enabled = self._enabled_bindings()
        count = len(enabled)
        if self.mode_var.get() == "cycle":
            if count == 0:
                self.pacing_label.configure(text="No inputs selected.")
            else:
                step = CYCLE_SECONDS / count
                self.pacing_label.configure(
                    text="{} input{} over 60s: one every {:g}s.".format(
                        count, "" if count == 1 else "s", step
                    )
                )
        else:
            gap = self._parse_gap()
            if gap is None:
                self.pacing_label.configure(text="Enter a gap between 5 and 60 seconds.")
            else:
                self.pacing_label.configure(
                    text="One selected input every {:g}s.".format(gap)
                )

    def _set_detail(self, text):
        self.detail_label.configure(text=text)

    def _append_log(self, text):
        stamp = time.strftime("%H:%M:%S")
        self.log_text.configure(state="normal")
        self.log_text.insert("end", "{}  {}\n".format(stamp, text))
        try:
            line_count = int(self.log_text.index("end-1c").split(".")[0])
            if line_count > 200:
                self.log_text.delete("1.0", "2.0")
        except (ValueError, tk.TclError):
            pass
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def _set_controls_enabled(self, enabled):
        state = "normal" if enabled else "disabled"
        cursor = "hand2" if enabled else "arrow"
        for button in self.action_buttons.values():
            button.configure(state=state, cursor=cursor, disabledforeground=button.cget("fg"))
        for button in self.set_key_buttons.values():
            button.configure(state=state, cursor=cursor)
        for button in self.mode_buttons.values():
            button.configure(state=state, cursor=cursor)
        for button in self.method_buttons.values():
            button.configure(state=state, cursor=cursor)
        self.jitter_btn.configure(
            state=state, cursor=cursor, disabledforeground=self.jitter_btn.cget("fg")
        )
        self.background_btn.configure(
            state=state, cursor=cursor, disabledforeground=self.background_btn.cget("fg")
        )
        self.find_btn.configure(state=state, cursor=cursor)
        self.test_btn.configure(state=state, cursor=cursor)
        self._refresh_gap_state()
        self._refresh_background_ui()

    def set_target(self, hwnd, title):
        if not win32.is_once_human_window(hwnd):
            self._append_log("Refused a window that is not Once Human.")
            return False
        self.target_hwnd = int(hwnd)
        self.target_title = title or win32.window_title(hwnd) or "ONCE_HUMAN"
        self.target_var.set(self.target_title)
        self.target_label.configure(fg=FG)
        self._append_log("Window set: " + self.target_title)
        return True

    def _clear_target(self):
        self.target_hwnd = None
        self.target_title = ""
        self.target_var.set("Once Human not found - press Find.")
        self.target_label.configure(fg=MUTED)

    def _initial_find(self):
        if self.closed or self.running:
            return
        if not self._find_game(log=True):
            self._set_detail("Once Human not found. Start the game, then press Find Once Human.")

    def _find_game(self, log=True):
        if self.closed or self.running:
            return False
        found = win32.find_once_human_window()
        if found:
            hwnd, title = found
            if hwnd != self.target_hwnd:
                if not self.set_target(hwnd, title):
                    if log:
                        self._append_log("Once Human window could not be verified.")
                    return False
                if log:
                    self._append_log("Once Human found: " + title)
            else:
                self.target_var.set(self.target_title)
                self.target_label.configure(fg=FG)
                if log:
                    self._append_log("Once Human window already selected.")
            self._set_detail(
                'Watching "{}". Press Start or F8 while Once Human is running.'.format(
                    self.target_title
                )
            )
            return True
        if log:
            self._append_log("Once Human not found. Start the game, then press Find Once Human.")
            self._set_detail("Once Human not found. Start the game, then press Find.")
        return False

    def handle_hotkey(self, action):
        if action == "show":
            self.show_window()
            return
        if action == "stop":
            if self.running or self.panic_event.is_set():
                self.stop(log=True, reason="Stopped by hotkey.")
            self.panic_event.clear()
            return
        if action == "toggle":
            if self.capturing:
                return
            if self.running:
                self.stop()
            else:
                self.start(notify=False)

    def show_window(self):
        try:
            self.root.deiconify()
            self.root.lift()
            self.root.attributes("-topmost", True)
            self.root.after(1200, lambda: self.root.attributes("-topmost", False))
            self.root.focus_force()
        except tk.TclError:
            pass

    def _test(self):
        if self.running or self.capturing:
            return
        enabled = self._enabled_bindings()
        if not enabled:
            self._set_detail("Turn on at least one input first.")
            return
        first = enabled[0]
        self.test_btn.configure(state="disabled")

        def finish():
            if not self.running and not self.closed:
                self.test_btn.configure(state="normal")

        def tick(counter):
            if self.closed or self.running:
                finish()
                return
            if counter > 0:
                self._set_detail("Test: sending input in {}s.".format(counter))
                self.root.after(1000, tick, counter - 1)
                return

            target = self.target_hwnd
            if not target or not win32.is_once_human_window(target):
                self._clear_target()
                if not self._find_game(log=False):
                    self._append_log("Test cancelled - Once Human was not found.")
                    self._set_detail("Test cancelled. Open Once Human, then try again.")
                    finish()
                    return
                target = self.target_hwnd

            foreground = win32.get_foreground()
            focused = bool(foreground and int(foreground) == int(target))
            background = self.background_var.get()
            method = self.method_var.get()
            keys = [item for item in enabled if item.kind == "key"]
            action = first
            if focused and win32.foreground_send_allowed(target):
                ok = win32.perform_foreground(action)
                delivery = "foreground"
                detail = "Test sent {}.".format(action.label())
            elif background and keys:
                action = keys[0]
                if method == "silent":
                    ok = win32.perform_background_post(target, action)
                    delivery = "silent"
                    detail = "Test posted {} silently to the background game.".format(
                        action.label()
                    )
                else:
                    result = win32.focus_flash_send(target, action)
                    ok = result.sent
                    delivery = "focus_flash"
                    restore = "focus restored" if result.restored else "focus NOT restored"
                    detail = "Test sent {} via focus flash ({}, {} ms).".format(
                        action.label(), restore, result.total_ms
                    )
            elif background and not keys:
                ok = False
                delivery = "none"
                detail = (
                    "Silent background mode needs a key slot. Enable a key; mouse slots "
                    "are sent only while the game is focused."
                )
            else:
                ok = False
                delivery = "none"
                detail = "Test cancelled. Focus Once Human or enable Background."

            if ok:
                self._append_log(detail)
                self._set_detail(detail)
            elif delivery == "none":
                self._append_log(detail)
                self._set_detail(detail)
            else:
                message = "Test failed to deliver {}.".format(action.label())
                self._append_log(message)
                self._set_detail(message)
            finish()

        tick(3)

    def _save_settings(self):
        settings = bindings.Settings(
            bindings={slot: self.settings.bindings[slot] for slot in bindings.SLOT_ORDER},
            mode=self.mode_var.get(),
            gap=self._parse_gap() or 20.0,
            jitter=bool(self.jitter_var.get()),
            background_enabled=bool(self.background_var.get()),
            background_method=self.method_var.get(),
        )
        for slot in bindings.SLOT_ORDER:
            settings.bindings[slot].enabled = bool(self.action_vars[slot].get())
        try:
            bindings.save_settings(bindings.settings_path(), settings)
        except OSError:
            pass

    def _start_error(self, message, notify, title=APP_TITLE):
        if notify:
            messagebox.showinfo(title, message, parent=self.root)
            return
        first_line = message.splitlines()[0]
        self._append_log(first_line)
        self._set_detail(first_line)
        try:
            self.root.bell()
        except tk.TclError:
            pass

    def start(self, notify=True):
        if self.running or self.capturing:
            return
        enabled = self._enabled_bindings()
        if not enabled:
            self._start_error("Turn on at least one input first.", notify)
            return
        background = bool(self.background_var.get())
        method = self.method_var.get()
        if background and method == "silent" and not any(
            item.kind == "key" for item in enabled
        ):
            self._start_error(
                "Silent mode sends keys only. Set a slot to a key or choose Focus flash.",
                notify,
            )
            return
        if not self.target_hwnd or not win32.is_once_human_window(self.target_hwnd):
            self._clear_target()
            if not self._find_game(log=False):
                self._start_error(
                    "Once Human is not running. Start the game, then press Start again.",
                    notify,
                    title="Once Human not found",
                )
                return
        if self.mode_var.get() == "gap" and self._parse_gap() is None:
            self._start_error("Enter a gap between 5 and 60 seconds.", notify)
            return
        if win32.target_needs_admin(self.target_hwnd):
            self._start_error(
                "Once Human runs elevated, and Windows blocks simulated input from a non-elevated app. Relaunch this app and accept the administrator prompt.",
                notify,
                title="Administrator rights required",
            )
            return

        gap = self._parse_gap()
        if gap is None:
            gap = 20.0
        self.panic_event.clear()
        self.active_config = {
            "bindings": [
                self.settings.bindings[slot] for slot in bindings.SLOT_ORDER
            ],
            "mode": self.mode_var.get(),
            "gap": gap,
            "jitter": bool(self.jitter_var.get()),
            "background_enabled": background,
            "background_method": method,
            "target_hwnd": self.target_hwnd,
            "target_title": self.target_title,
        }
        self.worker = engine.AutoWorker(
            lambda: self.active_config,
            self.events,
            self.panic_event,
            idle_gate_ms=600,
        )
        self.worker.start()
        self.running = True
        self._set_controls_enabled(False)
        self.start_btn.configure(
            text="Stop (F8)",
            bg=RED,
            fg="#ffffff",
            activebackground=RED_HOVER,
            activeforeground="#ffffff",
        )
        self.state_dot.configure(fg=GREEN)
        self.state_label.configure(text="RUNNING")
        effective = (
            [item for item in enabled if item.kind == "key"]
            if background and method == "silent"
            else enabled
        )
        count = len(effective)
        if self.active_config["mode"] == "cycle":
            pace = "{:g}s step".format(CYCLE_SECONDS / max(1, count))
        else:
            pace = "{:g}s gap".format(gap)
        delivery = (
            "focus flash"
            if background and method == "focus_flash"
            else ("silent (no focus)" if background else "foreground only")
        )
        self.summary_label.configure(
            text="{} input{} \u00b7 {} \u00b7 {}".format(
                count, "" if count == 1 else "s", pace, delivery
            )
        )
        if background and method == "focus_flash":
            self._set_detail(
                "Running. Focus flash briefly brings Once Human fullscreen, sends the enabled inputs, then returns you. This interrupts other work."
            )
        elif background:
            self._set_detail(
                "Running. Silent mode posts keys without changing focus. Your work is untouched, but Once Human may ignore these messages."
            )
        else:
            self._set_detail("Running. Sends input only while Once Human is focused.")
        self._append_log(
            "Started: {} input(s), {}, {}.".format(
                count,
                "60s cycle" if self.active_config["mode"] == "cycle" else "{:g}s gap".format(gap),
                delivery,
            )
        )

    def stop(self, log=True, reason=None):
        was_running = self.running
        self.running = False
        self.panic_event.clear()
        worker = self.worker
        self.worker = None
        if worker is not None:
            worker.stop()
        if not was_running:
            return
        self._set_controls_enabled(True)
        self.start_btn.configure(
            text="Start (F8)",
            bg=GREEN,
            fg="#06210f",
            activebackground=GREEN_HOVER,
            activeforeground="#06210f",
        )
        self.state_dot.configure(fg=MUTED)
        self.state_label.configure(text="IDLE")
        self.summary_label.configure(text="")
        self.progress.configure(value=0.0)
        self._set_detail(reason or "Stopped. Press Start or F8 when Once Human is running.")
        if log:
            self._append_log(reason or "Stopped.")

    def _refresh_status(self):
        if not self.running or self.worker is None:
            return
        state = self.worker.snapshot()
        phase = state.get("phase")
        if phase == "holding":
            reason = state.get("reason") or "waiting"
            self.state_dot.configure(fg=AMBER)
            self.state_label.configure(text="PAUSED")
            if reason == "Once Human was closed":
                self._set_detail(
                    "Paused - Once Human was closed. Press Stop, restart the game, then press Find."
                )
            elif reason == "Once Human is not focused":
                self._set_detail(
                    "Paused - Once Human is not focused. Focus it, or enable Background mode."
                )
            else:
                self._set_detail("Paused - {}.".format(reason))
            self.progress.configure(value=0.0)
            return
        if phase == "waiting_idle":
            self.state_dot.configure(fg=AMBER)
            self.state_label.configure(text="RUNNING")
            self._set_detail(
                "Waiting for a pause in your typing before briefly focusing Once Human..."
            )
            self.progress.configure(value=0.0)
            return
        if phase == "waiting" and state.get("next_action"):
            label = state["next_action"]
            remaining = max(0.0, float(state.get("due", 0.0)) - time.monotonic())
            span = max(0.001, float(state.get("gap", 0.0) or 0.001))
            delivery = state.get("delivery") or ""
            suffix = {
                "foreground": "foreground",
                "focus_flash": "focus flash",
                "silent": "silent (no focus)",
                "hold": "waits for focus",
                "closed": "window closed",
            }.get(delivery, "")
            self.state_dot.configure(fg=GREEN)
            self.state_label.configure(text="RUNNING")
            self._set_detail(
                "Next: {} - {:.1f}s{}".format(
                    label, remaining, " \u00b7 " + suffix if suffix else ""
                )
            )
            self.progress.configure(maximum=span, value=max(0.0, min(span, span - remaining)))
            return
        if phase == "sending":
            self.state_dot.configure(fg=GREEN)
            self.state_label.configure(text="RUNNING")
            delivery = state.get("delivery")
            if delivery == "focus_flash":
                self._set_detail("Sending {} via focus flash...".format(state.get("last_action")))
            elif delivery == "silent":
                self._set_detail("Posting {} silently...".format(state.get("last_action")))
            else:
                self._set_detail("Sending {}...".format(state.get("last_action")))
            return
        self._set_detail("Starting...")

    def _tick(self):
        if self.closed:
            return
        while True:
            try:
                kind, payload = self.events.get_nowait()
            except queue.Empty:
                break
            if kind == "log":
                self._append_log(payload)
            elif kind == "hotkey":
                self.handle_hotkey(payload)
        self._refresh_status()
        if not self.closed:
            self.root.after(80, self._tick)

    def close(self):
        if self.closed:
            return
        if self.running:
            self.stop(log=False)
        self.closed = True
        if self.hotkey_manager is not None:
            self.hotkey_manager.stop()
        if not self.selftest:
            self._save_settings()
        try:
            self.root.destroy()
        except tk.TclError:
            pass


def format_gap(value):
    number = float(value)
    if number == int(number):
        return str(int(number))
    return "{:g}".format(number)
