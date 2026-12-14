"""The bubblewrap command a builder tool runs in.

Visible: the system (read-only), the tool, a throw-away home, the run's workspace (its .git read-only) and the model
socket. No network.
"""
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
HOME = "/home/builder"


def command(workspace: Path, home: Path, socket_dir: Path, argv: list[str], extra_ro: list[Path] = ()) -> list[str]:
    cmd = ["bwrap", "--unshare-all", "--die-with-parent", "--new-session", "--clearenv",
           "--ro-bind", "/usr", "/usr",
           "--symlink", "usr/bin", "/bin", "--symlink", "usr/bin", "/sbin",
           "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib64", "/lib64"]
    for path in ("/etc/ssl", "/etc/ca-certificates", "/etc/ld.so.cache", "/etc/alternatives"):
        cmd += ["--ro-bind-try", path, path]
    cmd += ["--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp",
            "--bind", str(home), HOME,
            "--bind", str(workspace), "/work"]
    if (workspace / ".git").is_dir():
        cmd += ["--ro-bind", str(workspace / ".git"), "/work/.git"]
    for path in extra_ro:
        cmd += ["--ro-bind", str(path), str(path)]
    cmd += ["--ro-bind", str(HERE / "inside.py"), "/opt/harness/inside.py",
            "--ro-bind", str(socket_dir), "/run/harness",
            "--setenv", "HOME", HOME, "--setenv", "PATH", "/usr/bin", "--setenv", "LANG", "C.UTF-8",
            "--chdir", "/work", "--", shutil.which("python3", path="/usr/bin"), "/opt/harness/inside.py"]
    return cmd + argv
