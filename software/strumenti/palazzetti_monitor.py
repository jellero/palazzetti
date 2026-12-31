"""Monitor passivo del bus seriale Fumis ALPHA (Palazzetti) tramite GL.iNet.

Solo lettura: non trasmette nulla sulla seriale.
Frame osservato (38400 8N1, 11 byte): HDR D0..D7 0x80 CS, CS = somma(HDR..0x80) & 0xFF.
HDR 00/07/09 ripetono lo stesso payload; HDR 04 = contenuto display a 7 segmenti.

Uscite (nella cartella dello script):
  raw_<data>.bin     flusso grezzo
  frames_<data>.csv  ogni payload distinto quando cambia (timestamp, hdr, hex)
"""
import csv, datetime, os, subprocess, sys

HOST = "root@192.168.0.112"
KEY = os.path.expanduser("~/.ssh/palazzetti_glinet")
DEV = "/dev/ttyACM0"
REMOTE = (f"stty -F {DEV} 38400 raw -echo -ixon -ixoff -crtscts cs8 -cstopb "
          f"-parenb -parmrk clocal && exec cat {DEV}")

SEG = {0x3f: "0", 0x06: "1", 0x5b: "2", 0x4f: "3", 0x66: "4", 0x6d: "5", 0x7d: "6",
       0x07: "7", 0x7f: "8", 0x6f: "9", 0x77: "A", 0x7c: "b", 0x39: "C", 0x58: "c",
       0x5e: "d", 0x79: "E", 0x71: "F", 0x3d: "G", 0x76: "H", 0x74: "h", 0x30: "I",
       0x10: "i", 0x1e: "J", 0x38: "L", 0x54: "n", 0x37: "N", 0x5c: "o", 0x3f | 0: "0",
       0x73: "P", 0x67: "q", 0x50: "r", 0x78: "t", 0x3e: "U", 0x1c: "u", 0x6e: "y",
       0x40: "-", 0x08: "_", 0x00: " "}


def seg_text(b):
    return "".join(SEG.get(x & 0x7f, "?") + ("." if x & 0x80 else "") for x in b)


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    raw = open(os.path.join(here, f"raw_{stamp}.bin"), "wb")
    cf = open(os.path.join(here, f"frames_{stamp}.csv"), "w", newline="")
    w = csv.writer(cf)
    w.writerow(["time", "hdr", "payload", "display"])
    cmd = ["ssh", "-i", KEY, "-o", "IdentitiesOnly=yes", "-o", "BatchMode=yes",
           "-o", "HostKeyAlgorithms=+ssh-rsa", "-o", "PubkeyAcceptedAlgorithms=+ssh-rsa",
           "-o", "ServerAliveInterval=15", "-o", "LogLevel=ERROR", HOST, REMOTE]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    buf = bytearray()
    last = {}          # payload key -> last payload (dedup per "tipo")
    disp = None
    n = 0
    print(f"Monitor avviato, log in frames_{stamp}.csv", flush=True)
    while True:
        chunk = p.stdout.read1(4096) if hasattr(p.stdout, "read1") else p.stdout.read(256)
        if not chunk:
            print("Connessione chiusa.", flush=True)
            break
        raw.write(chunk); raw.flush()
        buf += chunk
        i = 0
        while len(buf) - i >= 11:
            f = buf[i:i + 11]
            if f[9] == 0x80 and (sum(f[:10]) & 0xFF) == f[10]:
                hdr, pl = f[0], bytes(f[1:9])
                now = datetime.datetime.now().isoformat(timespec="milliseconds")
                if hdr == 0x04:
                    t = seg_text(pl)
                    if t != disp:
                        disp = t
                        w.writerow([now, "04", pl.hex(" "), t]); cf.flush()
                        print(f"{now}  DISPLAY [{t}]", flush=True)
                elif hdr == 0x00:
                    key = pl[0] if pl[0] not in (0x00, 0x01) else pl[:3]
                    if last.get(key) != pl:
                        last[key] = pl
                        w.writerow([now, "00", pl.hex(" "), ""]); cf.flush()
                        n += 1
                i += 11
            else:
                i += 1
        del buf[:i]


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(0)
