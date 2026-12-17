import tkinter as tk

from settings import save_settings


def open_pronunciation_window(root, speaker, settings):
    window = tk.Toplevel(root)
    window.title("Pronunciations")
    window.transient(root)
    window.attributes("-topmost", True)

    tk.Label(window, text="Word").grid(row=0, column=0, padx=5, pady=(10, 0), sticky="w")
    tk.Label(window, text="Say it like").grid(row=0, column=1, padx=5, pady=(10, 0), sticky="w")

    word_entry = tk.Entry(window, width=20)
    word_entry.grid(row=1, column=0, padx=5)
    sounds_like_entry = tk.Entry(window, width=20)
    sounds_like_entry.grid(row=1, column=1, padx=5)

    word_list = tk.Listbox(window, width=45, height=10)
    word_list.grid(row=2, column=0, columnspan=3, padx=5, pady=10)

    def refresh_list():
        word_list.delete(0, tk.END)
        for word, sounds_like in sorted(settings["pronunciations"].items()):
            word_list.insert(tk.END, f"{word}  →  {sounds_like}")

    def save():
        speaker.pronunciations = settings["pronunciations"]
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

        # Each line looks like "word  →  sounds like", so the word is the part before the arrow
        word = word_list.get(selection[0]).split("  →  ")[0]
        del settings["pronunciations"][word]
        save()

    tk.Button(window, text="Add", width=8, command=on_add).grid(row=1, column=2, padx=5)
    tk.Button(window, text="Remove selected", command=on_remove).grid(row=3, column=0, columnspan=3, pady=(0, 10))

    word_entry.bind("<Return>", lambda event: sounds_like_entry.focus_set())
    sounds_like_entry.bind("<Return>", on_add)

    refresh_list()
    word_entry.focus_set()