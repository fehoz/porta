"""porta - list listening TCP and UDP ports with the process that owns them (read-only)."""
import json
import os
import queue
import re
import shutil
import subprocess
import threading
import tkinter as tk
from tkinter import ttk

APP = "porta"
COLUMNS = ("proto", "address", "port", "pid", "process", "user")
LSOF_TCP = ["lsof", "-nP", "-iTCP", "-sTCP:LISTEN"]
LSOF_UDP = ["lsof", "-nP", "-iUDP"]


def config_dir():
    """Return (and create) the per-user config directory for this app."""
    if os.name == "nt":
        base = os.environ.get("APPDATA", os.path.expanduser("~"))
    else:
        base = os.path.join(os.path.expanduser("~"), ".config")
    path = os.path.join(base, APP)
    os.makedirs(path, exist_ok=True)
    return path


def split_endpoint(text):
    """'127.0.0.1:80' -> ('127.0.0.1', '80'); '[::1]:631' -> ('::1', '631'); '*:53' -> ('*', '53')."""
    host, _, port = text.rpartition(":")
    return host.strip("[]") or "*", port


def parse_lsof(output, proto):
    """Parse `lsof -nP` output into rows (proto, address, port, pid, process, user)."""
    rows = set()
    for line in output.splitlines()[1:]:
        parts = line.split()
        if len(parts) < 9:
            continue
        name = parts[8]
        if "->" in name:  # an established connection, not a listener
            continue
        address, port = split_endpoint(name)
        if not port.isdigit():
            continue
        command = re.sub(r"\\x([0-9a-fA-F]{2})", lambda m: chr(int(m.group(1), 16)), parts[0])
        rows.add((proto, address, port, parts[1], command, parts[2]))
    return sorted(rows, key=lambda r: (int(r[2]) if r[2].isdigit() else 0, r[0]))


def parse_netstat(output, names=None):
    """Parse Windows `netstat -ano`. `names` optionally maps PID to image name."""
    names = names or {}
    rows = set()
    for line in output.splitlines():
        parts = line.split()
        if not parts or parts[0] not in ("TCP", "UDP"):
            continue
        if parts[0] == "TCP" and (len(parts) < 5 or parts[3] != "LISTENING"):
            continue
        if parts[0] == "UDP" and len(parts) < 4:
            continue
        address, port = split_endpoint(parts[1])
        pid = parts[-1]
        rows.add((parts[0], address, port, pid, names.get(pid, "-"), "-"))
    return sorted(rows, key=lambda r: (int(r[2]) if r[2].isdigit() else 0, r[0]))


def run(command):
    done = subprocess.run(command, capture_output=True, text=True, timeout=30)
    return done.stdout


def collect():
    """Return (rows, message). Never raises; message explains anything that went wrong."""
    try:
        if os.name == "nt":
            if not shutil.which("netstat"):
                return [], "netstat was not found on this system."
            names = {}
            if shutil.which("tasklist"):
                for line in run(["tasklist", "/fo", "csv", "/nh"]).splitlines():
                    cells = [c.strip('"') for c in line.split('","')]
                    if len(cells) > 1:
                        names[cells[1]] = cells[0].strip('"')
            return parse_netstat(run(["netstat", "-ano"]), names), ""
        if not shutil.which("lsof"):
            return [], "lsof was not found. Install it (for example: sudo apt install lsof) and refresh."
        rows = parse_lsof(run(LSOF_TCP), "TCP") + parse_lsof(run(LSOF_UDP), "UDP")
        note = "" if hasattr(os, "geteuid") and os.geteuid() == 0 else "Showing what your account may see."
        return rows, note
    except (OSError, subprocess.SubprocessError) as exc:
        return [], "Could not list ports: %s" % exc


class Porta(ttk.Frame):
    def __init__(self, root):
        super().__init__(root, padding=8)
        self.pack(fill="both", expand=True)
        self.root = root
        self.state_file = os.path.join(config_dir(), "state.json")
        self.inbox, self.rows, self.note = queue.Queue(), [], ""
        self.sort_col, self.reverse = "port", False
        self.filter = tk.StringVar(value=self.load_state().get("filter", ""))
        self.status = tk.StringVar(value="Looking up ports...")
        self.build()
        self.filter.trace_add("write", lambda *_: self.render())
        root.bind("<F5>", lambda e: self.refresh())
        root.bind("<Control-f>", lambda e: self.entry.focus_set())
        root.bind("<Control-c>", lambda e: self.copy_row())
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.refresh()
        self.poll()

    def build(self):
        top = ttk.Frame(self)
        top.pack(fill="x")
        ttk.Label(top, text="Filter").pack(side="left")
        self.entry = ttk.Entry(top, textvariable=self.filter, width=30)
        self.entry.pack(side="left", padx=6)
        ttk.Button(top, text="Refresh", command=self.refresh).pack(side="right")
        self.tree = ttk.Treeview(self, columns=COLUMNS, show="headings", height=18)
        for col, width in zip(COLUMNS, (60, 160, 70, 70, 200, 100)):
            self.tree.heading(col, text=col.capitalize(), command=lambda c=col: self.sort_by(c))
            self.tree.column(col, width=width, anchor="w")
        self.tree.pack(fill="both", expand=True, pady=6)
        ttk.Label(self, textvariable=self.status).pack(fill="x")

    def refresh(self):
        self.status.set("Looking up ports...")
        threading.Thread(target=lambda: self.inbox.put(collect()), daemon=True).start()

    def poll(self):
        try:
            self.rows, self.note = self.inbox.get_nowait()
            self.render()
        except queue.Empty:
            pass
        self.root.after(200, self.poll)

    def sort_by(self, col):
        self.reverse = not self.reverse if col == self.sort_col else False
        self.sort_col = col
        self.render()

    def render(self):
        needle = self.filter.get().lower()
        index = COLUMNS.index(self.sort_col)
        key = (lambda r: int(r[index]) if r[index].isdigit() else -1) if self.sort_col in ("port", "pid") \
            else (lambda r: r[index].lower())
        shown = [r for r in self.rows if needle in " ".join(r).lower()]
        self.tree.delete(*self.tree.get_children())
        for row in sorted(shown, key=key, reverse=self.reverse):
            self.tree.insert("", "end", values=row)
        self.status.set("%d of %d listeners. %s" % (len(shown), len(self.rows), self.note))

    def copy_row(self):
        if self.focus_get() is self.entry:
            return
        selected = self.tree.selection()
        if selected:
            self.root.clipboard_clear()
            self.root.clipboard_append("\t".join(self.tree.item(selected[0], "values")))

    def load_state(self):
        try:
            with open(self.state_file, encoding="utf-8") as handle:
                return json.load(handle)
        except (OSError, ValueError):
            return {}

    def close(self):
        try:
            with open(self.state_file, "w", encoding="utf-8") as handle:
                json.dump({"filter": self.filter.get()}, handle)
        except OSError:
            pass
        self.root.destroy()


def main():
    root = tk.Tk()
    root.title("porta")
    root.minsize(720, 440)
    Porta(root)
    root.mainloop()


if __name__ == "__main__":
    main()
