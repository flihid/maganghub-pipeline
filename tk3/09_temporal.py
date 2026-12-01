"""Analisis temporal untuk RQ3: event window dan burst detection.

    python tk3/09_temporal.py

Event window: 7 hari sebelum, hari pengumuman, dan 7 hari sesudah pengumuman peserta.
Burst: jumlah post harian dibandingkan dengan median dan MAD 14 hari sebelumnya.
Keduanya eksploratif. Perubahan di sekitar suatu peristiwa tidak membuktikan sebab-akibat.
"""
import importlib.util

import matplotlib
import numpy as np
import pandas as pd
from scipy.stats import fisher_exact

from umum import BASIS, TK3, baca, muat, simpan

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

spec = importlib.util.spec_from_file_location("gabung", TK3 / "04_gabung.py")
gabung = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gabung)

OUT = TK3 / "output"
# Hanya peristiwa yang tanggalnya sudah dicek (tk3/README.md bagian 4).
PERISTIWA = {"Pengumuman Batch 1": "2026-08-07", "Pengumuman Batch 2": "2026-09-18"}
N_HARI = 7
JENDELA_DASAR = 14
AMBANG_Z = 3.5
MIN_POST_BURST = 30


def muat_gabungan():
    g = baca(OUT / "hasil_gabungan.csv")
    assert g["label_final"].ne("").all(), "label_final belum terisi"
    df = g.merge(muat(True)[["post_id", "tanggal_wib"]], on="post_id", validate="one_to_one")
    df["tanggal"] = pd.to_datetime(df["tanggal_wib"])
    df["topic_id"] = df["topic_id"].astype(int)
    return df


def event_window(df, harian):
    info = baca(OUT / "topik_info.csv").astype({"topic_id": int}).set_index("topic_id")["nama"]
    ringkas, topik, uji = [], [], []
    for nama, tanggal in PERISTIWA.items():
        t0 = pd.Timestamp(tanggal)
        selisih = (df["tanggal"] - t0).dt.days
        bagian = {"sebelum": selisih.between(-N_HARI, -1), "hari pengumuman": selisih.eq(0),
                  "sesudah": selisih.between(1, N_HARI)}
        for fase, pilih in bagian.items():
            sub, hari = df[pilih], 1 if fase == "hari pengumuman" else N_HARI
            awal = {"sebelum": -N_HARI, "hari pengumuman": 0, "sesudah": 1}[fase]
            rentang = pd.date_range(t0 + pd.Timedelta(days=awal), periods=hari)
            n, neg = len(sub), int(sub["label_final"].eq("negatif").sum())
            bawah, atas = gabung.wilson(neg, n)
            ringkas.append({"peristiwa": nama, "tanggal": tanggal, "jendela": fase, "hari": hari, "n": n,
                            "post_per_hari": round(n / hari, 1),
                            "hari_kena_batas": int(harian.loc[rentang, "kena_batas"].sum()),
                            **{f"pct_{k}": round(100 * sub["label_final"].eq(k).mean(), 1) for k in gabung.URUTAN},
                            "negatif_ci_bawah": round(100 * bawah, 1), "negatif_ci_atas": round(100 * atas, 1)})
            for tid, jumlah in sub["topic_id"].value_counts().items():
                topik.append({"peristiwa": nama, "jendela": fase, "topic_id": tid, "nama": info[tid],
                              "n": int(jumlah), "n_jendela": n, "pct": round(100 * jumlah / n, 1)})
        tabel = [[int((bagian[f] & df["label_final"].eq("negatif")).sum()),
                  int((bagian[f] & df["label_final"].ne("negatif")).sum())] for f in ("sebelum", "sesudah")]
        uji.append({"peristiwa": nama, "n_sebelum": sum(tabel[0]), "n_sesudah": sum(tabel[1]),
                    "selisih_poin_sesudah_minus_sebelum": round(100 * (tabel[1][0] / sum(tabel[1]) - tabel[0][0] / sum(tabel[0])), 1),
                    "p_fisher": fisher_exact(tabel).pvalue})
    uji = pd.DataFrame(uji)
    uji["p_holm"] = gabung.holm(uji["p_fisher"].to_numpy())
    ringkas = pd.DataFrame(ringkas)
    simpan(ringkas, OUT / "event_window.csv")
    simpan(pd.DataFrame(topik).sort_values(["peristiwa", "topic_id", "jendela"]), OUT / "event_window_topik.csv")
    simpan(uji, OUT / "event_window_uji.csv")
    print(ringkas.to_string(index=False))
    print(uji.to_string(index=False))
    return ringkas


