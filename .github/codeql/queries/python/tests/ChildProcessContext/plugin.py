import subprocess
import sys
import shutil
from .worker import shared

def start():
    cmd = [sys.executable, "-m", "worker.main"]
    cmd += ["--example"]
    return subprocess.Popen(cmd)

def not_python():
    return subprocess.Popen(["ffmpeg", "-m", "notpython.main"])

def shell_command():
    return subprocess.Popen([sys.executable, "-m", "shellworker.main"], shell=True)

class Plugin:
    def _python_interpreter(self):
        return sys.executable

    def start(self):
        return subprocess.Popen([self._python_interpreter(), "-m", "helperworker.main"])

    def resolve_python(self):
        candidates = [sys.executable, "python3", "python"]
        for candidate in candidates:
            found = shutil.which(candidate)
            if found:
                return found
        raise RuntimeError("No interpreter")

    def start_resolved(self):
        return subprocess.Popen([self.resolve_python(), "-m", "resolverworker.main"])

    def _other_interpreter(self):
        return "ffmpeg"

    def start_unknown(self):
        return subprocess.Popen([self._other_interpreter(), "-m", "unknownworker.main"])
