import ctypes
import ipaddress
import queue
import socket
import select
from stream_pcm import Buffer, encode, SIZE
import sys
import threading
import time
import tkinter as tk

import numpy as np
import soundcard as sc


def share(stop, status, speaker):
    source = sc.get_microphone(speaker.id, include_loopback=True)
    peers = {}
    seq = 0
    history = [bytes(SIZE)] * 3
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind(("", 4052))
        sock.setblocking(False)
        with source.recorder(samplerate=48000, channels=2, blocksize=2880) as recorder:
            count = -1
            while not stop.is_set():
                frames = recorder.record(numframes=480)
                now = time.monotonic()
                for _ in range(32):
                    try:
                        msg, peer = sock.recvfrom(65535)
                    except (BlockingIOError, ConnectionResetError):
                        break
                    if msg == b"PCstream v2":
                        peers[peer] = now + 10
                    elif msg == b"PCstream leave":
                        peers.pop(peer, None)
                for peer, expiry in list(peers.items()):
                    if now > expiry:
                        del peers[peer]
                if count != len(peers):
                    count = len(peers)
                    status(f"Sharing   /   {count} connected")
                raw = (np.clip(frames, -1, 1)*32767).astype("<i2").tobytes()
                for packet in encode(raw, seq, history):
                    for peer in peers:
                        try:
                            sock.sendto(packet, peer)
                        except (BlockingIOError, ConnectionResetError):
                            pass
                seq += 3


def render(player, frames):
    # SoundCard 0.4.6 play() releases all available frames even on a short write.
    # Request and release only the frames we actually copy into WASAPI.
    from soundcard.mediafoundation import _ffi
    while len(frames):
        count = min(len(frames), player._render_available_frames())
        if count <= 0:
            time.sleep(.001)
            continue
        data = frames[:count].tobytes()
        dest = player._render_buffer(count)
        _ffi.memmove(dest[0], data, len(data))
        player._render_release(count)
        frames = frames[count:]


def listen(stop, status, speaker, host):
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 262144)
        sock.connect((host, 4052))
        sock.setblocking(False)
        with speaker.player(samplerate=48000, channels=2, blocksize=2400) as player:
            buf = Buffer()
            next_join = 0
            active = False
            status("Waiting for updated sender at " + host)
            try:
                while not stop.is_set():
                    if time.monotonic() >= next_join:
                        sock.send(b"PCstream v2")
                        next_join = time.monotonic() + 3
                    if buf.cursor is None:
                        select.select([sock], [], [], .1)
                    for _ in range(128):
                        try:
                            buf.add(sock.recv(65535))
                        except (BlockingIOError, ConnectionResetError):
                            break
                    if buf.cursor is None:
                        continue
                    if not active:
                        status("Listening to " + host)
                        active = True
                    render(player, buf.read())
                    if buf.cursor > buf.latest + 1:
                        buf = Buffer()
                        active = False
                        status("Buffering audio...")
            finally:
                sock.send(b"PCstream leave")


def run(host, stop, events):
    ole = ctypes.windll.ole32
    result = ole.CoInitializeEx(None, 0)
    try:
        speaker = sc.default_speaker()
        if host:
            listen(stop, events.put, speaker, host)
        else:
            share(stop, events.put, speaker)
        events.put("Stopped")
    except Exception as exc:
        events.put(str(exc))
    finally:
        if result >= 0:
            ole.CoUninitialize()
        events.put(None)


def main():
    ctypes.windll.user32.SetProcessDPIAware()
    root = tk.Tk()
    root.title("Audio Relay  /  PC  v2")
    bg, panel, mint, white = "#101622", "#212d40", "#65e7bf", "#f1f6fe"
    root.configure(bg=bg, padx=32, pady=26)
    root.option_add("*Font", "{Segoe UI} 11")
    root.resizable(False, False)
    events = queue.Queue()
    stop = threading.Event()
    mode = tk.StringVar(value="Share audio")
    def label(title, color=white, size=11):
        item = tk.Label(root, text=title, fg=color, bg=bg, anchor="w",
                        font=("Segoe UI", size), wraplength=440, justify="left")
        item.pack(fill="x", pady=4)
        return item

    label("PC v2   /   STEREO    •    48 kHz", mint, 10)
    label("Audio Relay", white, 24)
    bar = tk.Frame(root, bg=bg)
    bar.pack(fill="x", pady=16)
    tabs = []
    def refresh():
        sharing = mode.get() == "Share audio"
        for tab in tabs:
            tab.config(bg=panel if tab["text"] == mode.get() else bg,
                       fg=mint if tab["text"] == mode.get() else white)
        hint.config(text="This PC's IPv4 address" if sharing else "Sending PC's IPv4 address")
        entry.config(state="normal")
        entry.delete(0, "end")
        if sharing:
            entry.insert(0, "    /    ".join(sorted(set(socket.gethostbyname_ex(socket.gethostname())[2]))))
            entry.config(state="readonly")
        else:
            entry.focus_set()
        action.config(text="Start sharing" if sharing else "Start listening")
        status.config(text="Ready")

    for name in ("Share audio", "Listen"):
        tab = tk.Button(bar, text=name, width=21, relief="flat", pady=9, cursor="hand2",
                        command=lambda n=name: (mode.set(n), refresh()))
        tab.pack(side="left", expand=True, fill="x")
        tabs.append(tab)
    hint = label("")
    entry = tk.Entry(root, width=36, font=("Consolas", 13), bg=panel, readonlybackground=panel,
                     fg=white, insertbackground=mint, relief="flat")
    entry.pack(fill="x", ipady=10)
    status = label("Ready", mint)
    def toggle():
        if action["text"] == "Stop":
            stop.set()
            action.config(state="disabled")
            status.config(text="Stopping...")
            return
        host = None
        if mode.get() == "Listen":
            try:
                host = str(ipaddress.IPv4Address(entry.get().strip()))
            except ValueError:
                status.config(text="Enter an IPv4 address, e.g. 192.168.1.10")
                return
        for tab in tabs:
            tab.config(state="disabled")
        entry.config(state="readonly")
        action.config(text="Stop")
        status.config(text="Starting...")
        stop.clear()
        threading.Thread(target=run, args=(host, stop, events), daemon=True).start()

    action = tk.Button(root, bg=mint, fg=bg, relief="flat", pady=10, cursor="hand2",
                       font=("Segoe UI", 12, "bold"), command=toggle)
    action.pack(fill="x", pady=12)
    label("Use a trusted LAN. Anyone on it can join and hear all PC audio while sharing.", "#adbbcf", 10)
    def poll():
        while not events.empty():
            value = events.get()
            if value is None:
                for tab in tabs:
                    tab.config(state="normal")
                sharing = mode.get() == "Share audio"
                action.config(state="normal", text="Start sharing" if sharing else "Start listening")
                if not sharing:
                    entry.config(state="normal")
            else:
                status.config(text=value)
        root.after(100, poll)
    refresh()
    poll()
    if "--self-test" in sys.argv:
        root.withdraw()
        tabs[1].invoke()
        assert mode.get() == "Listen"
        tabs[0].invoke()
        assert sc.default_speaker()
        root.destroy()
        return
    root.mainloop()


if __name__ == "__main__":
    main()
