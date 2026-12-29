import os
import shutil
from pathlib import Path

root = "/data/logos"
os.makedirs(root, exist_ok=True)
target = os.path.join(root, "team.png")
shutil.copyfile("source", target)
with open("/data/m3us/list.m3u", "w") as output:
    output.write("entry")
with open("/data/epgs/guide.xml", mode="ab") as output:
    output.write(b"entry")
Path("/data/logos/team.png").write_bytes(b"image")
Path("/data/epgs/nested").mkdir()

LOGO_DIR = "/data/logos"

def setup_logo():
    path = os.path.join(LOGO_DIR, "fantasy_scoreboard_goalposts.png")
    os.makedirs(LOGO_DIR, exist_ok=True)
    shutil.copyfile("source.png", path)
