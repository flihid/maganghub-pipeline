"""Gabungkan topik dan sentimen, lalu buat tabel dan grafik (RQ2 dan RQ3).

    python tk3/04_gabung.py --model b --kandidat leaf_80_reduksi   # pratinjau, bukan hasil akhir
    python tk3/04_gabung.py --final             # kedua model, label_final masih kosong
    python tk3/04_gabung.py --model llm --final # hasil utama: Claude Opus 5.5 few-shot
Pilihan a, b, dan llm memakai model A, model B, dan sentimen_llm_per_post.csv.
Tanpa --model, hasil tiap model disimpan terpisah di tk3/output/model_a dan model_b
(gambar di tk3/gambar/model_a dan model_b).
"""
import argparse

import matplotlib
import numpy as np
import pandas as pd
from scipy.stats import chi2_contingency, norm

from umum import LOKAL, baca, folder, muat, simpan

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

URUTAN = ["negatif", "netral", "positif"]
WARNA = {"negatif": "#dc3c3d", "netral": "#c2c2c2", "positif": "#257de0"}
TINTA, TINTA2, GARIS = "#191919", "#666666", "#e7e7e7"
BIRU = LinearSegmentedColormap.from_list("biru", ["#ffffff", "#cce3fd", "#519ced", "#0e3d7e"])
MIN_N_TOPIK = 30
POLA_KAMPANYE = r"#(?:2tahunkonkrit|jagaindonesia)\b"
MIN_N_MINGGU = 30

plt.rcParams.update({
    "font.family": ["Segoe UI", "DejaVu Sans"], "font.size": 9, "text.color": TINTA,
    "axes.edgecolor": "#c2c2c2", "axes.labelcolor": TINTA2, "xtick.color": TINTA2,
    "ytick.color": TINTA2, "axes.spines.top": False, "axes.spines.right": False,
})


def wilson(k, n, alpha=0.05):
    z = norm.ppf(1 - alpha / 2)
    p = k / n
    tengah = (p + z**2 / (2 * n)) / (1 + z**2 / n)
    lebar = z * np.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / (1 + z**2 / n)
    return tengah - lebar, tengah + lebar


def proporsi(df, kelompok):
    """Jumlah dan proporsi sentimen per kelompok, dengan interval Wilson untuk kelas negatif."""
    t = pd.crosstab(df[kelompok], df["label_final"]).reindex(columns=URUTAN, fill_value=0)
    n = t.sum(axis=1)
    hasil = t.add_prefix("n_").assign(n=n)
    for k in URUTAN:
        hasil[f"pct_{k}"] = (100 * t[k] / n).round(1)
    batas = [wilson(k, m) for k, m in zip(t["negatif"], n)]
    hasil["negatif_ci_bawah"] = [round(100 * b, 1) for b, _ in batas]
    hasil["negatif_ci_atas"] = [round(100 * a, 1) for _, a in batas]
    return hasil.reset_index()


def uji(df, baris, kolom):
    t = pd.crosstab(df[baris], df[kolom])
    chi2, p, dof, harapan = chi2_contingency(t, correction=False)
    v = np.sqrt(chi2 / (t.to_numpy().sum() * (min(t.shape) - 1)))
    pct_kecil = 100 * np.mean(harapan < 5)
    return {"uji": f"{baris} x {kolom}", "n": int(t.to_numpy().sum()), "chi2": round(chi2, 2), "dof": dof,
            "p": p, "cramers_v": round(float(v), 3), "pct_sel_harapan_lt5": round(pct_kecil, 1),
            "harapan_min": round(float(harapan.min()), 2),
            "syarat_terpenuhi": bool(pct_kecil <= 20 and harapan.min() >= 1)}


def holm(p):
    """Koreksi Holm untuk beberapa uji."""
    urut, hasil, maks = np.argsort(p), np.empty(len(p)), 0.0
    for i, idx in enumerate(urut):
        maks = max(maks, min(1.0, p[idx] * (len(p) - i)))
        hasil[idx] = maks
    return hasil


