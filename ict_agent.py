import argparse
import os
import subprocess
import sys

from pathlib import Path

from agent.core.automatic_registration import (
    RegistrationError,
    StateStore
)


def start_monitoring(store):

    if (store.directory / "monitor.stop").exists():
        return

    # The runner also maintains its own exclusive lock.
    try:
        with StateStore(
            store.directory / "monitor-worker"
        ).setup_lock():
            pass

    except RegistrationError:
        return

    if getattr(sys, "frozen", False):
        command = [sys.executable]

    else:
        command = [
            sys.executable,
            str(Path(__file__).resolve())
        ]

    command.extend([
        "--monitor",
        "--profile",
        str(store.directory.resolve())
    ])

    options = {
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL
    }

    if os.name == "nt":
        options["creationflags"] = subprocess.CREATE_NO_WINDOW

    else:
        options["start_new_session"] = True

    subprocess.Popen(command, **options)


def pause_monitoring(store):

    store.directory.mkdir(parents=True, exist_ok=True)

    (store.directory / "monitor.stop").touch()


def open_interface(store):

    import tkinter as tk

    from tkinter import messagebox
    from setup_agent import SetupWizard, TEAL

    class AgentApplication(SetupWizard):

        def render(self):

            super().render()

            if self.state and self.state["status"] == "APPROVED":

                if (self.store.directory / "monitor.stop").exists():

                    self.status.configure(
                        text="Registration approved. Monitoring paused.",
                        fg=TEAL
                    )

                    self.action.configure(
                        text="Resume monitoring",
                        command=self.resume,
                        state="normal"
                    )

                else:

                    try:
                        start_monitoring(self.store)

                        self.status.configure(
                            text="Registration approved. "
                                 "Monitoring start requested.",
                            fg=TEAL
                        )

                        self.action.configure(
                            text="Pause monitoring",
                            command=self.pause,
                            state="normal"
                        )

                    except OSError:
                        self.status.configure(
                            text="Unable to launch monitoring.",
                            fg="#a43c31"
                        )

        def pause(self):

            pause_monitoring(self.store)
            self.render()

        def resume(self):

            (self.store.directory / "monitor.stop").unlink(
                missing_ok=True
            )

            self.render()

    root = tk.Tk()

    try:

        with store.setup_lock():
            AgentApplication(root, store)
            root.mainloop()

    except RegistrationError as error:

        messagebox.showerror(
            "ICT Monitoring Agent",
            str(error)
        )

        root.destroy()


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument("--profile", type=Path)

    modes = parser.add_mutually_exclusive_group()

    modes.add_argument("--monitor", action="store_true")
    modes.add_argument("--startup", action="store_true")
    modes.add_argument("--stop", action="store_true")

    args = parser.parse_args()

    store = StateStore(args.profile)

    if args.stop:
        pause_monitoring(store)
        return 0

    if args.monitor:

        if (store.directory / "monitor.stop").exists():
            return 0

        from monitor_registered import main as monitor_main

        sys.argv = [
            sys.argv[0],
            "--profile",
            str(store.directory.resolve())
        ]

        return monitor_main()

    if args.startup:

        state = store.load()

        if state and state["status"] == "APPROVED":
            start_monitoring(store)
            return 0

    open_interface(store)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
