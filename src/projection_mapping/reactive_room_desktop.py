"""Native Reactive Room control console and optional dependency/model setup wizard.

Uses Tk (included with normal CPython desktop builds), not a terminal. Downloads
only after a deliberate button click. Worker runs in a dedicated venv.
"""
from __future__ import annotations

import ctypes
import os
from pathlib import Path
import queue
import shutil
import signal
import subprocess
import sys
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

GIB = 1024 ** 3
MODEL_ID = "depth-anything/Depth-Anything-V2-Small-hf"
MODEL_REVISION = "b4769fd619394250528294b658587285526fab1c"
# No executable model code, no wildcard downloads.
MODEL_FILES = ("config.json", "preprocessor_config.json", "model.safetensors")
# Optional devices and interactive staging; kept independent of the low-memory depth core.
STAGE_PACKAGES = (
    "moderngl>=5.12,<6", "glcontext>=3,<4",
    "rtmlib>=0.0.16,<0.1", "onnxruntime>=1.20,<2",
    "SoundCard>=0.4.6", "python-osc>=1.9,<2", "mido>=1.3,<2",
    "python-rtmidi>=1.5,<2", "trimesh>=5,<6", "textual>=0.70",
)
PACKAGES = (
    "numpy>=1.26,<2", "opencv-python>=4.9,<4.12",
    "transformers>=4.45,<5",
    "pillow>=10,<12", "safetensors>=0.4,<1",
    "huggingface-hub>=0.26,<2", "psutil>=5.9,<8",
)

