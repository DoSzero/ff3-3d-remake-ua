#!/usr/bin/env python3
"""Simple graphical installer for the FF3 Ukrainian localization."""

from __future__ import annotations

import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import installer


class App(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Final Fantasy III (3D Remake) — українська локалізація")
        self.geometry("700x470")
        self.minsize(650, 440)
        self.path_var = tk.StringVar()
        self.status_var = tk.StringVar(value="Готово до встановлення")
        self._build()
        self.after(100, self._detect)

    def _build(self) -> None:
        frame = ttk.Frame(self, padding=22)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Final Fantasy III (3D Remake) — українізатор", font=("Segoe UI", 19, "bold")).pack(anchor="w")
        ttk.Label(frame, text="Версія 0.2.0-alpha", font=("Segoe UI", 10)).pack(anchor="w", pady=(0, 16))

        instructions = (
            "Перед встановленням:\n"
            "1. У Steam виберіть мову гри Français (французька).\n"
            "2. Дочекайтеся завершення оновлення.\n"
            "3. Закрийте гру та лаунчер.\n\n"
            "Установник створить резервну копію. Оновлення або перевірка файлів Steam може "
            "видалити переклад — тоді просто запустіть установник повторно."
        )
        ttk.Label(frame, text=instructions, wraplength=640, justify="left").pack(anchor="w", fill="x")

        ttk.Label(frame, text="Папка гри:", font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(18, 5))
        path_row = ttk.Frame(frame)
        path_row.pack(fill="x")
        ttk.Entry(path_row, textvariable=self.path_var).pack(side="left", fill="x", expand=True)
        ttk.Button(path_row, text="Огляд…", command=self._browse).pack(side="left", padx=(8, 0))

        buttons = ttk.Frame(frame)
        buttons.pack(fill="x", pady=22)
        self.install_button = ttk.Button(buttons, text="ВСТАНОВИТИ", command=lambda: self._run("install"))
        self.install_button.pack(side="left", ipadx=18, ipady=8)
        self.remove_button = ttk.Button(buttons, text="ВИДАЛИТИ", command=lambda: self._run("uninstall"))
        self.remove_button.pack(side="left", padx=12, ipadx=18, ipady=8)
        ttk.Button(buttons, text="Закрити", command=self.destroy).pack(side="right", ipadx=12, ipady=8)

        ttk.Separator(frame).pack(fill="x", pady=(2, 12))
        ttk.Label(frame, textvariable=self.status_var, wraplength=640, justify="left").pack(anchor="w")
        self.progress = ttk.Progressbar(frame, mode="indeterminate")
        self.progress.pack(fill="x", pady=(10, 0))

    def _detect(self) -> None:
        try:
            game = next(
                path for path in installer.candidates()
                if (path / "FF3_Win32.exe").is_file() and (path / "files").is_dir()
            )
            self.path_var.set(str(game))
            self.status_var.set("Гру знайдено автоматично. Натисніть «ВСТАНОВИТИ».")
        except Exception:
            self.status_var.set("Гру не знайдено автоматично. Виберіть папку Final Fantasy III (3D Remake).")

    def _browse(self) -> None:
        selected = filedialog.askdirectory(title="Виберіть папку Final Fantasy III (3D Remake)")
        if selected:
            self.path_var.set(selected)

    def _set_busy(self, busy: bool) -> None:
        state = "disabled" if busy else "normal"
        self.install_button.configure(state=state)
        self.remove_button.configure(state=state)
        self.progress.start(12) if busy else self.progress.stop()

    def _run(self, action: str) -> None:
        try:
            game = installer.find_game(self.path_var.get().strip())
        except Exception as exc:
            messagebox.showerror("Помилка", str(exc))
            return
        self._set_busy(True)
        self.status_var.set("Встановлення…" if action == "install" else "Відновлення оригінальних файлів…")

        def worker() -> None:
            try:
                installer.install(game) if action == "install" else installer.uninstall(game)
                message = "Українізатор успішно встановлено." if action == "install" else "Оригінальні файли успішно відновлено."
                self.after(0, lambda: self._done(message, None))
            except Exception as exc:
                self.after(0, lambda: self._done("", exc))
        threading.Thread(target=worker, daemon=True).start()

    def _done(self, message: str, error: Exception | None) -> None:
        self._set_busy(False)
        if error:
            text = str(error)
            if "Unsupported source file" in text or "French" in text:
                text += "\n\nУ Steam виберіть мову Français, дочекайтеся оновлення та повторіть спробу."
            self.status_var.set("Помилка встановлення")
            messagebox.showerror("Помилка", text)
        else:
            self.status_var.set(message)
            messagebox.showinfo("Готово", message)


if __name__ == "__main__":
    App().mainloop()
