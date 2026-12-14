"""
Hitung skor System Usability Scale (SUS) dan ringkas uji tugas.

    python etl/hitung_sus.py docs/penelitian/lembar_uji.csv

Kolom: responden, sumber, detik, berhasil (ya/tidak), q1..q10 (1-5).
"""
import csv
import statistics
import sys

TARGET_SUS = 68


def sus_score(answers):
    """Skor baku SUS: butir ganjil (nilai-1), butir genap (5-nilai), dijumlah lalu x 2,5."""
    if len(answers) != 10 or any(a not in (1, 2, 3, 4, 5) for a in answers):
        raise ValueError("SUS butuh 10 jawaban bernilai 1-5")
    return sum(a - 1 if i % 2 == 0 else 5 - a for i, a in enumerate(answers)) * 2.5


def summarize(rows):
    """Ringkasan per sumber (mis. 'berkas data.go.id' vs 'PanganPulse')."""
    groups = {}
    for row in rows:
        groups.setdefault(row["sumber"].strip(), []).append(row)
    result = {}
    for source, items in groups.items():
        sus = [sus_score([int(r[f"q{i}"]) for i in range(1, 11)]) for r in items if (r.get("q1") or "").strip()]
        result[source] = {
            "responden": len(items),
            "berhasil_pct": 100 * sum(r["berhasil"].strip().lower() == "ya" for r in items) / len(items),
            "median_detik": statistics.median(float(r["detik"]) for r in items),
            "sus_rata2": statistics.mean(sus) if sus else None,
        }
    return result


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        return 1
    with open(sys.argv[1], encoding="utf-8-sig", newline="") as handle:
        rows = [r for r in csv.DictReader(handle) if (r.get("detik") or "").strip()]
    if not rows:
        print("Lembar masih kosong. Isi dengan hasil uji dari responden sungguhan.")
        return 1
    for source, s in summarize(rows).items():
        sus = "-" if s["sus_rata2"] is None else f"{s['sus_rata2']:.1f} (target >= {TARGET_SUS})"
        print(f"{source}: n={s['responden']}, berhasil {s['berhasil_pct']:.0f}%, "
              f"median {s['median_detik']:.0f} detik, SUS {sus}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
