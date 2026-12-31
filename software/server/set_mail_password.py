"""Chiede la password della casella email e la salva in /etc/caldaia/caldaia.ini, poi riavvia il servizio."""
import getpass, re, subprocess
p = "/etc/caldaia/caldaia.ini"
pw = getpass.getpass("Password di info@jdevpro.it: ")
if not pw:
    raise SystemExit("Nessuna password inserita, niente modificato.")
s = open(p).read()
s = re.sub(r"(?m)^password = .*$", lambda m: "password = " + pw.replace("%", "%%"), s)
open(p, "w").write(s)
subprocess.run(["systemctl", "restart", "caldaia"], check=True)
print("Password salvata, servizio riavviato.")
