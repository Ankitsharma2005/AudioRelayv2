"""Play PCM from a Windows PCstream server."""
import socket
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).with_name(".winlibs")))


def receive(sock, play):
    next_join = 0
    connected = False
    sock.settimeout(0.5)
    try:
        while True:
            if time.monotonic() >= next_join:
                sock.send(b"PCstream join")
                next_join = time.monotonic() + 3
            try:
                packet = sock.recv(65535)
            except (socket.timeout, ConnectionResetError):
                if connected:
                    print("Waiting for audio...")
                    connected = False
                continue
            if len(packet) == 2048:
                if not connected:
                    print("Receiving audio")
                    connected = True
                play(packet)
    finally:
        sock.send(b"PCstream leave")


def main():
    import numpy as np
    import soundcard as sc

    host = input("Enter sending PC's IPv4 address: ").strip()
    if not host:
        return
    speaker = sc.default_speaker()
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.connect((host, 4052))
        print(f"Waiting for {host}. Output: {speaker.name}. Ctrl+C to stop.")
        with speaker.player(samplerate=48000, channels=2, blocksize=1024) as player:
            def play(packet):
                frames = np.frombuffer(packet, dtype="<i2").reshape(-1, 2)
                player.play(frames.astype(np.float32) / 32768)

            receive(sock, play)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
