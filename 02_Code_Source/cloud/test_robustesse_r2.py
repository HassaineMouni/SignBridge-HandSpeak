#!/usr/bin/env python3
"""R2 : coupure de l'API Cloud (remise finale).

Un client appelle POST /predict une fois par seconde avec la cle d'API pendant que l'API
est arretee puis relancee. Le script mesure ce que voit le client : reponses reussies,
echecs et leur nature, duree de la coupure, delai de reprise apres le redemarrage.

Il mesure l'API seule. Le repli automatique vers le modele local (backends.py) est le
travail de Samia : ses delais de bascule se mesurent avec son script, pas avec celui-ci.

La cle est lue dans la variable d'environnement API_KEY, sinon dans cloud/.env. Elle n'est
jamais affichee ni ecrite dans les resultats.

Utilisation (dossier 02_Code_Source/cloud, API deja lancee avec docker compose) :
    python test_robustesse_r2.py
    python test_robustesse_r2.py --mode kill        # arret brutal (docker compose kill)
    python test_robustesse_r2.py --before 5 --cut 10 --after 15    # essai court

Aucune dependance : bibliotheque standard seulement.
"""
import argparse
import csv
import json
import os
import shlex
import statistics
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from collections import Counter
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
MESURES = HERE.parent.parent / "03_Simulation" / "mesures"
N_FEAT = 82


def load_key():
    key = os.environ.get("API_KEY", "")
    if key:
        return key
    env = HERE / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            if line.startswith("API_KEY="):
                return line.split("=", 1)[1].strip()
    return ""


