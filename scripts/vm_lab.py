"""VMware Workstation lab runner. No implicit VM selection or login retries."""

import argparse
import datetime
import getpass
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path, PureWindowsPath


def digest(f):
    return hashlib.sha256(Path(f).read_bytes()).hexdigest()


def check(condition, msg):
    if not condition:
        raise ValueError(msg)


def archive(source, root, chapter, step, label):
    from PIL import Image

    check(
        1 <= chapter <= 999 and re.fullmatch(r"[0-9]{1,3}[a-z]?", step),
        "chapter/step invalid",
    )
    check(
        0 < len(label) <= 80 and not re.search(r'[<>:"/\\|?*\x00-\x1f]', label),
        "invalid label",
    )
    with Image.open(source) as im:
        fmt = {"PNG": "png", "JPEG": "jpg", "BMP": "bmp"}.get(im.format)
        check(fmt, "use a PNG, BMP or JPEG original")
        width, height = im.size
        im.verify()
    with Image.open(source) as im:
        im.load()
    dest = root / "04 实验截图" / f"实验{chapter:02d}"
    dest.mkdir(parents=True, exist_ok=True)
    step = re.sub(r"^\d+", lambda m: m.group().zfill(2), step)
    f = dest / f"实验{chapter:02d}_{step}_{label}.{fmt}"
    with f.open("xb") as out, open(source, "rb") as inp:
        shutil.copyfileobj(inp, out)
    check(digest(source) == digest(f), "archive mismatch")
    row = {
        "file": f.name,
        "sha256": digest(f),
        "width": width,
        "height": height,
        "archived": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
    }
    with (dest / "index.jsonl").open("a", encoding="utf-8") as out:
        out.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f)
    return f


def locate():
    exe = os.getenv("VMRUN")
    if not exe and os.name != "nt":
        exe = shutil.which("vmrun")
    if not exe and os.name == "nt":
        import winreg

        for key in [
            r"SOFTWARE\WOW6432Node\VMware, Inc.\VMware Workstation",
            r"SOFTWARE\VMware, Inc.\VMware Workstation",
        ]:
            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key) as reg:
                    path = (
                        Path(winreg.QueryValueEx(reg, "InstallPath")[0]) / "vmrun.exe"
                    )
                    if path.is_file():
                        return str(path)
            except OSError:
                pass
    if not exe and os.name == "nt":
        # Do not use executables from an untrusted working directory.
        for directory in os.get_exec_path():
            if (
                Path(directory).is_absolute()
                and Path(directory).resolve() != Path.cwd().resolve()
            ):
                candidate = Path(directory) / "vmrun.exe"
                if candidate.is_file():
                    return str(candidate)
    check(
        exe and Path(exe).is_absolute() and Path(exe).is_file(),
        "Set VMRUN to the trusted vmrun executable",
    )
    return exe


class VM:
    def __init__(self, vmx, timeout):
        self.exe = locate()
        self.vmx = vmx
        self.timeout = timeout
        self.auth = []

    def call(self, op, *args):
        cmd = [self.exe, "-T", "ws", *self.auth, op]
        if op != "list":
            cmd.append(str(self.vmx))
        cmd.extend(map(str, args))
        env = os.environ.copy()
        env.pop("VM_LAB_PASSWORD", None)
        try:
            p = subprocess.run(
                cmd, check=False, capture_output=True, timeout=self.timeout, env=env
            )
        except subprocess.TimeoutExpired:
            raise ValueError(
                op + " timed out. Inspect guest state before retrying."
            ) from None
        except OSError as ex:
            raise ValueError(op + " failed to launch: " + str(ex.strerror)) from None
        raw = p.stdout + p.stderr
        try:
            msg = raw.decode("utf-8").strip()
        except UnicodeDecodeError:
            msg = raw.decode(
                "mbcs" if os.name == "nt" else "latin1", errors="replace"
            ).strip()
        if self.auth:
            msg = msg.replace(self.auth[-1], "[redacted]")
        if (
            op == "fileExistsInGuest"
            and msg.lower().rstrip(".") == "the file does not exist"
        ):
            return msg
        check(not p.returncode, op + " failed: " + msg[:500])
        return msg

    def running(self):
        text = self.call("list")
        if not self.vmx:
            print(text)
            return
        check(self.vmx.is_file() and self.vmx.suffix.lower() == ".vmx", "invalid .vmx")
        check(
            any(
                Path(s.strip()).resolve() == self.vmx.resolve()
                for s in text.splitlines()
                if s.lower().strip().endswith(".vmx")
            ),
            "VM is not listed as running",
        )

    def login(self, user):
        check(user, "specify --user for guest operation")
        secret = os.environ.pop("VM_LAB_PASSWORD", None)
        if not secret and sys.stdin.isatty():
            secret = getpass.getpass("Guest password: ")
        check(
            secret,
            "Provide guest credentials via a local interactive prompt or authorized secret injection",
        )
        self.auth = ["-gu", user, "-gp", secret]