def buat_harian(df):
    tanggal = pd.date_range("2026-07-01", "2026-10-25")
    h = pd.DataFrame({"n": df.groupby("tanggal").size().reindex(tanggal, fill_value=0)})
    c = baca(BASIS.parent / "cakupan_harian_x.csv")
    c.index = pd.to_datetime(c["tanggal"])
    assert c.index.is_unique and set(tanggal) == set(c.index)
    h["kena_batas"] = c["pernah_kena_batas"].astype(str).str.lower().eq("true").reindex(tanggal)
    assert h["kena_batas"].sum() == 50, "jumlah hari kena batas berbeda dari laporan kualitas"
    return h


def burst(df, harian):
    h = harian.copy()
    # shift(1): baseline hanya memakai hari sebelumnya, bukan hari yang sedang dinilai.
    dasar = h["n"].shift(1).rolling(JENDELA_DASAR, min_periods=JENDELA_DASAR)
    h["median_14_hari"] = dasar.median()
    h["mad_14_hari"] = dasar.apply(lambda x: np.median(np.abs(x - np.median(x))), raw=True)
    # MAD minimal 1 agar baseline yang hampir datar tidak menghasilkan skor tak hingga.
    h["z_robust"] = (h["n"] - h["median_14_hari"]) / (1.4826 * h["mad_14_hari"].clip(lower=1))
    h["burst"] = h["z_robust"].gt(AMBANG_Z) & h["n"].ge(MIN_POST_BURST)
    h["batas_dalam_baseline"] = h["kena_batas"].astype(int).shift(1).rolling(JENDELA_DASAR).sum()
    h["pengambilan_ulang"] = (h.index >= "2026-10-18") & (h.index <= "2026-10-25")
    h["pct_negatif"] = df.assign(neg=df["label_final"].eq("negatif")).groupby("tanggal")["neg"].mean().mul(100)
    dominan = df[df["topic_id"].ge(0)].groupby("tanggal")["topic_id"].agg(lambda s: s.value_counts().index[0])
    h["topik_terbanyak"] = dominan
    h = h.rename_axis("tanggal").reset_index()
    h["tanggal"] = h["tanggal"].dt.strftime("%Y-%m-%d")
    simpan(h.round(2), OUT / "burst_harian.csv")
    b = h[h["burst"]]
    print(f"burst: {len(b)} hari; {int(b['kena_batas'].sum())} di antaranya pernah kena batas kolektor")
    print(b[["tanggal", "n", "median_14_hari", "z_robust", "kena_batas", "pengambilan_ulang", "pct_negatif",
             "topik_terbanyak"]].round(1).to_string(index=False))


def grafik(r):
    fig, sumbu = plt.subplots(1, 2, figsize=(7.2, 3.1), sharey=True)
    for ax, (nama, g) in zip(sumbu, r.groupby("peristiwa", sort=False)):
        x = np.arange(len(g))
        y = g["pct_negatif"].to_numpy()
        galat = np.vstack([y - g["negatif_ci_bawah"], g["negatif_ci_atas"] - y])
        ax.errorbar(x, y, yerr=galat, fmt="o", color=gabung.WARNA["negatif"], ecolor=gabung.WARNA["negatif"],
                    elinewidth=2, markersize=7, markeredgecolor="white")
        for i, v in enumerate(y):
            ax.annotate(f"{v:.1f}%".replace(".", ","), (i, v), xytext=(8, 0), textcoords="offset points",
                        va="center", fontsize=8, color=gabung.TINTA)
        ax.set_xticks(x, [f"{f}\n(n={n})" for f, n in zip(["7 hari\nsebelum", "hari\npengumuman", "7 hari\nsesudah"], g["n"])])
        tanggal = pd.Timestamp(g["tanggal"].iat[0])
        bulan = {8: "Agustus", 9: "September"}[tanggal.month]
        ax.set_title(f"{nama} ({tanggal.day} {bulan})", loc="left", fontsize=9.5)
        ax.set(xlim=(-0.4, 2.7), ylim=(0, 100))
        ax.grid(axis="y", color=gabung.GARIS, linewidth=0.8)
        ax.set_axisbelow(True)
        ax.tick_params(length=0)
    sumbu[0].set_ylabel("Prediksi sentimen negatif (%)")
    fig.suptitle("Proporsi prediksi sentimen negatif di sekitar pengumuman peserta", x=0.07, ha="left",
                 fontsize=10.5, fontweight="bold")
    fig.tight_layout()
    fig.savefig(TK3 / "gambar/event_window.png", dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("tersimpan: event_window.png")


if __name__ == "__main__":
    data = muat_gabungan()
    harian = buat_harian(data)
    grafik(event_window(data, harian))
    burst(data, harian)
