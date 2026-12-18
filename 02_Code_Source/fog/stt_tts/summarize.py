import csv
import statistics


def stats(path, col):
    with open(path, encoding="utf-8") as f:
        vals = [float(r[col]) for r in csv.DictReader(f) if r.get(col)]
    if not vals:
        print(f"{path} / {col} : n=0 (aucune mesure)")
        return
    print(
        f"{path} / {col} : n={len(vals)}  "
        f"médiane={statistics.median(vals):.0f} ms  "
        f"moyenne={statistics.mean(vals):.0f} ms  "
        f"écart-type={statistics.pstdev(vals):.0f} ms  "
        f"max={max(vals):.0f} ms"
    )


stats("tts_delays.csv", "delai_appel_voix_ms")
stats("stt_delays.csv", "delai_publish_ms")
stats("stt_delays.csv", "delai_ack_ms")