def physical_memory_bytes() -> int:
    """Physical installed RAM, not currently-free RAM; fail closed if unknown."""
    if sys.platform == "win32":
        class MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                        ("dwTotalPhys", ctypes.c_ulonglong),
                        ("dwAvailPhys", ctypes.c_ulonglong),
                        ("dwTotalPageFile", ctypes.c_ulonglong),
                        ("dwAvailPageFile", ctypes.c_ulonglong),
                        ("dwTotalVirtual", ctypes.c_ulonglong),
                        ("dwAvailVirtual", ctypes.c_ulonglong),
                        ("dwAvailExtendedVirtual", ctypes.c_ulonglong)]
        stat = MEMORYSTATUSEX()
        stat.dwLength = ctypes.sizeof(stat)
        return int(stat.dwTotalPhys) if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)) else 0
    if sys.platform == "darwin":
        try:
            return int(subprocess.check_output(["sysctl", "-n", "hw.memsize"], timeout=3))
        except (OSError, ValueError, subprocess.SubprocessError):
            return 0
    if hasattr(os, "sysconf"):
        try:
            return int(os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE"))
        except (OSError, ValueError):
            return 0
    return 0


def memory_budget_bytes(total: int) -> int:
    """User policy: at most 8 GiB and leave at least 2 GiB for the system."""
    return max(0, min(8 * GIB, total - 2 * GIB))


def runtime_home() -> Path:
    # User-writable, outside the repo and PyInstaller extraction directory.
    base = Path(os.environ.get("LOCALAPPDATA", "")) if sys.platform == "win32" else Path.home() / ".local" / "share"
    if not str(base) or str(base) == ".":
        base = Path.home()
    return base / "ProjectionMapping" / "ReactiveRoom"


def application_sources() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent / "_appsrc"
    # .../src/projection_mapping/reactive_room_desktop.py -> .../src
    return Path(__file__).resolve().parents[1]


def venv_python(root: Path) -> Path:
    return root / "environment" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def valid_model_dir(path: Path) -> bool:
    return path.is_dir() and all((path / f).is_file() and (path / f).stat().st_size > 0 for f in MODEL_FILES)


_SETUP_LOCK = threading.Lock()
_ACTIVE_SETUP_CHILD: subprocess.Popen | None = None


def _kill_setup_child(child: subprocess.Popen):
    if child.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/PID", str(child.pid), "/F", "/T"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            timeout=8, creationflags=subprocess.CREATE_NO_WINDOW,
        )
    else:
        try:
            os.killpg(child.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass


def _setup_command(argv, *, home: Path, timeout: int, cancel: threading.Event | None):
    """Run install steps without a console; log errors and allow cancellation."""
    home.mkdir(parents=True, exist_ok=True)
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    opts = {"creationflags": flags} if os.name == "nt" else {"start_new_session": True}
    with (home / "installer.log").open("ab") as log:
        child = subprocess.Popen(argv, stdout=log, stderr=subprocess.STDOUT, **opts)
        global _ACTIVE_SETUP_CHILD
        with _SETUP_LOCK:
            _ACTIVE_SETUP_CHILD = child
        try:
            expires = time.monotonic() + timeout
            while child.poll() is None:
                if (cancel and cancel.is_set()) or time.monotonic() > expires:
                    _kill_setup_child(child)
                    child.wait(timeout=8)
                    raise RuntimeError("Setup cancelled or timed out. See installer.log.")
                time.sleep(.12)
            if child.returncode:
                raise RuntimeError(f"Setup command exited {child.returncode}; see installer.log")
        finally:
            with _SETUP_LOCK:
                if _ACTIVE_SETUP_CHILD is child:
                    _ACTIVE_SETUP_CHILD = None


def _windows_python_312():
    """Find a verified Python 3.12 interpreter, even before PATH refresh."""
    if sys.platform != "win32":
        return None
    appdata = Path(os.environ.get("LOCALAPPDATA", str(Path.home())))
    candidates = [
        [shutil.which("py"), "-3.12"],
        [str(appdata / "Programs" / "Python" / "Python312" / "python.exe")],
    ]
    flags = subprocess.CREATE_NO_WINDOW
    for argv in candidates:
        if not argv[0] or not Path(argv[0]).is_file():
            continue
        try:
            done = subprocess.run(
                [*argv, "-c", "import sys;sys.exit(sys.version_info[:2]!=(3,12))"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                timeout=5, creationflags=flags,
            )
            if done.returncode == 0:
                return argv
        except (OSError, subprocess.SubprocessError):
            continue
    return None


def install_environment(home: Path, notify, *, full_stage: bool = False,
                        cancel: threading.Event | None = None) -> None:
    import venv
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    home.mkdir(parents=True, exist_ok=True)
    py = venv_python(home)
    if not py.is_file():
        notify("Creating isolated Python environment...")
        # Packaged executable needs a separately installed compatible CPython.
        if getattr(sys, "frozen", False):
            if os.name == "nt":
                interpreter = _windows_python_312()
                if interpreter is None:
                    winget = shutil.which("winget")
                    if not winget:
                        raise RuntimeError("Python 3.12 missing and WinGet unavailable. Install Python 3.12 from python.org.")
                    notify("Installing official Python 3.12 via Windows Package Manager...")
                    _setup_command(
                        [winget, "install", "--id", "Python.Python.3.12", "--exact",
                         "--source", "winget", "--scope", "user", "--silent",
                         "--accept-package-agreements", "--accept-source-agreements"],
                        home=home, timeout=1500, cancel=cancel,
                    )
                    interpreter = _windows_python_312()
                if interpreter is None:
                    raise RuntimeError("Python installed but its 3.12 launcher is not visible yet; reopen the wizard or see installer.log.")
                argv = [*interpreter, "-m", "venv", str(home / "environment")]
            else:
                launcher = shutil.which("python3.12")
                if not launcher:
                    raise RuntimeError("Install Python 3.12 for the packaged runtime.")
                argv = [launcher, "-m", "venv", str(home / "environment")]
            _setup_command(argv, home=home, timeout=180, cancel=cancel)
        else:
            venv.EnvBuilder(with_pip=True).create(str(home / "environment"))
    notify("Installing CPU-only PyTorch wheels (avoids multi-GB CUDA downloads)...")
    # Explicit CPU channel for Windows/Linux. macOS wheels include CPU/Metal support.
    torch_args = ([str(py), "-m", "pip", "install", "--disable-pip-version-check",
                   "--index-url", "https://download.pytorch.org/whl/cpu", "torch>=2.2,<3"]
                  if sys.platform in ("win32", "linux") else
                  [str(py), "-m", "pip", "install", "torch>=2.2,<3"])
    _setup_command(torch_args, home=home, timeout=1800, cancel=cancel)
    notify("Installing the remaining image, depth and RAM monitoring libraries...")
    _setup_command([str(py), "-m", "pip", "install", "--disable-pip-version-check",
                    "--prefer-binary", *PACKAGES], home=home, timeout=1800, cancel=cancel)
    if full_stage:
        notify("Installing optional performer, audio, OpenGL and control tools...")
        _setup_command([str(py), "-m", "pip", "install", "--disable-pip-version-check",
                        "--prefer-binary", *STAGE_PACKAGES],
                       home=home, timeout=1800, cancel=cancel)
    notify("Downloading official Depth Anything V2 Small checkpoint...")
    script = (
        "from huggingface_hub import snapshot_download\n"
        "snapshot_download(repo_id=" + repr(MODEL_ID) +
        ", revision=" + repr(MODEL_REVISION) +
        ", local_dir=" + repr(str(home / "depth-v2-small")) +
        ", allow_patterns=" + repr(list(MODEL_FILES)) + ")\n"
    )
    _setup_command([str(py), "-c", script], home=home, timeout=900, cancel=cancel)
    if not valid_model_dir(home / "depth-v2-small"):
        raise RuntimeError("Model download incomplete. Retry setup.")
    notify("Ready. Model stored locally; no bedroom frames are uploaded.")


def windows_job_memory_cap(pid: int, limit: int):
    """Best-effort Windows kernel-enforced job memory cap; returns owned handle.

    Failure falls back to the in-worker 100ms RSS watchdog. Windows Job Objects
    include descendant processes and kill them when the owning GUI closes.
    """
    if sys.platform != "win32":
        return None
    from ctypes import wintypes
    SIZE_T = ctypes.c_size_t
    DWORD = wintypes.DWORD
    ULONGLONG = ctypes.c_ulonglong

    class BASIC(ctypes.Structure):
        _fields_ = [("PerProcessUserTimeLimit", ctypes.c_longlong),
                    ("PerJobUserTimeLimit", ctypes.c_longlong),
                    ("LimitFlags", DWORD),
                    ("MinimumWorkingSetSize", SIZE_T),
                    ("MaximumWorkingSetSize", SIZE_T),
                    ("ActiveProcessLimit", DWORD),
                    ("Affinity", SIZE_T),
                    ("PriorityClass", DWORD),
                    ("SchedulingClass", DWORD)]
    class IO(ctypes.Structure):
        _fields_ = [(name, ULONGLONG) for name in
                    ("ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
                     "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]
    class EXTENDED(ctypes.Structure):
        _fields_ = [("BasicLimitInformation", BASIC), ("IoInfo", IO),
                    ("ProcessMemoryLimit", SIZE_T), ("JobMemoryLimit", SIZE_T),
                    ("PeakProcessMemoryUsed", SIZE_T), ("PeakJobMemoryUsed", SIZE_T)]

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateJobObjectW.restype = ctypes.c_void_p
    kernel.OpenProcess.restype = ctypes.c_void_p
    kernel.SetInformationJobObject.argtypes = (
        ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, DWORD)
    kernel.AssignProcessToJobObject.argtypes = (ctypes.c_void_p, ctypes.c_void_p)
    kernel.CloseHandle.argtypes = (ctypes.c_void_p,)
    handle = kernel.CreateJobObjectW(None, None)
    if not handle:
        return None
    info = EXTENDED()
    # JOB_OBJECT_LIMIT_JOB_MEMORY | JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    info.BasicLimitInformation.LimitFlags = 0x200 | 0x2000
    info.JobMemoryLimit = limit
    process = None
    ok = False
    try:
        if not kernel.SetInformationJobObject(handle, 9, ctypes.byref(info), ctypes.sizeof(info)):
            return None
        # PROCESS_SET_QUOTA | PROCESS_TERMINATE | PROCESS_QUERY_INFORMATION
        process = kernel.OpenProcess(0x0100 | 0x0001 | 0x0400, False, pid)
        if not process:
            return None
        ok = bool(kernel.AssignProcessToJobObject(handle, process))
        return handle if ok else None
    finally:
        if process:
            kernel.CloseHandle(process)
        if not ok:
            kernel.CloseHandle(handle)


class ReactiveRoomApp:
    """Native control deck. Preview runs in a separate GUI child, not a terminal."""

    def __init__(self) -> None:
        self.home = runtime_home()
        self.budget = memory_budget_bytes(physical_memory_bytes())
        self.worker_budget = max(0, self.budget - 256 * 1024**2)  # GUI/OS accounting headroom
        self.events: queue.Queue[tuple[str, str]] = queue.Queue()
        self.installing = False
        self._cancel_install = threading.Event()
        self.child: subprocess.Popen | None = None
        self._job_handle = None
        self.log_path = self.home / 'reactive-room-worker.log'
        self.closed = False
        self.root = tk.Tk()
        self.root.title("PROJECTION / REACTIVE ROOM")
        self.root.geometry("760x630")
        self.root.minsize(650, 570)
        self.root.configure(bg="#090d14")
        self.root.option_add("*Font", "Segoe UI 10")
        self.full_stage = tk.BooleanVar(value=False)
        self.mode = tk.StringVar(value="liquid_worlds")
        self.source = tk.StringVar(value="synthetic")
        self.image = tk.StringVar()
        self.camera = tk.StringVar(value="0")
        self.status = tk.StringVar(value="Ready for local setup")
        self.budget_text = f"{self.budget / GIB:.2f} GiB total / {self.worker_budget / GIB:.2f} GiB worker" if self.budget else "unavailable"
        self._build()
        self.root.after(100, self._poll)
        self.root.protocol("WM_DELETE_WINDOW", self.close)

    def _label(self, parent, text: str, size=10, color="#adbccc", bold=False):
        return tk.Label(parent, text=text, bg="#090d14", fg=color, anchor="w",
                        justify="left", font=("Segoe UI", size, "bold" if bold else "normal"))

    def _button(self, parent, text, command, highlight=False):
        btn = tk.Button(parent, text=text, command=command, padx=16, pady=9,
                        bg="#19ddda" if highlight else "#192332",
                        fg="#071018" if highlight else "#f0f7fd",
                        activebackground="#c25bff" if highlight else "#253950",
                        relief="flat", borderwidth=0, cursor="hand2")
        btn.pack(side="left", padx=(0, 10), pady=(6, 0))
        return btn

    def _build(self):
        pad = tk.Frame(self.root, bg="#090d14", padx=25, pady=15)
        pad.pack(fill="both", expand=True)
        self._label(pad, "PROJECTION  /  REACTIVE ROOM", 22, "#49e6ed", True).pack(fill="x")
        self._label(pad, "Make space respond. Local-first depth-aware visual worlds.",
                    11, "#ccd6e1").pack(fill="x", pady=(2, 15))
        sep = tk.Frame(pad, bg="#263a4c", height=1)
        sep.pack(fill="x", pady=8)
        self._label(pad, "01  INSTALLATION", 11, "#eeb7ff", True).pack(fill="x")
        self._label(pad, "Installs Python 3.12 via WinGet when needed, then libraries and Apache-2.0 depth weights.").pack(fill="x")
        self._label(pad, f"RAM ceiling: {self.budget_text}  •  Reserve 2 GiB  •  Maximum 8 GiB",
                    color="#63e7e8", bold=True).pack(fill="x", pady=(5, 0))
        self._label(pad, "Windows enforces a job cap when supported; other systems use an RSS watchdog.",
                    color="#93a8b8").pack(fill="x")
        tk.Checkbutton(
            pad, variable=self.full_stage,
            text="Also install performer tracking, audio, OpenGL, MIDI and OSC tools (larger download)",
            bg="#090d14", fg="#c8d7e2", selectcolor="#172133",
            activebackground="#090d14", activeforeground="#49e6ed"
        ).pack(anchor="w", pady=(2, 1))
        buttons = tk.Frame(pad, bg="#090d14")
        buttons.pack(fill="x", pady=(4, 10))
        self.install_btn = self._button(buttons, "INSTALL / REPAIR DEPENDENCIES", self.install, True)
        self._button(buttons, "OPEN MODEL DIRECTORY", self.open_model_dir)
        ttk.Separator(pad, orient="horizontal").pack(fill="x", pady=12)
        self._label(pad, "02  EXPERIENCE", 11, "#eeb7ff", True).pack(fill="x")
        modes = tk.Frame(pad, bg="#090d14")
        modes.pack(fill="x")
        for value, caption in [("liquid_worlds", "LIQUID WORLDS"),
                               ("spatial_memories", "SPATIAL MEMORIES"),
                               ("human_reactor", "HUMAN REACTOR")]:
            tk.Radiobutton(modes, text=caption, variable=self.mode, value=value,
                           bg="#090d14", fg="#bdeaf4", selectcolor="#172133",
                           activebackground="#090d14", activeforeground="#49e6ed",
                           padx=12).pack(side="left", pady=10)
        self._label(pad, "03  INPUT", 11, "#eeb7ff", True).pack(fill="x")
        sources = tk.Frame(pad, bg="#090d14")
        sources.pack(fill="x")
        for value, caption in [("synthetic", "Synthetic demo"), ("image", "Bedroom photograph"), ("camera", "Live camera")]:
            tk.Radiobutton(sources, text=caption, variable=self.source, value=value,
                           bg="#090d14", fg="#c9d6df", selectcolor="#172133",
                           activebackground="#090d14", activeforeground="#49e6ed").pack(side="left", padx=(0, 18))
        picker = tk.Frame(pad, bg="#090d14")
        picker.pack(fill="x", pady=7)
        tk.Entry(picker, textvariable=self.image, width=53, bg="#121c29",
                 fg="white", insertbackground="white", relief="flat").pack(side="left", ipady=6)
        self._button(picker, "BROWSE PHOTO", self.browse)
        camera = tk.Frame(pad, bg="#090d14")
        camera.pack(fill="x")
        self._label(camera, "Camera index (0 is usually default):").pack(side="left")
        tk.Spinbox(camera, from_=0, to=8, textvariable=self.camera, width=5,
                   bg="#121c29", fg="white", buttonbackground="#263a4c").pack(side="left", padx=10)
        actions = tk.Frame(pad, bg="#090d14")
        actions.pack(fill="x", pady=(15, 4))
        self.start_btn = self._button(actions, "START VISUAL PREVIEW", self.start, True)
        self._button(actions, "STOP / RELEASE CAMERA", self.stop)
        self._button(actions, "OPEN DIAGNOSTICS", self.open_log)
        self._label(pad, "Live preview opens in its own graphics window. Keys 1/2/3 switch modes, ESC exits.",
                    color="#92a5b8").pack(fill="x")
        self._label(pad, "NOT calibrated projector output. Relative depth is not physical 3D geometry.",
                    color="#e9b0e3", bold=True).pack(fill="x", pady=(6, 0))
        self._label(pad, "STATUS", 9, "#7f97ac", True).pack(fill="x", pady=(14, 0))
        self.status_label = self._label(pad, "", 10, "#67ebdb")
        self.status_label.configure(textvariable=self.status, wraplength=660)
        self.status_label.pack(fill="x")

    def browse(self):
        path = filedialog.askopenfilename(filetypes=[("Images", "*.jpg *.jpeg *.png *.webp"), ("All files", "*.*")])
        if path:
            self.image.set(path)
            self.source.set("image")

    def open_log(self):
        chosen = self.home / "installer.log" if self.installing or not self.log_path.is_file() else self.log_path
        if not chosen.is_file():
            messagebox.showinfo("Diagnostics", "No installer or preview log has been created.")
            return
        if sys.platform == "win32":
            os.startfile(str(chosen))
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(chosen)])
        else:
            subprocess.Popen(["xdg-open", str(chosen)])

    def open_model_dir(self):
        self.home.mkdir(parents=True, exist_ok=True)
        folder = self.home / "depth-v2-small"
        folder.mkdir(exist_ok=True)
        if sys.platform == "win32":
            os.startfile(str(folder))
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(folder)])
        else:
            subprocess.Popen(["xdg-open", str(folder)])

    def install(self):
        if self.installing or self.child:
            messagebox.showwarning("Busy", "Stop the preview or existing installation first.")
            return
        if self.worker_budget < GIB:
            messagebox.showerror("Insufficient RAM", "At least 3 GiB physical RAM required for this profile.")
            return
        self.installing = True
        self._cancel_install.clear()
        self.install_btn.configure(state="disabled")
        full_stage = self.full_stage.get()
        def run():
            try:
                install_environment(self.home, lambda s: self.events.put(("status", s)),
                                    full_stage=full_stage, cancel=self._cancel_install)
                self.events.put(("complete", "Dependencies and model installed successfully."))
            except Exception as exc:
                self.events.put(("error", f"Installation failed: {exc}"))
        threading.Thread(target=run, daemon=True).start()

    def start(self):
        if self.installing or self.child:
            return
        if self.worker_budget < GIB:
            messagebox.showerror("RAM budget", "Insufficient RAM after reserving 2 GiB.")
            return
        mode = self.source.get()
        if mode != "synthetic" and not valid_model_dir(self.home / "depth-v2-small"):
            messagebox.showinfo("Install first", "Click INSTALL / REPAIR DEPENDENCIES to download the depth model.")
            return
        py = venv_python(self.home)
        if not py.is_file():
            messagebox.showinfo("Setup needed", "Click INSTALL / REPAIR DEPENDENCIES first.")
            return
        args = [str(py), "-m", "projection_mapping.reactive_room_worker",
                "--mode", self.mode.get(), "--ram-limit-bytes", str(self.worker_budget)]
        if mode == "synthetic":
            args += ["--synthetic"]
        elif mode == "image":
            if not Path(self.image.get()).is_file():
                messagebox.showerror("Missing image", "Choose a valid bedroom photo.")
                return
            args += ["--image", self.image.get(), "--model-dir", str(self.home / "depth-v2-small")]
        else:
            try:
                number = int(self.camera.get())
                if number < 0 or number > 8:
                    raise ValueError
            except ValueError:
                messagebox.showerror("Camera", "Camera index must be between 0 and 8.")
                return
            args += ["--camera", str(number), "--model-dir", str(self.home / "depth-v2-small")]
        env = dict(os.environ, PYTHONPATH=str(application_sources()), TOKENIZERS_PARALLELISM="false",
                   HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
                   OMP_NUM_THREADS="2", OPENBLAS_NUM_THREADS="2", MKL_NUM_THREADS="2",
                   CUDA_VISIBLE_DEVICES="")  # CPU first; avoid silent VRAM overcommit.
        try:
            options = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {"start_new_session": True}
            self.home.mkdir(parents=True, exist_ok=True)
            with self.log_path.open("wb") as log:
                self.child = subprocess.Popen(args, env=env, stdout=log,
                                              stderr=subprocess.STDOUT, **options)
            try:
                self._job_handle = windows_job_memory_cap(self.child.pid, self.worker_budget)
            except (OSError, ValueError):
                self._job_handle = None  # watchdog still active
            protection = ("Windows job hard limit" if self._job_handle is not None
                          else "RSS watchdog")
            self.status.set(f"Running {self.mode.get()} — preview only; {protection}: {self.budget_text}")
        except OSError as exc:
            messagebox.showerror("Launch failed", str(exc))

    def stop(self):
        if not self.child:
            return
        process = self.child
        self.child = None
        if process.poll() is None:
            if os.name == "nt":
                subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5,
                               creationflags=subprocess.CREATE_NO_WINDOW)
            else:
                try:
                    os.killpg(process.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
        if self._job_handle is not None:
            close_handle = ctypes.windll.kernel32.CloseHandle
            close_handle.argtypes = (ctypes.c_void_p,)
            close_handle(self._job_handle)
            self._job_handle = None
        self.status.set("Preview stopped. Camera released.")

    def _poll(self):
        if self.closed:
            return
        try:
            while True:
                kind, message = self.events.get_nowait()
                if kind == "complete":
                    self.installing = False
                    self.install_btn.configure(state="normal")
                    self.status.set(message)
                elif kind == "error":
                    self.installing = False
                    self.install_btn.configure(state="normal")
                    self.status.set(message)
                    messagebox.showerror("Setup failed", message)
                else:
                    self.status.set(message)
        except queue.Empty:
            pass
        if self.child and self.child.poll() is not None:
            code = self.child.returncode
            self.child = None
            if self._job_handle is not None:
                close_handle = ctypes.windll.kernel32.CloseHandle
                close_handle.argtypes = (ctypes.c_void_p,)
                close_handle(self._job_handle)
                self._job_handle = None
            self.status.set("Preview exited" if code == 0 else
                            f"Preview stopped (exit {code}; 72 = RAM limit). Open diagnostics for details.")
        self.root.after(120, self._poll)

    def close(self):
        self._cancel_install.set()
        with _SETUP_LOCK:
            installing_child = _ACTIVE_SETUP_CHILD
        if installing_child is not None:
            try:
                _kill_setup_child(installing_child)
            except (OSError, subprocess.SubprocessError):
                pass
        self.closed = True
        self.stop()
        self.root.destroy()

    def run(self):
        self.root.mainloop()


def main() -> None:
    ReactiveRoomApp().run()


if __name__ == "__main__":
    main()
