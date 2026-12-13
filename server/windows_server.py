"""Relay Windows playback to PCs and PCstream phones on a trusted LAN."""
import socket
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).with_name(".winlibs")))


def register(sock, listeners):
    while True:
        try:
            message, peer = sock.recvfrom(64)
        except socket.timeout:
            for address, expiry in listeners.copy().items():
                if expiry < time.monotonic():
                    del listeners[address]
            continue
        except ConnectionResetError:
            continue
        ip = peer[0]
        target = (ip, 4051)
        if message == b"PCstream join":
            target = peer
            expiry = time.monotonic() + 10
        elif message == b"PCstream leave":
            listeners.pop(peer, None)
            continue
        elif message == b"Iam a server":
            expiry = float("inf")
        else:
            continue
        if target not in listeners:
            print(f"Joined {ip}")
        listeners[target] = expiry


def broadcast(sock, listeners, packet):
    for target in listeners.copy():
        try:
            sock.sendto(packet, target)
        except OSError as error:
            print(f"Send failed for {target}: {error}")


def main():
    import numpy as np
    import soundcard as sc

    speaker = sc.default_speaker()
    source = sc.get_microphone(speaker.id, include_loopback=True)
    listeners = {}
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as control:
        control.bind(("", 4052))
        control.settimeout(0.5)
        print("Trusted networks only. Registered devices receive all PC audio.")
        print("Server IPv4:", *sorted(set(socket.gethostbyname_ex(socket.gethostname())[2])))
        print(f"Output: {speaker.name}. Disable aptX on each phone. Ctrl+C stops sharing.")
        threading.Thread(target=register, args=(control, listeners), daemon=True).start()
        with source.recorder(samplerate=48000, channels=2, blocksize=512) as recorder:
            while True:
                frames = recorder.record(numframes=512)
                if listeners:
                    packet = (np.clip(frames, -1, 1) * 32767).astype("<i2").tobytes()
                    broadcast(control, listeners, packet)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
