"""R1 : coupure du broker securise pendant que vision publie un mot par seconde (Jalon 4 / fiche finale).

Un publieur (utilisateur vision) envoie un message numerote par seconde sur fog/word ;
un abonne (utilisateur tts) les compte. Le script coupe le broker (docker compose stop),
le relance apres --cut secondes, puis compare publies, recus, perdus, doublons et
temps de reconnexion. A lancer une fois avec --qos 0 et une fois avec --qos 1.

Les mots de passe sont lus dans config/passwords.local.txt (jamais affiches).
"""
import argparse
import csv
import json
import subprocess
import threading
import time
from pathlib import Path

import paho.mqtt.client as mqtt

FOG = Path(__file__).resolve().parent
TOPIC = "m2i2a/equipe26/fog/word"


def load_pw(path):
    pw = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if " : " in line:
            u, s = line.split(" : ", 1)
            pw[u.strip()] = s.strip()
    return pw


def make_client(cid, user, secret, delay):
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=cid, clean_session=False)
    c.username_pw_set(user, secret)
    c.reconnect_delay_set(min_delay=delay, max_delay=delay)
    return c


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--qos", type=int, choices=(0, 1), required=True)
    ap.add_argument("--before", type=int, default=15, help="secondes avant la coupure")
    ap.add_argument("--cut", type=int, default=30, help="duree de la coupure (s)")
    ap.add_argument("--after", type=int, default=30, help="secondes apres le redemarrage")
    ap.add_argument("--drain", type=int, default=10, help="attente finale des messages en retard (s)")
    ap.add_argument("--host", default="localhost")
    ap.add_argument("--port", type=int, default=1883)
    ap.add_argument("--reconnect-delay", type=int, default=1, help="delai de reconnexion automatique (s)")
    ap.add_argument("--pw-file", default=str(FOG / "config" / "passwords.local.txt"))
    ap.add_argument("--stop-cmd", default="docker compose stop mosquitto")
    ap.add_argument("--start-cmd", default="docker compose start mosquitto")
    ap.add_argument("--out", default=str(FOG.parent.parent / "03_Simulation" / "mesures"))
    a = ap.parse_args()

    pw = load_pw(a.pw_file)
    total = a.before + a.cut + a.after
    ev = []                       # evenements (t epoch, texte)
    received = {}                 # n -> liste de temps de reception
    sent = {}                     # n -> (t envoi, rc)
    conn = {"pub": [], "sub": []}  # temps des connexions reussies
    lock = threading.Lock()

    def log(txt):
        with lock:
            ev.append((time.time(), txt))

    sub = make_client("r1-sub-q%d" % a.qos, "tts", pw["tts"], a.reconnect_delay)
    pub = make_client("r1-pub-q%d" % a.qos, "vision", pw["vision"], a.reconnect_delay)

    def sub_on_connect(c, u, flags, rc, props):
        if not rc.is_failure:
            conn["sub"].append(time.time())
            c.subscribe(TOPIC, qos=1)
            log("abonne connecte")
        else:
            log("abonne refuse : %s" % rc)

    def sub_on_message(c, u, msg):
        try:
            n = json.loads(msg.payload.decode("utf-8"))["n"]
        except Exception:
            return
        with lock:
            received.setdefault(n, []).append(time.time())

    def pub_on_connect(c, u, flags, rc, props):
        if not rc.is_failure:
            conn["pub"].append(time.time())
            log("publieur connecte")
        else:
            log("publieur refuse : %s" % rc)

    def pub_on_disconnect(c, u, flags, rc, props):
        log("publieur deconnecte")

    def sub_on_disconnect(c, u, flags, rc, props):
        log("abonne deconnecte")

    sub.on_connect, sub.on_message, sub.on_disconnect = sub_on_connect, sub_on_message, sub_on_disconnect
    pub.on_connect, pub.on_disconnect = pub_on_connect, pub_on_disconnect

    try:
        sub.connect(a.host, a.port, keepalive=10)
        sub.loop_start()
        pub.connect(a.host, a.port, keepalive=10)
        pub.loop_start()
    except OSError as e:
        print("ERREUR : broker injoignable sur %s:%d (%s). Lancer d'abord : docker compose up -d" % (a.host, a.port, type(e).__name__))
        return 2
    t_wait = time.time()
    while (not conn["sub"] or not conn["pub"]) and time.time() - t_wait < 15:
        time.sleep(0.2)
    if not conn["sub"] or not conn["pub"]:
        print("ERREUR : connexion impossible (broker arrete ou mauvais identifiants).")
        return 2
    time.sleep(1.0)

    times = {}

    def run_cmd(key, cmd):
        times[key + "_debut"] = time.time()
        subprocess.run(cmd, shell=True, cwd=str(FOG), capture_output=True)
        times[key + "_fin"] = time.time()
        log("commande %s terminee" % key)

    t0 = time.time()
    threads = []
    for i in range(total):
        target = t0 + i
        d = target - time.time()
        if d > 0:
            time.sleep(d)
        if i == a.before:
            th = threading.Thread(target=run_cmd, args=("arret", a.stop_cmd)); th.start(); threads.append(th)
        if i == a.before + a.cut:
            th = threading.Thread(target=run_cmd, args=("demarrage", a.start_cmd)); th.start(); threads.append(th)
        ts = time.time()
        info = pub.publish(TOPIC, json.dumps({"n": i, "t": ts}), qos=a.qos)
        sent[i] = (ts, int(info.rc))
    for th in threads:
        th.join()
    time.sleep(a.drain)
    pub.loop_stop(); pub.disconnect()
    sub.loop_stop(); sub.disconnect()

    # ---- analyse
    t_arret = times.get("arret_fin")
    t_demar = times.get("demarrage_fin")
    got = set(received)
    lost = sorted(set(range(total)) - got)
    dups = sum(len(v) - 1 for v in received.values())
    during = [n for n in range(total) if t_arret and t_demar and t_arret <= sent[n][0] <= t_demar]
    lost_during = [n for n in lost if n in during]
    lost_other = [n for n in lost if n not in during]
    delays = [min(received[n]) - sent[n][0] for n in sorted(got)]
    late = [min(received[n]) - sent[n][0] for n in during if n in got]

    def first_after(lst, t):
        c = [x for x in lst if t and x > t]
        return (min(c) - t) if c else None

    rec_pub = first_after(conn["pub"], t_demar)
    rec_sub = first_after(conn["sub"], t_demar)
    downtime = (t_demar - t_arret) if (t_arret and t_demar) else None
    first_msg = None
    if t_demar:
        c = [min(v) for n, v in received.items() if min(v) > t_demar]
        first_msg = (min(c) - t_demar) if c else None

    def f(x):
        return "n/a" if x is None else "%.1f s" % x

    lines = []
    lines.append("R1 coupure du broker, QoS %d (%s)" % (a.qos, time.strftime("%Y-%m-%d %H:%M:%S")))
    lines.append("Plan : %d s avant, coupure de %d s, %d s apres, attente finale %d s, reconnexion auto toutes les %d s"
                 % (a.before, a.cut, a.after, a.drain, a.reconnect_delay))
    lines.append("Messages publies (1 par seconde) : %d" % total)
    lines.append("Messages recus (distincts)        : %d" % len(got))
    lines.append("Messages perdus                   : %d" % len(lost))
    lines.append("  dont publies pendant la coupure : %d sur %d" % (len(lost_during), len(during)))
    lines.append("  dont perdus hors coupure        : %d %s" % (len(lost_other), lost_other if lost_other else ""))
    lines.append("Doublons recus                    : %d" % dups)
    lines.append("Broker arrete pendant (de la fin de la commande d'arret a la fin de la commande de demarrage) : %s" % f(downtime))
    lines.append("Reconnexion du publieur apres le redemarrage du broker : %s" % f(rec_pub))
    lines.append("Reconnexion de l'abonne apres le redemarrage du broker : %s" % f(rec_sub))
    lines.append("Premier message recu apres la fin de la commande de demarrage : %s" % f(first_msg))
    if late:
        lines.append("Delai des messages publies pendant la coupure : min %.1f s, max %.1f s" % (min(late), max(late)))
    if delays:
        lines.append("Delai de bout en bout, tous messages : median %.2f s" % sorted(delays)[len(delays) // 2])
    lines.append("Codes de retour de publish() : %s" % sorted({rc for _, rc in sent.values()}))
    lines.append("Connexions : publieur %d, abonne %d (apres la coupure, une de plus chacun si la reconnexion a marche)"
                 % (len(conn["pub"]), len(conn["sub"])))
    print("\n".join(lines))

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "r1_resultats.txt", "a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n\n")
    with open(out / ("r1_messages_qos%d.csv" % a.qos), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["n", "t_envoi_s", "pendant_coupure", "nb_recus", "t_recu_s", "delai_s"])
        for n in range(total):
            ts = sent[n][0] - t0
            if n in received:
                tr = min(received[n]) - t0
                w.writerow([n, "%.2f" % ts, int(n in during), len(received[n]), "%.2f" % tr, "%.2f" % (tr - ts)])
            else:
                w.writerow([n, "%.2f" % ts, int(n in during), 0, "", ""])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