def batang_sentimen(tabel, label, judul, path):
    fig, ax = plt.subplots(figsize=(7.2, 1.3 + 0.36 * len(tabel)))
    kiri = np.zeros(len(tabel))
    for k in URUTAN:
        nilai = (100 * tabel[f"n_{k}"] / tabel["n"]).to_numpy()
        ax.barh(label, nilai, left=kiri, color=WARNA[k], edgecolor="white", linewidth=1.5, height=0.62, label=k)
        for i, v in enumerate(nilai):
            if v >= 9:
                ax.text(kiri[i] + v / 2, i, f"{v:.0f}%", ha="center", va="center", fontsize=8,
                        color=TINTA if k == "netral" else "white")
        kiri += nilai
    ax.invert_yaxis()
    ax.set(xlim=(0, 100), xlabel="Proporsi post (%)")
    ax.tick_params(length=0)
    ax.spines["left"].set_visible(False)
    selesai(fig, ax, judul, path)


def selesai(fig, ax, judul, path, legenda=True):
    if legenda:
        ax.legend(ncol=3, frameon=False, loc="lower left", bbox_to_anchor=(0, 1.0), borderaxespad=0.2)
    ax.set_title(judul, loc="left", fontsize=10.5, fontweight="bold", pad=24 if legenda else 10)
    fig.savefig(path, dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def grafik_mingguan(tabel, judul, path):
    """Baris atas: proporsi. Baris bawah: jumlah post (sumbu terpisah, bukan sumbu ganda)."""
    # Titik dan batang diletakkan di tengah minggu agar batas periode jatuh di tanggal yang benar.
    senin = pd.to_datetime(tabel["minggu"]).reset_index(drop=True)
    x = senin + pd.Timedelta(days=3)
    cukup = (tabel["n"] >= MIN_N_MINGGU).to_numpy()
    fig, (ax, bawah) = plt.subplots(2, 1, figsize=(7.2, 4.6), sharex=True,
                                    gridspec_kw={"height_ratios": [3, 1], "hspace": 0.12})
    for k in URUTAN:
        y = tabel[f"pct_{k}"].to_numpy(dtype=float)
        warna = "#8a8a8a" if k == "netral" else WARNA[k]
        ax.plot(x, np.where(cukup, y, np.nan), color=warna, linewidth=2, marker="o", markersize=5,
                markeredgecolor="white", label=k)
        ax.scatter(x[~cukup], y[~cukup], facecolors="white", edgecolors=warna, s=26, zorder=3)
    ax.set(ylim=(0, 100), ylabel="Proporsi (%)")
    bawah.bar(x, tabel["n"], width=5, color="#84b9f3")
    bawah.set(ylabel="Jumlah post", xlabel="Minggu (label = tanggal Senin)")
    for a in (ax, bawah):
        a.grid(axis="y", color=GARIS, linewidth=0.8)
        a.set_axisbelow(True)
        for batas in ("2026-09-01", "2026-09-21"):
            a.axvline(pd.Timestamp(batas), color="#9c9c9c", linewidth=1)
    for teks, posisi in (("Periode 1", "2026-07-31"), ("Periode 2", "2026-09-11"), ("Periode 3", "2026-10-08")):
        ax.text(pd.Timestamp(posisi), 96, teks, ha="center", va="top", fontsize=8, color=TINTA2)
    bawah.set_xticks(x[::2])
    bawah.set_xticklabels([f"{t.day}/{t.month}" for t in senin[::2]])
    selesai(fig, ax, judul, path)


def heatmap_topik(tabel, nama, jumlah, judul, path):
    fig, ax = plt.subplots(figsize=(6.4, 1.2 + 0.36 * len(tabel)))
    maks = float(tabel.to_numpy().max())
    ax.imshow(tabel.to_numpy(), cmap=BIRU, vmin=0, vmax=maks, aspect="auto")
    for i in range(tabel.shape[0]):
        for j in range(tabel.shape[1]):
            v = tabel.iat[i, j]
            ax.text(j, i, f"{v:.1f}%".replace(".", ","), ha="center", va="center", fontsize=8,
                    color="white" if v > 0.75 * maks else TINTA)
    ax.set_xticks(range(tabel.shape[1]), [f"{p}\n(n={jumlah[p]:,})".replace(",", ".") for p in tabel.columns])
    ax.set_yticks(range(tabel.shape[0]), [nama[t] for t in tabel.index])
    ax.set_xticks(np.arange(-0.5, tabel.shape[1]), minor=True)
    ax.set_yticks(np.arange(-0.5, tabel.shape[0]), minor=True)
    ax.grid(which="minor", color="white", linewidth=2)
    ax.tick_params(which="both", length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    selesai(fig, ax, judul, path, legenda=False)


def main(kode, final, kandidat=None, terpilih=True):
    # Pratinjau memakai dataset dan sentimen final, tetapi topiknya masih kandidat.
    data, (out, gambar) = muat(final or bool(kandidat)), folder(final or bool(kandidat))
    sentimen = baca(out / "sentimen_per_post.csv")
    path_llm = out / "sentimen_llm_per_post.csv"
    if path_llm.exists():
        llm = baca(path_llm)
        assert set(llm["post_id"]) == set(sentimen["post_id"]), "post_id label LLM tidak cocok"
        sentimen = sentimen.merge(llm, on="post_id", validate="one_to_one")
    elif kode == "llm":
        raise SystemExit("sentimen_llm_per_post.csv belum ada. Jalankan 07_llm_sentimen.py rekap-semua.")
    if kandidat:
        out = LOKAL / "kandidat" / kandidat
        gambar = out / f"gambar_model_{kode}"
        gambar.mkdir(parents=True, exist_ok=True)
    topik, info = baca(out / "topik_per_post.csv"), baca(out / "topik_info.csv")
    ids = set(data["post_id"])
    for nama_berkas, t in (("topik", topik), ("sentimen", sentimen)):
        assert t["post_id"].is_unique and set(t["post_id"]) == ids, f"post_id {nama_berkas} tidak cocok dengan dataset"
    # Tabel topik x periode tidak bergantung pada model sentimen, jadi tetap di folder utama.
    out_topik, gambar_topik = out, gambar
    if not terpilih:
        out, gambar = out / f"model_{kode}", gambar / f"model_{kode}"
        gambar.mkdir(parents=True, exist_ok=True)
    if final and info["nama"].str.strip().eq("").any():
        raise SystemExit("Lengkapi nama_topik.csv, lalu jalankan 02_topik.py pilih.")

    df = (data[["post_id", "fase", "periode", "minggu", "user_hash", "teks_berulang_grup",
                "text_minimal"]]
          .merge(topik, on="post_id", validate="one_to_one")
          .merge(sentimen, on="post_id", validate="one_to_one"))
    df["label_final"] = df[f"label_{kode}"]
    assert len(df) == len(data) and df["label_final"].isin(URUTAN).all()
    df["topic_id"] = df["topic_id"].astype(int)
    assert set(df["topic_id"]) == set(info["topic_id"].astype(int)), "topik_info.csv tidak cocok dengan topik_per_post.csv"
    label = [k for k in ("label_a", "label_b", "label_llm") if k in df]
    gabungan = df[["post_id", "fase", "periode", "minggu", "topic_id", *label, "label_final"]]
    simpan(gabungan if terpilih else gabungan.assign(label_final=""), out_topik / "hasil_gabungan.csv")

    nama = {int(r.topic_id): (f"T{r.topic_id}: {r.nama or ', '.join(r.kata.split(', ')[:3])}"
                              if int(r.topic_id) >= 0 else "Outlier")
            for r in info.itertuples()}
    tanda = (f" (model {kode.upper()})" if final and not terpilih else "") if final else " [SEMENTARA]"
    bertopik = df[df["topic_id"] >= 0]

    # RQ2
    per_topik = proporsi(df, "topic_id")
    per_topik["nama"] = per_topik["topic_id"].map(nama)
    per_topik["masuk_peringkat"] = (per_topik["topic_id"] >= 0) & (per_topik["n"] >= MIN_N_TOPIK)
    per_topik = per_topik.sort_values(["masuk_peringkat", "pct_negatif"], ascending=False)
    simpan(per_topik, out / "sentimen_per_topik.csv")
    tampil = per_topik[per_topik["masuk_peringkat"]]
    batang_sentimen(tampil, [f"{r.nama} (n={r.n})" for r in tampil.itertuples()],
                    f"Prediksi sentimen per topik{tanda}", gambar / "sentimen_per_topik.png")

    # RQ3
    per_periode = proporsi(df, "periode")
    per_minggu = proporsi(df, "minggu").sort_values("minggu")
    simpan(per_periode, out / "sentimen_per_periode.csv")
    simpan(per_minggu, out / "sentimen_per_minggu.csv")
    batang_sentimen(per_periode, [f"{r.periode} (n={r.n})" for r in per_periode.itertuples()],
                    f"Prediksi sentimen per periode{tanda}", gambar / "sentimen_per_periode.png")
    grafik_mingguan(per_minggu, f"Prediksi sentimen per minggu{tanda}", gambar / "sentimen_per_minggu.png")
    silang = pd.crosstab(df["topic_id"], df["periode"])
    persen = 100 * silang / silang.sum()
    urutan = [t for t in silang.sum(axis=1).sort_values(ascending=False).index if t != -1]
    urutan += [-1] if -1 in silang.index else []
    persen = persen.loc[urutan]
    simpan(persen.round(1).reset_index(), out_topik / "topik_per_periode.csv")
    heatmap_topik(persen, nama, silang.sum().to_dict(), f"Proporsi topik dalam setiap periode{'' if final else tanda}",
                  gambar_topik / "topik_per_periode.png")

    # Uji eksploratif. Outlier bukan topik, jadi tidak ikut uji yang memakai topik.
    hasil = pd.DataFrame([uji(bertopik, "topic_id", "periode"), uji(df, "label_final", "periode"),
                          uji(bertopik, "topic_id", "label_final")])
    hasil["p_holm"] = holm(hasil["p"].to_numpy())
    simpan(hasil, out / "uji_chi_square.csv")
    print(hasil.to_string(index=False))

    # Sensitivitas: label tetap, hanya himpunan post yang berubah.
    grup = df["teks_berulang_grup"].where(df["teks_berulang_grup"].ne(""), df["post_id"])
    teratas = df["user_hash"].value_counts().head(10).index
    kampanye = df["text_minimal"].str.contains(POLA_KAMPANYE, case=False, regex=True)
    menfess = df["user_hash"].eq(teratas[0])
    assert kampanye.any() and menfess.any(), "kelompok sensitivitas kosong, periksa polanya"
    print(f"post berhashtag kampanye: {kampanye.sum()}; akun paling aktif (menfess): {menfess.sum()}")
    baris = []
    for skenario, sub in (("utama", df), ("satu_per_teks_identik", df[~grup.duplicated()]),
                          ("tanpa_10_penulis_teraktif", df[~df["user_hash"].isin(teratas)]),
                          ("tanpa_hashtag_kampanye", df[~kampanye]),
                          ("tanpa_akun_menfess", df[~menfess])):
        for kelompok in ("periode", "topic_id"):
            t = proporsi(sub, kelompok).rename(columns={kelompok: "nilai"})
            t.insert(0, "kelompok", kelompok)
            t.insert(0, "skenario", skenario)
            # Penyebut: semua post dalam skenario (untuk topik, ini porsi topik di korpus).
            t["pct_dari_korpus"] = (100 * t["n"] / len(sub)).round(1)
            baris.append(t)
    simpan(pd.concat(baris, ignore_index=True), out / "sensitivitas.csv")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--model", choices=["a", "b", "llm"],
                   help="model terpilih; kosongkan untuk membuat pembanding model A dan B")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--final", action="store_true")
    mode.add_argument("--kandidat", help="nama konfigurasi di tk3/lokal/kandidat/")
    a = p.parse_args()
    if a.model:
        main(a.model, a.final, a.kandidat)
    else:
        for kode in ("a", "b"):
            main(kode, a.final, a.kandidat, terpilih=False)
