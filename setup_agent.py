"""First-run GUI for the ICT Maintenance Agent."""
import argparse
import queue
import threading
import tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path

from agent.core.automatic_registration import (
    RegistrationClient, RegistrationError, StateStore, detect_device,
    POLL_SECONDS
)

BG = "#eff4f2"
INK = "#203a35"
MUTED = "#647b73"
TEAL = "#087f75"


class SetupWizard:
    def __init__(self, root, store):
        self.root = root
        self.store = store
        self.client = RegistrationClient(store)
        self.messages = queue.Queue()
        self.busy = False
        self.poll = None
        self.state = None
        self.details = detect_device()
        root.title("ICT Monitoring Agent — Setup")
        root.geometry("620x670")
        root.minsize(540, 650)
        root.configure(bg=BG)
        root.protocol("WM_DELETE_WINDOW", self.close)

        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure("TEntry", padding=8, fieldbackground="#ffffff")
        style.configure("Action.TButton", background=TEAL, foreground="#ffffff",
                        font=("TkDefaultFont", 10, "bold"), padding=10, borderwidth=0)
        style.map("Action.TButton", background=[("active", "#096b63"), ("disabled", "#9cb4ae")])
        style.configure("TButton", padding=8)
        header = tk.Frame(root, bg="#172f32", padx=22, pady=18)
        header.pack(fill="x")
        tk.Label(header, text="ICT Monitoring Agent", fg="white", bg="#172f32",
                 font=("TkDefaultFont", 17, "bold")).pack(anchor="w")
        tk.Label(header, text="Connect this authorized computer", fg="#b8d2cb",
                 bg="#172f32", font=("TkDefaultFont", 10)).pack(anchor="w", pady=(4, 0))

        card = tk.Frame(root, bg="white", highlightbackground="#d9e5e0",
                        highlightthickness=1, padx=23, pady=18)
        card.pack(fill="both", expand=True, padx=20, pady=18)
        card.columnconfigure(0, weight=1)
        tk.Label(card, text="Device registration", bg="white", fg=INK,
                 font=("TkDefaultFont", 14, "bold")).grid(row=0, column=0, sticky="w")
        self.name = tk.StringVar(value=self.details["computer_name"])
        self.location = tk.StringVar()
        self.url = tk.StringVar(value="https://ict-maintenance-backend.onrender.com")
        self.inputs = []
        for i, (label, variable) in enumerate([
            ("Device name", self.name), ("Location / laboratory", self.location),
            ("Backend server address", self.url)
        ]):
            tk.Label(card, text=label, bg="white", fg=INK,
                     font=("TkDefaultFont", 10, "bold")).grid(row=1+i*2, column=0,
                     sticky="w", pady=(12, 3))
            entry = ttk.Entry(card, textvariable=variable)
            entry.grid(row=2+i*2, column=0, sticky="ew")
            self.inputs.append(entry)
        details = tk.Frame(card, bg="#f0f6f3", padx=12, pady=10)
        details.grid(row=7, column=0, sticky="ew", pady=(15, 0))
        details.columnconfigure(1, weight=1)
        for row, (label, value) in enumerate([
            ("Hostname", self.details["computer_name"]),
            ("Hardware", " ".join(x for x in [self.details["manufacturer"], self.details["model"]] if x) or "Unavailable"),
            ("Operating system", f"{self.details['operating_system']} / {self.details['architecture']}"),
            ("Memory", f"{self.details['ram_gb']} GB" if self.details["ram_gb"] else "Unavailable")
        ]):
            tk.Label(details, text=label, fg=MUTED, bg="#f0f6f3").grid(row=row, column=0, sticky="w", padx=(0, 15), pady=2)
            tk.Label(details, text=value, fg=INK, bg="#f0f6f3", wraplength=330, justify="left").grid(row=row, column=1, sticky="w")
        self.status = tk.Label(card, text="Ready to request registration.", fg=TEAL,
                               bg="white", wraplength=500, justify="left", anchor="w")
        self.status.grid(row=8, column=0, sticky="ew", pady=(13, 5))
        buttons = tk.Frame(card, bg="white")
        buttons.grid(row=9, column=0, sticky="ew", pady=(10, 0))
        self.action = ttk.Button(buttons, text="Register computer", style="Action.TButton",
                                 command=self.begin)
        self.action.pack(side="right")
        ttk.Button(buttons, text="Close", command=self.close).pack(side="right", padx=(0, 10))

        try:
            self.state = store.load()
            if self.state:
                m = self.state["metadata"]
                self.name.set(m["device_name"])
                self.location.set(m["location"])
                self.url.set(self.state["backend_url"])
                self.render()
                if self.state["status"] in ("NEW", "PENDING"):
                    root.after(150, self.start_check)
        except (OSError, ValueError, KeyError, RegistrationError):
            self.action.configure(state="disabled")
            self.status.configure(text="Saved registration could not be opened. Ask your administrator before deleting it.", fg="#a43c31")
        root.after(100, self.drain)

    def close(self):
        if self.busy:
            if not messagebox.askyesno("Close setup", "Close while a request is in progress? It will resume when reopened."):
                return
        self.root.destroy()

    def begin(self):
        if self.busy:
            return
        try:
            self.state = self.client.begin(
                self.name.get(), self.location.get(), self.url.get(),
                previous=self.state
            )
        except (ValueError, OSError, RegistrationError) as error:
            self.status.configure(text=str(error), fg="#a43c31")
            return
        self.render()
        self.start_check()

    def render(self):
        state = self.state
        if not state:
            return
        status = state["status"]
        for field in self.inputs:
            field.configure(state="disabled" if status in ("NEW", "PENDING", "APPROVED") else "normal")
        if status in ("NEW", "PENDING"):
            self.status.configure(text="Waiting for administrator approval. Setup checks every 10 seconds.", fg=TEAL)
            self.action.configure(text="Check status", command=self.start_check, state="normal")
        elif status == "APPROVED":
            self.status.configure(text="Registration approved! Device credentials are saved. Monitoring will start when the monitoring runner is configured.", fg=TEAL)
            self.action.configure(text="Approved", state="disabled")
        else:
            reason = state.get("decision_reason") or "The request is no longer active."
            self.status.configure(text=f"{status.title()}: {reason} You may submit a new request.", fg="#a43c31")
            self.action.configure(text="New request", command=self.begin, state="normal")

    def start_check(self):
        if self.busy or not self.state or self.state["status"] not in ("NEW", "PENDING"):
            return
        if self.poll is not None:
            self.root.after_cancel(self.poll)
            self.poll = None
        self.busy = True
        self.action.configure(state="disabled")
        state = self.state
        def task():
            try:
                self.messages.put((self.client.advance(state), None))
            except RegistrationError as error:
                self.messages.put((None, error))
            except Exception:
                self.messages.put((None, RegistrationError("Could not complete registration. Check local configuration.")))
        threading.Thread(target=task, daemon=True).start()

    def drain(self):
        try:
            state, error = self.messages.get_nowait()
        except queue.Empty:
            pass
        else:
            self.busy = False
            if state:
                self.state = state
                self.render()
            elif error:
                self.status.configure(text=str(error), fg="#a43c31")
                self.action.configure(state="normal")
            if self.state and self.state["status"] in ("NEW", "PENDING"):
                self.poll = self.root.after((error.retry_after if error else POLL_SECONDS)*1000, self.start_check)
        self.root.after(100, self.drain)


def main():
    parser = argparse.ArgumentParser(description="ICT monitoring agent first-run registration")
    parser.add_argument("--profile", type=Path, help="Separate registration state directory for testing")
    args = parser.parse_args()
    root = tk.Tk()
    store = StateStore(args.profile)
    try:
        with store.setup_lock():
            SetupWizard(root, store)
            root.mainloop()
    except RegistrationError as error:
        messagebox.showerror("ICT Monitoring Agent", str(error))
        root.destroy()


if __name__ == "__main__":
    main()
