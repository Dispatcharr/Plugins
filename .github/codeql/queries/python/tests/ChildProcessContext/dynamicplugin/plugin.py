import importlib
import subprocess
import sys

subprocess.Popen([sys.executable, "-m", "dynamicplugin.worker.main"])
importlib.import_module("dynamicplugin.worker.main")