def call(url, path, key=None, body=None, timeout=2.0):
    """Renvoie (statut, latence_ms, nom_erreur, corps). statut vaut None s'il n'y a pas de reponse HTTP."""
    t0 = time.perf_counter()
    headers, data, method = {}, None, "GET"
    if body is not None:
        data, method = body.encode("utf-8"), "POST"
        headers = {"Content-Type": "application/json", "X-API-Key": key or ""}
    req = urllib.request.Request(url + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            content = r.read()
            return r.status, (time.perf_counter() - t0) * 1000, "", content
    except urllib.error.HTTPError as e:
        return e.code, (time.perf_counter() - t0) * 1000, "HTTP %d" % e.code, b""
    except urllib.error.URLError as e:
        return None, (time.perf_counter() - t0) * 1000, type(e.reason).__name__, b""
    except Exception as e:  # delai depasse pendant la lecture, connexion coupee...
        return None, (time.perf_counter() - t0) * 1000, type(e).__name__, b""


class Sender(threading.Thread):
    """Envoie une requete par periode ; une requete lente ne decale pas toute la suite."""

    def __init__(self, url, key, body, period, timeout, t0):
        super().__init__(daemon=True)
        self.url, self.key, self.body = url, key, body
        self.period, self.timeout, self.t0 = period, timeout, t0
        self.rows = []  # (t_relatif_s, statut, latence_ms, erreur)
        self.halt = threading.Event()

    def run(self):
        nxt = time.monotonic()
        while not self.halt.is_set():
            ts = time.monotonic() - self.t0
            st, ms, err, _ = call(self.url, "/predict", self.key, self.body, self.timeout)
            self.rows.append((ts, st, ms, err))
            nxt += self.period
            wait = nxt - time.monotonic()
            if wait > 0:
                self.halt.wait(wait)
            else:
                nxt = time.monotonic()  # en retard : on repart de maintenant


def run_cmd(cmd, cwd):
    t_begin = time.monotonic()
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
    return t_begin, time.monotonic(), r.returncode, (r.stderr or "").strip()[-300:]


def median(values):
    return statistics.median(values) if values else None


def fmt(v, unit="", digits=1):
    return "n/a" if v is None else ("%.*f%s" % (digits, v, unit))


def analyse(rows, m):
    """m : t_stop_begin, t_stop_end, t_start_begin, t_start_end (secondes, meme origine que rows)."""
    ok = lambda r: r[1] == 200
    avant = [r for r in rows if r[0] < m["t_stop_begin"]]
    arret = [r for r in rows if m["t_stop_begin"] <= r[0] < m["t_stop_end"]]
    coupure = [r for r in rows if m["t_stop_end"] <= r[0] < m["t_start_begin"]]
    reprise = [r for r in rows if r[0] >= m["t_start_begin"]]
    first_ok = next((r[0] for r in reprise if ok(r)), None)
    first_fail = next((r[0] for r in rows if r[0] >= m["t_stop_begin"] and not ok(r)), None)
    apres = [r for r in rows if first_ok is not None and r[0] >= first_ok]
    pendant_reprise = [r for r in reprise if first_ok is not None and r[0] < first_ok]
    a = {
        "total": len(rows), "ok": sum(1 for r in rows if ok(r)),
        "avant": (len(avant), sum(1 for r in avant if ok(r))),
        "arret": (len(arret), sum(1 for r in arret if ok(r))),
        "coupure": (len(coupure), sum(1 for r in coupure if ok(r))),
        "pendant_reprise": (len(pendant_reprise), sum(1 for r in pendant_reprise if ok(r))),
        "apres": (len(apres), sum(1 for r in apres if ok(r))),
        "codes_coupure": Counter((r[1] if r[1] is not None else r[3]) for r in coupure + pendant_reprise if not ok(r)),
        "reprise_apres_fin_demarrage": None if first_ok is None else first_ok - m["t_start_end"],
        "reprise_apres_debut_demarrage": None if first_ok is None else first_ok - m["t_start_begin"],
        "coupure_vue_client": None if (first_ok is None or first_fail is None) else first_ok - first_fail,
        "lat_avant": median([r[2] for r in avant if ok(r)]),
        "lat_apres": median([r[2] for r in apres if ok(r)]),
        "lat_max": max([r[2] for r in rows if ok(r)], default=None),
    }
    return a


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--url", default="http://localhost:8000")
    p.add_argument("--before", type=float, default=10, help="secondes de fonctionnement normal avant la coupure")
    p.add_argument("--cut", type=float, default=30, help="secondes d'API arretee")
    p.add_argument("--after", type=float, default=30, help="secondes apres la commande de redemarrage")
    p.add_argument("--period", type=float, default=1.0, help="secondes entre deux requetes")
    p.add_argument("--timeout", type=float, default=2.0, help="delai maximal d'une requete (secondes)")
    p.add_argument("--mode", choices=("stop", "kill"), default="stop",
                   help="stop : arret propre ; kill : arret brutal (simule un plantage)")
    p.add_argument("--stop-cmd", help="commande d'arret (essais hors Docker)")
    p.add_argument("--start-cmd", help="commande de demarrage (essais hors Docker)")
    p.add_argument("--no-save", action="store_true", help="n'ecrit aucun fichier de resultats")
    a = p.parse_args()

    key = load_key()
    if not key:
        sys.exit("API_KEY introuvable : definir $env:API_KEY ou creer cloud/.env (voir .env.example).")

    stop_cmd = shlex.split(a.stop_cmd) if a.stop_cmd else ["docker", "compose", a.mode, "api"]
    start_cmd = shlex.split(a.start_cmd) if a.start_cmd else ["docker", "compose", "start", "api"]
    body = json.dumps({"features": [round(i / 100.0, 2) for i in range(N_FEAT)]})

    # Controle avant de commencer : sans cela, un echec de cle ressemblerait a une coupure.
    st, _, err, _ = call(a.url, "/health")
    if st != 200:
        sys.exit("API injoignable sur %s (%s). La lancer avec : docker compose up -d --build" % (a.url, err or st))
    st, _, err, _ = call(a.url, "/predict", key, body, a.timeout)
    if st == 401:
        sys.exit("La cle d'API est refusee (401) : verifier que API_KEY correspond a cloud/.env de l'API lancee.")
    if st != 200:
        sys.exit("/predict ne repond pas 200 avant la coupure (statut %s %s). Corriger avant de mesurer." % (st, err))
    st, _, _, content = call(a.url, "/modele/latest")
    version_avant = json.loads(content).get("version") if st == 200 else None

    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    total = a.before + a.cut + a.after
    print("R2 coupure de l'API (%s), mode %s, %s" % (a.mode, "arret propre" if a.mode == "stop" else "arret brutal", stamp))
    print("Plan : %g s avant, API arretee %g s, %g s apres le redemarrage ; 1 requete toutes les %g s (delai max %g s)"
          % (a.before, a.cut, a.after, a.period, a.timeout))
    print("Duree approximative : %.0f s" % (total + 10), flush=True)

    t0 = time.monotonic()
    sender = Sender(a.url, key, body, a.period, a.timeout, t0)
    sender.start()
    time.sleep(a.before)

    s_begin, s_end, rc_stop, err_stop = run_cmd(stop_cmd, HERE)
    if rc_stop != 0:
        sender.halt.set()
        sys.exit("La commande d'arret a echoue (code %d) : %s" % (rc_stop, err_stop))
    time.sleep(a.cut)
    b_begin, b_end, rc_start, err_start = run_cmd(start_cmd, HERE)
    if rc_start != 0:
        sender.halt.set()
        sys.exit("La commande de demarrage a echoue (code %d) : %s\nL'API est peut-etre restee arretee : "
                 "la relancer a la main avec  docker compose start api" % (rc_start, err_start))
    time.sleep(a.after)
    sender.halt.set()
    sender.join(timeout=a.timeout + 2)

    m = {"t_stop_begin": s_begin - t0, "t_stop_end": s_end - t0,
         "t_start_begin": b_begin - t0, "t_start_end": b_end - t0}
    res = analyse(sender.rows, m)
    st, _, _, content = call(a.url, "/modele/latest")
    version_apres = json.loads(content).get("version") if st == 200 else None

    n, k = res["avant"]
    n2, k2 = res["coupure"]
    n3, k3 = res["arret"]
    n4, k4 = res["pendant_reprise"]
    n5, k5 = res["apres"]
    lines = [
        "R2 coupure de l'API, mode %s (%s)" % (a.mode, stamp),
        "Plan : %g s avant, API arretee %g s, %g s apres ; 1 requete toutes les %g s, delai max %g s"
        % (a.before, a.cut, a.after, a.period, a.timeout),
        "Requetes envoyees : %d ; reussies (200) : %d ; echouees : %d" % (res["total"], res["ok"], res["total"] - res["ok"]),
        "  avant la coupure         : %d requetes, %d reussies" % (n, k),
        "  pendant la commande d'arret : %d requetes, %d reussies" % (n3, k3),
        "  API arretee               : %d requetes, %d reussies (attendu : 0)" % (n2, k2),
        "  du redemarrage a la reprise : %d requetes, %d reussies" % (n4, k4),
        "  apres la reprise          : %d requetes, %d reussies" % (n5, k5),
        "Nature des echecs (API arretee et reprise) : %s"
        % (", ".join("%s x%d" % (c, v) for c, v in res["codes_coupure"].most_common()) or "aucun"),
        "Commande d'arret : %.1f s ; API arretee (fin de l'arret au debut du demarrage) : %.1f s ; commande de demarrage : %.1f s"
        % (s_end - s_begin, b_begin - s_end, b_end - b_begin),
        "Reprise : premiere reponse 200 %s apres la fin de la commande de demarrage (%s apres son debut)"
        % (fmt(res["reprise_apres_fin_demarrage"], " s"), fmt(res["reprise_apres_debut_demarrage"], " s")),
        "Coupure vue par le client (premier echec a la premiere reprise) : %s (resolution : une periode)" % fmt(res["coupure_vue_client"], " s"),
        "Latence de /predict, mediane : %s avant, %s apres la reprise ; maximum : %s"
        % (fmt(res["lat_avant"], " ms"), fmt(res["lat_apres"], " ms"), fmt(res["lat_max"], " ms")),
        "Empreinte du modele (/modele/latest) : avant %s, apres %s -> %s"
        % (version_avant, version_apres, "identique" if version_avant == version_apres else "DIFFERENTE"),
    ]
    warn = []
    if k2 > 0:
        warn.append("ATTENTION : des requetes ont reussi alors que l'API etait arretee : verifier qu'un seul conteneur repond sur ce port.")
    if n > k:
        warn.append("ATTENTION : des echecs avant la coupure : la mesure n'est pas propre, la refaire.")
    if res["reprise_apres_fin_demarrage"] is None:
        warn.append("ATTENTION : l'API n'a jamais repondu 200 apres le redemarrage (--after trop court ou API en panne).")
    if n5 > k5:
        warn.append("ATTENTION : des echecs apres la reprise.")
    text = "\n".join(lines + warn)
    print(text)

    if not a.no_save:
        MESURES.mkdir(parents=True, exist_ok=True)
        with open(MESURES / "r2_resultats.txt", "a", encoding="utf-8") as f:
            f.write(text + "\n\n")
        with open(MESURES / ("r2_requetes_%s.csv" % a.mode), "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["t_s", "statut", "latence_ms", "erreur"])
            for r in sender.rows:
                w.writerow([round(r[0], 3), r[1] if r[1] is not None else "", round(r[2], 1), r[3]])
        print("\nResultats enregistres dans %s" % MESURES)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
