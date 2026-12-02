"""Interface graphique minimale (Tkinter, inclus dans Python)."""
import os
import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from .core import AUDIO_EXTENSIONS, FORMATS, PROFILES, compress, format_report


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("audiocomp — compression audio quasi transparente")
        self.minsize(640, 420)
        self.files: list[str] = []
        self.q: queue.Queue = queue.Queue()

        top = ttk.Frame(self, padding=10)
        top.pack(fill="both", expand=True)

        bar = ttk.Frame(top)
        bar.pack(fill="x")
        ttk.Button(bar, text="Ajouter des fichiers…", command=self.add_files).pack(side="left")
        ttk.Button(bar, text="Vider", command=self.clear).pack(side="left", padx=5)

        self.listbox = tk.Listbox(top, height=6)
        self.listbox.pack(fill="x", pady=8)

        opts = ttk.Frame(top)
        opts.pack(fill="x")
        ttk.Label(opts, text="Format :").grid(row=0, column=0, sticky="w")
        self.fmt = tk.StringVar(value="opus")
        ttk.Combobox(opts, textvariable=self.fmt, state="readonly", width=8,
                     values=[e[1:] for e in FORMATS]).grid(row=0, column=1, padx=5)
        ttk.Label(opts, text="Profil :").grid(row=0, column=2, sticky="w")
        self.profile = tk.StringVar(value="transparent")
        ttk.Combobox(opts, textvariable=self.profile, state="readonly", width=12,
                     values=list(PROFILES) + ["auto"]).grid(row=0, column=3, padx=5)
        self.v_lissage, self.v_fusion, self.v_bits = (tk.BooleanVar(), tk.BooleanVar(),
                                                      tk.BooleanVar())
        ttk.Checkbutton(opts, text="Lissage", variable=self.v_lissage).grid(row=2, column=0, sticky="w")
        ttk.Checkbutton(opts, text="Fusion", variable=self.v_fusion).grid(row=2, column=1, sticky="w")
        ttk.Checkbutton(opts, text="Réduction de bits (FLAC)",
                        variable=self.v_bits).grid(row=2, column=2, columnspan=2, sticky="w")
        ttk.Label(opts, text="Dossier de sortie :").grid(row=1, column=0, sticky="w", pady=6)
        self.outdir = tk.StringVar(value="")
        ttk.Entry(opts, textvariable=self.outdir, width=40).grid(row=1, column=1, columnspan=3, sticky="we")
        ttk.Button(opts, text="…", width=3, command=self.pick_dir).grid(row=1, column=4, padx=5)

        run_bar = ttk.Frame(top)
        run_bar.pack(fill="x", pady=6)
        self.go = ttk.Button(run_bar, text="Compresser", command=self.start)
        self.go.pack(side="left")
        self.pbar = ttk.Progressbar(run_bar, mode="determinate")
        self.pbar.pack(side="left", fill="x", expand=True, padx=8)

        self.log = tk.Text(top, height=12, font=("TkFixedFont", 9), state="disabled")
        self.log.pack(fill="both", expand=True)
        self.after(100, self.poll)

    # -- actions ---------------------------------------------------------
    def add_files(self):
        pattern = " ".join(f"*{e}" for e in sorted(AUDIO_EXTENSIONS))
        paths = filedialog.askopenfilenames(filetypes=[("Audio", pattern), ("Tous", "*")])
        for p in paths:
            if p not in self.files:
                self.files.append(p)
                self.listbox.insert("end", p)

    def clear(self):
        self.files.clear()
        self.listbox.delete(0, "end")

    def pick_dir(self):
        d = filedialog.askdirectory()
        if d:
            self.outdir.set(d)

    def write(self, text):
        self.log.configure(state="normal")
        self.log.insert("end", text + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def start(self):
        if not self.files:
            messagebox.showinfo("audiocomp", "Ajoutez d'abord des fichiers audio.")
            return
        self.go.configure(state="disabled")
        self.pbar.configure(maximum=len(self.files), value=0)
        lopts = dict(fusion=self.v_fusion.get(), bits=self.v_bits.get(),
                     lissage_bark=18 if self.v_lissage.get() else None)
        args = (list(self.files), self.fmt.get(), self.profile.get(), self.outdir.get(), lopts)
        threading.Thread(target=self.work, args=args, daemon=True).start()

    def work(self, files, fmt, profile, outdir, lopts):
        use_l = lopts["fusion"] or lopts["bits"] or lopts["lissage_bark"] is not None
        for i, src in enumerate(files):
            try:
                d = outdir or os.path.dirname(src)
                base = os.path.splitext(os.path.basename(src))[0]
                out = os.path.join(d, f"{base}.{fmt}")
                if os.path.abspath(out) == os.path.abspath(src):
                    out = os.path.join(d, f"{base}.compressed.{fmt}")
                r = compress(src, out, profile, progress=lambda m: self.q.put(("log", "… " + m)),
                             lissage=use_l, lissage_opts=lopts)
                self.q.put(("log", format_report(r) + "\n"))
            except Exception as e:  # noqa: BLE001 — remonté à l'utilisateur
                self.q.put(("log", f"ERREUR {src} : {e}\n"))
            self.q.put(("step", i + 1))
        self.q.put(("done", None))

    def poll(self):
        while not self.q.empty():
            kind, val = self.q.get()
            if kind == "log":
                self.write(val)
            elif kind == "step":
                self.pbar.configure(value=val)
            elif kind == "done":
                self.go.configure(state="normal")
                self.write("Terminé.")
        self.after(100, self.poll)


def run():
    App().mainloop()


if __name__ == "__main__":
    run()