def batch(vm, src, outdir, guestroot, files):
    check(src.suffix.lower() == ".cmd" and src.is_file(), "expected reviewed .cmd")
    check(
        re.fullmatch(r"[A-Za-z]:\\[A-Za-z0-9_\\-]+", guestroot)
        and ".." not in guestroot,
        "use simple absolute guest folder without spaces",
    )
    token = "lab_" + uuid.uuid4().hex[:12]
    folder = PureWindowsPath(guestroot) / token
    items = {p.name.lower() for p in files}
    check(
        len(items) == len(files)
        and not items.intersection({"run.cmd", "job.cmd", "rc.txt", "run.log"}),
        "duplicate or reserved input name",
    )
    check(all(p.is_file() for p in files), "missing stage input")
    out = outdir / token
    out.mkdir(parents=True, exist_ok=False)
    print("Guest:", folder, "Host:", out, flush=True)
    wrapper = out / "run.cmd"
    wrapper.write_bytes(
        (
            '@echo off\r\ncd /d "' + str(folder) + '" || exit /b 90\r\n'
            "cmd.exe /d /c job.cmd >run.log 2>&1\r\necho %errorlevel%>rc.txt\r\nexit /b 0\r\n"
        ).encode("ascii")
    )
    vm.call("createDirectoryInGuest", folder)
    for f, n in [(src, "job.cmd"), (wrapper, "run.cmd")] + [(p, p.name) for p in files]:
        vm.call("copyFileFromHostToGuest", f, folder / n)
    vm.call(
        "runProgramInGuest",
        r"C:\Windows\System32\cmd.exe",
        "/d",
        "/c",
        folder / "run.cmd",
    )
    for name in ("run.log", "rc.txt"):
        vm.call("copyFileFromGuestToHost", folder / name, out / name)
    check(
        (out / "rc.txt").read_text("ascii").strip() == "0",
        "guest returned failure; review run.log",
    )
    print("Guest exit 0. Check actual results in", out / "run.log")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--vmx", type=Path)
    p.add_argument("--timeout", type=int, default=120)
    p.add_argument("--user")
    sub = p.add_subparsers(dest="op", required=True)
    for cmd in ("list", "status", "login-check"):
        sub.add_parser(cmd)
    for cmd in ("capture", "archive"):
        q = sub.add_parser(cmd)
        q.add_argument("root", type=Path)
        q.add_argument("chapter", type=int)
        q.add_argument("step")
        q.add_argument("label")
        if cmd == "archive":
            q.add_argument("image", type=Path)
    for cmd in ("push", "pull"):
        q = sub.add_parser(cmd)
        q.add_argument("local", type=Path)
        q.add_argument("remote")
    q = sub.add_parser("batch")
    q.add_argument("source", type=Path)
    q.add_argument("out", type=Path)
    q.add_argument("--guest-root", default=r"C:\Windows\Temp")
    q.add_argument("--include", type=Path, action="append", default=[])
    q = sub.add_parser("launch")
    q.add_argument("program")
    q.add_argument("args", nargs=argparse.REMAINDER)
    a = p.parse_args()
    if a.op == "archive":
        archive(a.image, a.root, a.chapter, a.step, a.label)
        return
    check(a.op == "list" or a.vmx, "specify --vmx")
    check(a.timeout > 0, "timeout must be positive")
    vm = VM(None if a.op == "list" else a.vmx.resolve(), a.timeout)
    vm.running()
    if a.op == "list":
        return
    status = vm.call("checkToolsState")
    if a.op == "status":
        print(a.vmx, "Tools:", status)
        return
    check(status.lower() == "running", "VMware Tools unavailable: " + status)
    vm.login(a.user)
    if a.op == "login-check":
        vm.call("listProcessesInGuest")
        print("Guest authentication OK")
    elif a.op == "capture":
        with tempfile.TemporaryDirectory() as folder:
            img = Path(folder) / "screen.png"
            vm.call("captureScreen", img)
            archive(img, a.root, a.chapter, a.step, a.label)
    elif a.op == "batch":
        batch(vm, a.source, a.out, a.guest_root, a.include)
    elif a.op == "launch":
        check(PureWindowsPath(a.program).is_absolute(), "use absolute guest executable")
        vm.call(
            "runProgramInGuest",
            "-interactive",
            "-activeWindow",
            "-noWait",
            a.program,
            *a.args,
        )
        print("Dispatched. Verify the foreground window before further input.")
    else:
        check(PureWindowsPath(a.remote).is_absolute(), "use absolute guest path")
        if a.op == "pull":
            check(not a.local.exists(), "local destination exists")
            vm.call("copyFileFromGuestToHost", a.remote, a.local)
        else:
            check(a.local.is_file(), "missing source")
            state = vm.call("fileExistsInGuest", a.remote)
            check(
                state.strip().lower().rstrip(".") == "the file does not exist",
                "destination exists or ambiguous: " + state,
            )
            vm.call("copyFileFromHostToGuest", a.local, a.remote)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as e:
        sys.exit(str(e))
