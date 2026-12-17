import tkinter as tk
from tkinter import ttk

from settings import save_settings


def open_pronunciation_window(root, voice, settings):
    window = tk.Toplevel(root)
    window.title("Pronunciations")
    window.transient(root)
    window.attributes("-topmost", True)
    window.resizable(False, False)

    container = ttk.Frame(window, padding=15)
    container.pack(fill="both", expand=True)

    ttk.Label(container, text="Word").grid(row=0, column=0, sticky="w")
    ttk.Label(container, text="Say it like").grid(row=0, column=1, sticky="w", padx=(8, 0))

    word_entry = ttk.Entry(container, width=18)
    word_entry.grid(row=1, column=0, pady=(4, 0))
    sounds_like_entry = ttk.Entry(container, width=18)
    sounds_like_entry.grid(row=1, column=1, padx=(8, 0), pady=(4, 0))

    word_list = tk.Listbox(container, width=45, height=10, font=("Segoe UI", 9))
    word_list.grid(row=2, column=0, columnspan=3, sticky="ew", pady=12)

    def refresh_list():
        word_list.delete(0, tk.END)
        for word, sounds_like in sorted(settings["pronunciations"].items()):
            word_list.insert(tk.END, f"  {word}  →  {sounds_like}")

    def save():
        voice.pronunciations = settings["pronunciations"]
        save_settings(settings)
        refresh_list()

    def on_add(event=None):
        word = word_entry.get().strip().lower()
        sounds_like = sounds_like_entry.get().strip()
        if not word or not sounds_like:
            return

        settings["pronunciations"][word] = sounds_like
        save()
        word_entry.delete(0, tk.END)
        sounds_like_entry.delete(0, tk.END)
        word_entry.focus_set()

    def on_remove():
        selection = word_list.curselection()
        if not selection:
            return

        # Each line looks like "  word  →  sounds like", so the word is the part before the arrow
        word = word_list.get(selection[0]).split("  →  ")[0].strip()
        del settings["pronunciations"][word]
        save()

    ttk.Button(container, text="Add", command=on_add).grid(
        row=1, column=2, padx=(8, 0), pady=(4, 0)
    )
    ttk.Button(container, text="Remove selected", command=on_remove).grid(row=3, column=0, columnspan=3)

    word_entry.bind("<Return>", lambda event: sounds_like_entry.focus_set())
    sounds_like_entry.bind("<Return>", on_add)

    refresh_list()
    word_entry.focus_set()