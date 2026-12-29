import os
import shutil
from pathlib import Path

with open("/data/logos/image.png", "rb") as source:
    source.read()
shutil.copyfile("/data/logos/source.png", "/tmp/destination.png")
os.makedirs("/data/logos-old", exist_ok=True)
os.makedirs("/data/logos/../private", exist_ok=True)
os.makedirs(os.path.join("/data/logos", "/tmp/private"), exist_ok=True)
os.makedirs(os.path.join("/data/logos", user_path), exist_ok=True)
with open(context["data_dir"] + "/output", "w") as output:
    output.write("private")
Path("/data/logos/image.png").open("rb")
Path("/data/logos/image.png").read_bytes()

CHANGED_ROOT = "/data/logos"
CHANGED_ROOT = "/tmp"

def use_changed_root():
    os.makedirs(CHANGED_ROOT, exist_ok=True)
