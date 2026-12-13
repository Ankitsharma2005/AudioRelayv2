# Audio Relay V2 for Windows

[Download AudioRelayPC-v2.exe](https://github.com/Ankitsharma2005/AudioRelayv2/raw/refs/heads/main/dist/AudioRelayPC-v2.exe) on both Windows PCs. No Python installation is required to run the EXE.

1. On the sender, choose **Share audio**, then **Start sharing**.
2. On each receiver, choose **Listen**, enter the sender's LAN IPv4 address and select **Start listening**.
3. Use **Stop** to end sharing. Allow UDP 4052 on the sender's private network.

Use a trusted LAN. The audio is unencrypted and anyone on the network can join. Both ends must use V2. The older command scripts and Android client below use a different protocol.

## Build V2 on Windows

Run these commands in a Python 3.14 virtual environment from the project root.

```powershell
python -m pip install soundcard==0.4.6 numpy==2.5.5 pyinstaller==6.22.3
python server/test_stream_pcm.py
python -m PyInstaller --onefile --windowed --collect-all soundcard --hidden-import _cffi_backend --name AudioRelayPC-v2 server/desktop.py
```

## Legacy clients and servers

### Stream audio from the pc to the phone
Ultra low latency audio relay

### Build server
```bash
cd server && cargo b -r
```

### Install service
```bash
cargo install --path server
cp server/pcstream.service /etc/systemd/user/pcstream.service
systemctl enable --user pcstream.service
```

### Build android lib
```bash
cd server
cross b -r --target=aarch64-linux-android
```

### Build apk + android lib
```bash
./gradlew build
```

### Multiple phones on a trusted LAN

On Windows with Python installed, run Start-PC-Server.cmd. The first run installs
SoundCard locally. Choose the Windows playback device before starting the server.
Use this repository's PCstream app on each phone on the same Wi-Fi. Turn aptX
off for Windows PCM playback, then broadcast from each phone. Allow inbound
UDP 4052 on the private PC network. Phones receive UDP 4051.

Linux supports PCM or matching aptX settings. Both servers register one listener
per IP. Registration is unauthenticated and persists until the server exits.
Stop the server with Ctrl+C to end sharing and clear all listeners.

### Windows PC to PC
Run Start-PC-Server.cmd on the sending PC. Copy PC-Receiver.zip to each
receiving Windows PC, extract it and run Start-PC-Receiver.cmd. Both PCs
need Python with pip and internet for first-time setup. Enter the sender's
LAN IPv4 shown in the server window. Use the same trusted LAN and allow
UDP 4052 on the sender. PC receivers renew every three seconds and leave
on Ctrl+C or expire after about ten seconds without renewal.

