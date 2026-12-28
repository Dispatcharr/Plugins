"""Background audio for the channel: a radio stream, or files from the music folder. Silence otherwise."""
import logging
import os
import queue
import random
import subprocess
import threading
import time
from collections import deque

import logs

log = logging.getLogger("ffs.music")
FOLDER = os.environ.get("FFS_MUSIC_DIR", "/data/music")
RATE = 48000
CHUNK = RATE // 10 * 4  # a tenth of a second of 16-bit stereo
SILENCE = bytes(CHUNK)
AUDIO = (".mp3", ".m4a", ".aac", ".flac", ".ogg", ".opus", ".wav")


def tracks(source):
    """What to play for a setting: one stream address, or files inside the music folder."""
    source = (source or "").strip()
    if not source:
        return []
    if source.lower().startswith(("http://", "https://")):
        return [source]
    root = os.path.realpath(FOLDER)
    path = os.path.realpath(os.path.join(root, source))
    if path != root and not path.startswith(root + os.sep):
        log.warning("music: %r is outside the music folder, so it is not played", source)
        return []
    if os.path.isfile(path):
        return [path]
    found = []
    for here, _, names in os.walk(path):
        for n in names:
            file = os.path.join(here, n)
            if n.lower().endswith(AUDIO) and os.path.realpath(file).startswith(root + os.sep):  # no links out
                found.append(file)
    random.shuffle(found)
    return found


def decoder(track, volume):
    if track.lower().startswith(("http://", "https://")):
        opts = ["-protocol_whitelist", "http,https,tcp,tls,crypto", "-rw_timeout", "15000000",
                "-reconnect", "1", "-reconnect_streamed", "1", "-reconnect_delay_max", "5"]
    else:
        opts = ["-protocol_whitelist", "file"]
    return ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin"] + opts + [
        "-i", track, "-vn", "-af", "volume=%.2f" % (volume / 100.0),
        "-f", "s16le", "-ar", str(RATE), "-ac", "2", "pipe:1"]


class Player:
    """Writes sound to fd in real time until stop(). A dead source turns into silence, never a stall."""

    def __init__(self, fd, source, volume):
        self.fd, self.source, self.volume = fd, source, max(0, min(100, volume))
        self.done = threading.Event()
        self.chunks = queue.Queue(maxsize=20)
        self.proc = None
        self.reported = set()
        threading.Thread(target=self._read, daemon=True).start()
        threading.Thread(target=self._write, daemon=True).start()

    def _read(self):
        while not self.done.is_set():
            heard = False
            playlist = tracks(self.source)
            if self.source and not playlist:
                self._once("empty", "music: nothing playable for %r", logs.scrub(self.source))
            elif playlist:
                log.debug("music: %d track(s) to play", len(playlist))
            for track in playlist:
                if self.done.is_set():
                    return
                name = logs.host(track) if "://" in track else os.path.basename(track)
                try:
                    self.proc = subprocess.Popen(decoder(track, self.volume), stdout=subprocess.PIPE,
                                                 stderr=subprocess.PIPE)
                except OSError:
                    log.exception("music: could not start ffmpeg")
                    break
                errors = deque(maxlen=3)  # drained as it comes, so a chatty decoder can never block
                reader = threading.Thread(target=errors.extend, args=(self.proc.stderr,), daemon=True)
                reader.start()
                got = False
                while not self.done.is_set():
                    data = self.proc.stdout.read(CHUNK)
                    if not data:
                        break
                    heard = got = True
                    while not self.done.is_set():
                        try:
                            self.chunks.put(data.ljust(CHUNK, b"\0"), timeout=0.5)
                            break
                        except queue.Full:
                            pass
                self.proc.kill()
                self.proc.wait()
                reader.join(timeout=2)
                if not got and not self.done.is_set():
                    why = " / ".join(line.decode("utf-8", "replace").strip() for line in errors)
                    self._once(name, "music: could not play %s: %s", name, logs.scrub(why) or "no audio")
            if not heard:  # nothing playable: try again shortly (new files, stream back up)
                self.done.wait(10)

    def _once(self, key, *message):
        if key not in self.reported:
            self.reported.add(key)
            log.warning(*message)

    def _write(self):
        start, n = time.monotonic(), 0
        try:
            with os.fdopen(self.fd, "wb", buffering=0) as out:
                while not self.done.is_set():
                    try:
                        data = self.chunks.get_nowait()
                    except queue.Empty:
                        data = SILENCE
                    view = memoryview(data)
                    while view:
                        view = view[out.write(view):]
                    n += 1
                    time.sleep(max(0, start + n / 10.0 - time.monotonic()))
        except OSError:
            pass  # the encoder went away with the viewer

    def stop(self):
        self.done.set()
        if self.proc and self.proc.poll() is None:
            self.proc.kill()
