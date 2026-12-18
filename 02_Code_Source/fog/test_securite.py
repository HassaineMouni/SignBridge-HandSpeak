"""Tests de securite du broker Mosquitto (Jalon 3). Aucun mot de passe n'est affiche."""
import subprocess
import time
import uuid
from datetime import datetime
from pathlib import Path

FOG = Path(__file__).resolve().parent
PREUVES = FOG.parent.parent / "03_Simulation" / "preuves"
PREFIX = "m2i2a/equipe26/"
BASE = ["docker", "compose", "exec", "-T", "mosquitto"]


def load_passwords():
    pw = {}
    path = FOG / "config" / "passwords.local.txt"
    for line in path.read_text(encoding="utf-8").splitlines():
        if " : " in line:
            user, secret = line.split(" : ", 1)
            pw[user.strip()] = secret.strip()
    return pw


def pub(user, secret, topic, msg):
    cmd = BASE + ["mosquitto_pub"]
    if user:
        cmd += ["-u", user, "-P", secret]
    cmd += ["-t", PREFIX + topic, "-m", msg]
    return subprocess.run(cmd, cwd=FOG, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=30)


def listen(user, secret, topic, seconds):
    cmd = BASE + ["mosquitto_sub", "-u", user, "-P", secret,
                  "-t", PREFIX + topic, "-v", "-W", str(seconds)]
    return subprocess.Popen(cmd, cwd=FOG, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True,
                            encoding="utf-8", errors="replace")


def test_good_login(pw):
    r = pub("esp32", pw["esp32"], "edge/alert", "securite-connexion-ok")
    return r.returncode == 0, "code retour %d (0 = accepte)" % r.returncode


def test_wrong_password(pw):
    r = pub("esp32", "mauvais-mot-de-passe", "edge/alert", "x")
    refused = r.returncode != 0 and "not authorised" in (r.stdout + r.stderr)
    return refused, "connexion refusee" if refused else "connexion NON refusee"


def test_anonymous(pw):
    r = pub(None, None, "edge/alert", "x")
    refused = r.returncode != 0 and "not authorised" in (r.stdout + r.stderr)
    return refused, "connexion refusee" if refused else "connexion NON refusee"


def test_forbidden_publish(pw):
    tag = uuid.uuid4().hex[:8]
    bad, good = "esp32-interdit-" + tag, "vision-autorise-" + tag
    p = listen("nodered", pw["nodered"], "#", 16)
    time.sleep(6)
    pub("esp32", pw["esp32"], "fog/word", bad)
    pub("vision", pw["vision"], "fog/word", good)
    out, _ = p.communicate()
    ok = (good in out) and (bad not in out)
    return ok, "temoin recu: %s, message interdit recu: %s" % (
        "oui" if good in out else "non", "oui" if bad in out else "non")


def test_forbidden_subscribe(pw):
    tag = uuid.uuid4().hex[:8]
    msg = "alerte-acl-" + tag
    pv = listen("vision", pw["vision"], "edge/alert", 16)
    pn = listen("nodered", pw["nodered"], "edge/alert", 16)
    time.sleep(6)
    pub("esp32", pw["esp32"], "edge/alert", msg)
    out_v, err_v = pv.communicate()
    out_n, _ = pn.communicate()
    connected = "not authorised" not in err_v
    ok = (msg in out_n) and (msg not in out_v) and connected
    return ok, "nodered (autorise) recoit: %s, vision (interdit) recoit: %s, vision connecte: %s" % (
        "oui" if msg in out_n else "non", "oui" if msg in out_v else "non",
        "oui" if connected else "non")


TESTS = [
    ("1. Bon identifiant et bon mot de passe", test_good_login),
    ("2. Mauvais mot de passe", test_wrong_password),
    ("3. Connexion anonyme", test_anonymous),
    ("4. Publication interdite (esp32 vers fog/word)", test_forbidden_publish),
    ("5. Abonnement interdit (vision vers edge/alert)", test_forbidden_subscribe),
]


def main():
    pw = load_passwords()
    lines = ["Tests de securite du broker - %s" % datetime.now().strftime("%Y-%m-%d %H:%M:%S")]
    failed = 0
    for name, fn in TESTS:
        try:
            ok, detail = fn(pw)
        except Exception as e:
            ok, detail = False, "erreur: %s" % type(e).__name__
        failed += 0 if ok else 1
        line = "%s : %s - %s" % (name, "PASS" if ok else "FAIL", detail)
        print(line)
        lines.append(line)
    lines.append("Resultat : %d/%d reussis" % (len(TESTS) - failed, len(TESTS)))
    print(lines[-1])
    PREUVES.mkdir(parents=True, exist_ok=True)
    (PREUVES / "resultat_test_securite.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
