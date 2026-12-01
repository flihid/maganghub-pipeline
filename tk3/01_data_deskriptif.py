"""TK3: kunci dataset final X dan hitung descriptive analytics.

    python tk3/01_data_deskriptif.py

Masukan (hanya dibaca):
  data/processed/preprocess_20261026_3067bfd95e/model_ready_x_tanpa_resmi_media.csv  (4.162 post)
  data/processed/preprocess_20261026_3067bfd95e/dataset_x_semua_keputusan.csv        (5.257 post unik)
  data/processed/preprocess_20261026_3067bfd95e/cakupan_harian_x.csv
  tk3/output/pengecualian.csv   daftar post yang dikeluarkan, hasil pembacaan manual

Keluaran: tk3/output/*.csv dan tk3/gambar/*.png. Tidak ada teks post atau user_hash yang ditulis.
"""
import re
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import Patch

ROOT = Path(__file__).resolve().parent.parent
BASE = ROOT / "data/processed/preprocess_20261026_3067bfd95e"
OUT = ROOT / "tk3/output"
GAMBAR = ROOT / "tk3/gambar"

PERIODE = {  # kolom fase TK2 -> nama netral di laporan, beserta rentang tanggal WIB
    "fase1_pengumuman": ("Periode 1", "2026-07-01", "2026-08-31"),
    "fase2_seleksi": ("Periode 2", "2026-09-01", "2026-09-20"),
    "fase3_penempatan": ("Periode 3", "2026-09-21", "2026-10-25"),
}
URUT = ["Periode 1", "Periode 2", "Periode 3"]
# Hanya tanggal yang sudah dicek di artikel (lihat tk3/README.md bagian Jadwal).
PERISTIWA = [
    ("2026-07-15", "B1: daftar peserta"),
    ("2026-08-07", "B1: pengumuman"),
    ("2026-08-10", "B1: mulai magang"),
    ("2026-08-21", "B2: daftar mitra"),
    ("2026-09-03", "B2: daftar peserta"),
    ("2026-09-18", "B2: pengumuman"),
]
AMBIL_ULANG = ("2026-10-18", "2026-10-25")  # rentang yang pernah diambil ulang dengan batas lebih tinggi
STOP_KUERI = {"maganghub", "magang", "hub"}
POLA_TOKEN = re.compile(r"(?u)\b[a-z][a-z]+\b")


def baca(path):
    return pd.read_csv(path, dtype={"post_id": str, "conversation_id": str},
                       keep_default_na=False, encoding="utf-8-sig")


def tulis(df, nama):
    df.to_csv(OUT / nama, index=False, encoding="utf-8", lineterminator="\n")


def angka(s):
    return pd.to_numeric(s.replace("", np.nan), errors="coerce")  # kosong tetap NaN, bukan 0


BULAN = "Jan Feb Mar Apr Mei Jun Jul Agu Sep Okt Nov Des".split()


def ribuan(n):
    return f"{n:,}".replace(",", ".")


def tgl_id(d):
    return f"{d.day:02d} {BULAN[d.month - 1]}"


def teratas(counter, n):
    """most_common dengan urutan abjad untuk jumlah yang sama, supaya keluaran deterministik."""
    return sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))[:n]


def senin(tanggal):
    t = pd.to_datetime(tanggal)
    return (t - pd.to_timedelta(t.dt.weekday, unit="D")).dt.strftime("%Y-%m-%d")


def kunci_dataset():
    basis = baca(BASE / "model_ready_x_tanpa_resmi_media.csv")
    assert len(basis) == 4162 and basis["post_id"].is_unique
    # basis sudah tanpa akun di daftar AKUN_RESMI/AKUN_MEDIA TK2; daftar itu hanya memuat 1 akun
    # pemerintah dan beberapa media nasional, jadi akun lembaga lain disaring di pengecualian.csv.

    keluar = pd.read_csv(OUT / "pengecualian.csv", dtype=str, keep_default_na=False)
    assert keluar["post_id"].is_unique and keluar["post_id"].isin(basis["post_id"]).all()
    final = basis[~basis["post_id"].isin(keluar["post_id"])].copy()
    assert len(final) == len(basis) - len(keluar)

    final["periode"] = final["fase"].map(lambda f: PERIODE[f][0])
    for fase, (_, awal, akhir) in PERIODE.items():
        assert final.loc[final["fase"] == fase, "tanggal_wib"].between(awal, akhir).all(), fase
    final["minggu"] = senin(final["tanggal_wib"])
    tulis(final[["post_id", "tanggal_wib", "fase", "periode", "minggu"]].sort_values("post_id"),
          "dataset_final.csv")
    return basis, keluar, final


def tabel_persiapan(keluar):
    semua = baca(BASE / "dataset_x_semua_keputusan.csv")
    semua["periode"] = semua["fase"].map(lambda f: PERIODE[f][0])
    keep = semua[semua["status_final"] == "keep"]
    resmi_media = keep["jenis_akun_otomatis"].isin(["resmi", "media"])
    alasan = keep["post_id"].map(keluar.set_index("post_id")["alasan"])
    tahap = [
        ("1. Post unik hasil pengumpulan TK2", semua),
        ("2. Dikeluarkan filter relevansi/promosi TK2", semua[semua["status_final"] == "exclude"]),
        ("3. Pending (peninjau ragu), tidak dipakai", semua[semua["status_final"] == "pending"]),
        ("4. Lolos filter TK2 (model-ready)", keep),
        ("5. Akun resmi, daftar config.py TK2", keep[keep["jenis_akun_otomatis"] == "resmi"]),
        ("6. Akun media, daftar config.py TK2", keep[keep["jenis_akun_otomatis"] == "media"]),
    ]
    for i, a in enumerate(sorted(keluar["alasan"].unique()), start=7):
        tahap.append((f"{i}. TK3 {a}", keep[alasan == a]))
    tahap.append((f"{len(tahap) + 1}. Dataset final TK3", keep[~resmi_media & alasan.isna()]))
    baris = []
    for nama, d in tahap:
        r = {"tahap": nama, "total": len(d)}
        r.update(d["periode"].value_counts().reindex(URUT, fill_value=0))
        baris.append(r)
    t = pd.DataFrame(baris)
    unik, lolos, akhir = (t.loc[i, ["total", *URUT]].astype(int) for i in (0, 3, len(t) - 1))
    for nama, pembilang in [("Persen post unik yang lolos filter TK2", lolos),
                            ("Persen post unik yang masuk dataset final", akhir)]:
        t.loc[len(t)] = [nama, *[f"{100 * pembilang[k] / unik[k]:.1f}" for k in unik.index]]
    tulis(t, "tabel_persiapan.csv")
    return t


def ringkasan(final):
    hari = {nama: (pd.Timestamp(b) - pd.Timestamp(a)).days + 1 for nama, a, b in PERIODE.values()}
    baris = []
    for p, d in [*final.groupby("periode"), ("Total", final)]:
        n_hari = sum(hari.values()) if p == "Total" else hari[p]
        baris.append({"periode": p, "post": len(d), "persen_post": round(100 * len(d) / len(final), 1),
                      "hash_penulis": d["user_hash"].nunique(), "hari": n_hari,
                      "post_per_hari": round(len(d) / n_hari, 1),
                      "original": (d["content_type"] == "original").sum(),
                      "reply": (d["content_type"] == "reply").sum(),
                      "quote": (d["content_type"] == "quote").sum(),
                      "content_type_kosong": (d["content_type"] == "").sum()})
    t = pd.DataFrame(baris)
    tulis(t, "ringkasan_periode.csv")
    return t


def mingguan(final):
    cak = pd.read_csv(BASE / "cakupan_harian_x.csv", encoding="utf-8-sig")
    cak["minggu"] = senin(cak["tanggal"])
    batas = cak.groupby("minggu").agg(hari_terkumpul=("tanggal", "size"),
                                      hari_kena_batas=("pernah_kena_batas", "sum"))
    m = final.groupby("minggu").agg(post=("post_id", "size"), hash_penulis=("user_hash", "nunique"))
    m = m.join(batas, how="outer").fillna(0).astype(int).reset_index()
    m["periode"] = m["minggu"].map(lambda w: ", ".join(sorted(final.loc[final["minggu"] == w, "periode"].unique())))
    mulai = pd.to_datetime(m["minggu"])
    a0, a1 = pd.Timestamp(AMBIL_ULANG[0]), pd.Timestamp(AMBIL_ULANG[1])
    m["terdampak_ambil_ulang"] = (mulai <= a1) & (mulai + pd.Timedelta(days=6) >= a0)
    m["minggu_tidak_penuh"] = m["hari_terkumpul"] < 7
    tulis(m, "mingguan.csv")

    fig, (ax, ax2) = plt.subplots(2, 1, figsize=(10, 6), sharex=True, gridspec_kw={"height_ratios": [3, 1]})
    warna = ["#9e9e9e" if t else ("#d98c3a" if u else "#3a6ea5")
             for t, u in zip(m["minggu_tidak_penuh"], m["terdampak_ambil_ulang"])]
    ax.bar(mulai, m["post"], width=6, align="edge", color=warna)
    for tgl in ["2026-09-01", "2026-09-21"]:
        for a in (ax, ax2):
            a.axvline(pd.Timestamp(tgl), color="black", ls="--", lw=1)
    atas = m["post"].max()
    for nama, a, b in PERIODE.values():
        ax.text(pd.Timestamp(a) + (pd.Timestamp(b) - pd.Timestamp(a)) / 2, atas * 1.13, nama,
                ha="center", fontsize=9, weight="bold")
    for i, (t, label) in enumerate(PERISTIWA):
        ax.axvline(pd.Timestamp(t), color="#2e7d32", ls=":", lw=1)
        ax.text(pd.Timestamp(t), atas * (0.98 - 0.09 * (i % 3)), " " + label, fontsize=7, color="#2e7d32", va="top")
    ax.set_ylim(0, atas * 1.2)
    ax.set_ylabel("Jumlah post per minggu")
    ax.set_title(f"Post X per minggu (Senin–Minggu), dataset final n = {ribuan(len(final))}")
    fig.legend(handles=[Patch(color="#3a6ea5", label="minggu penuh"),
                       Patch(color="#9e9e9e", label="minggu tidak penuh (awal/akhir data)"),
                       Patch(color="#d98c3a", label="mencakup 18–25 Okt (diambil ulang)")],
              fontsize=8, loc="lower center", ncol=3, frameon=False)
    ax2.bar(mulai, m["hari_kena_batas"], width=6, align="edge", color="#b23b3b")
    ax2.set_ylabel("Hari kena\nbatas kolektor", fontsize=8)
    ax2.set_ylim(0, 7)
    ax2.set_yticks([0, 2, 4, 7])
    ax2.xaxis.set_major_formatter(plt.FuncFormatter(lambda x, _: tgl_id(mdates.num2date(x))))
    ax2.xaxis.set_major_locator(mdates.WeekdayLocator(byweekday=0, interval=2))
    plt.setp(ax2.get_xticklabels(), rotation=45, ha="right", fontsize=8)
    ax2.set_xlabel("Minggu (tanggal Senin, WIB)")
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(GAMBAR / "g1_post_mingguan.png", dpi=300)
    plt.close(fig)
    return m


def engagement(final):
    d = final.copy()
    for k in ["n_like", "n_repost", "n_reply"]:
        d[k] = angka(d[k])
    d["umur_hari"] = (pd.to_datetime(d["metrik_scraped_at"], utc=True)
                      - pd.to_datetime(d["created_at_utc"], utc=True)).dt.total_seconds() / 86400
    baris = []
    for p, g in [*d.groupby("periode"), ("Total", d)]:
        r = {"periode": p, "n": len(g)}
        for k in ["n_like", "n_repost", "n_reply"]:
            v = g[k].dropna()
            r.update({f"{k}_median": v.median(), f"{k}_q1": v.quantile(.25), f"{k}_q3": v.quantile(.75),
                      f"{k}_rata2": round(v.mean(), 1), f"{k}_maks": v.max(),
                      f"{k}_persen_nol": round(100 * (v == 0).mean(), 1)})
        r["umur_post_saat_metrik_median_hari"] = round(g["umur_hari"].median(), 1)
        like = g["n_like"].dropna().sort_values(ascending=False)
        r["persen_like_dari_1persen_post_teratas"] = round(
            100 * like.head(max(1, round(len(like) * 0.01))).sum() / like.sum(), 1)
        baris.append(r)
    t = pd.DataFrame(baris)
    tulis(t, "engagement_periode.csv")

    fig, ax = plt.subplots(figsize=(7, 4.5))
    data = [np.log1p(d.loc[d["periode"] == p, "n_like"].dropna()) for p in URUT]
    ax.boxplot(data, showfliers=True, flierprops={"markersize": 2, "alpha": .3})
    umur = t.set_index("periode")["umur_post_saat_metrik_median_hari"]
    ax.set_xticks([1, 2, 3], [f"{p}\nn = {ribuan(len(x))}\numur post {umur[p]:.0f} hari"
                              for p, x in zip(URUT, data)])
    tik = [0, 1, 10, 100, 1000, 10000, 100000]
    ax.set_yticks(np.log1p(tik), [ribuan(v) for v in tik])
    for i, p in enumerate(URUT, start=1):
        med = t.loc[t["periode"] == p, "n_like_median"].iloc[0]
        ax.text(i + 0.3, np.log1p(med), f"median {med:g}", fontsize=8, va="center")
    ax.set_ylabel("Jumlah like (skala log1p)")
    ax.set_title("Sebaran like per periode\n(umur post = median selang dari unggah sampai metrik diambil)", fontsize=10)
    fig.tight_layout()
    fig.savefig(GAMBAR / "g2_like_periode.png", dpi=300)
    plt.close(fig)
    return t


def konten(final):
    """Hashtag dan istilah teratas per periode, dihitung per post; kata kueri dibuang."""
    tag, istilah = [], []
    for p, g in [*final.groupby("periode"), ("Total", final)]:
        n = len(g)
        c = Counter(h for teks in g["text_minimal"].str.lower() for h in set(re.findall(r"#\w+", teks)))
        tag += [{"periode": p, "hashtag": h, "post": k, "persen_post": round(100 * k / n, 1)}
                for h, k in teratas(c, 15)]
        c = Counter(w for teks in g["text_topic_repr"] for w in set(POLA_TOKEN.findall(teks))
                    if w not in STOP_KUERI)
        istilah += [{"periode": p, "istilah": w, "post": k, "persen_post": round(100 * k / n, 1)}
                    for w, k in teratas(c, 20)]
    tulis(pd.DataFrame(tag), "hashtag_teratas.csv")
    tulis(pd.DataFrame(istilah), "istilah_teratas.csv")
    tulis(istilah_pembeda(final), "istilah_pembeda_periode.csv")


def istilah_pembeda(final, n_atas=15, min_post=10):
    """Log-odds berbobot dengan prior Dirichlet informatif (Monroe, Colaresi, Quinn 2008).

    Satu periode dibandingkan dengan dua periode lain. Frekuensi dihitung per post (satu kata
    dihitung sekali per post), sehingga satu post panjang tidak mendominasi. Prior = frekuensi
    seluruh korpus; z > 1,96 berarti kata lebih khas untuk periode itu, bukan sekadar sering.
    """
    hitung = {p: Counter(w for t in g["text_topic_repr"] for w in set(POLA_TOKEN.findall(t))
                         if w not in STOP_KUERI) for p, g in final.groupby("periode")}
    semua = sum(hitung.values(), Counter())
    a0 = sum(semua.values())
    baris = []
    for p in URUT:
        lain = sum((hitung[q] for q in URUT if q != p), Counter())
        n_i, n_j = sum(hitung[p].values()), sum(lain.values())
        for w, a in semua.items():
            if semua[w] < min_post:
                continue
            y_i, y_j = hitung[p][w], lain[w]
            d = (np.log((y_i + a) / (n_i + a0 - y_i - a)) - np.log((y_j + a) / (n_j + a0 - y_j - a)))
            z = d / np.sqrt(1 / (y_i + a) + 1 / (y_j + a))
            baris.append({"periode": p, "istilah": w, "post_periode": y_i,
                          "persen_post_periode": round(100 * y_i / (final["periode"] == p).sum(), 1),
                          "post_periode_lain": y_j, "z": round(z, 2)})
    t = pd.DataFrame(baris).sort_values(["periode", "z", "istilah"], ascending=[True, False, True])
    return t.groupby("periode").head(n_atas)


def deskriptif(basis, keluar, final):
    per_hash = final["user_hash"].value_counts()
    metrik = [
        ("dataset", "post_basis_tanpa_resmi_media", len(basis)),
        ("dataset", "post_dikeluarkan_tk3", len(keluar)),
        ("dataset", "post_final", len(final)),
        ("dataset", "tanggal_awal", final["tanggal_wib"].min()),
        ("dataset", "tanggal_akhir", final["tanggal_wib"].max()),
        ("validasi", "post_id_unik", final["post_id"].is_unique),
        ("validasi", "text_sentiment_kosong", (final["text_sentiment"] == "").sum()),
        ("validasi", "text_embedding_kosong", (final["text_embedding"] == "").sum()),
        ("validasi", "text_topic_repr_kosong", (final["text_topic_repr"] == "").sum()),
        ("validasi", "n_like_kosong", (final["n_like"] == "").sum()),
        ("validasi", "n_quote_kosong", (final["n_quote"] == "").sum()),
        ("validasi", "content_type_kosong", (final["content_type"] == "").sum()),
        ("validasi", "text_truncated_tidak_diketahui", (final["text_truncated"] == "").sum()),
        ("validasi", "post_dalam_grup_teks_identik", (final["teks_berulang_n"].astype(int) > 1).sum()),
        ("validasi", "grup_teks_identik", final.loc[final["teks_berulang_grup"] != "", "teks_berulang_grup"].nunique()),
        ("validasi", "post_teks_pendek", (final["teks_pendek"] == "True").sum()),
        ("penulis", "hash_penulis_unik", final["user_hash"].nunique()),
        ("penulis", "hash_dengan_1_post", (per_hash == 1).sum()),
        ("penulis", "persen_post_dari_10_hash_teraktif", round(100 * per_hash.head(10).sum() / len(final), 1)),
        ("penulis", "post_maks_satu_hash", per_hash.iloc[0]),
    ]
    t = pd.DataFrame(metrik, columns=["bagian", "metrik", "nilai"])
    tulis(t, "deskriptif.csv")
    return t


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    GAMBAR.mkdir(parents=True, exist_ok=True)
    basis, keluar, final = kunci_dataset()
    persiapan = tabel_persiapan(keluar)
    assert persiapan.loc[len(persiapan) - 3, "total"] == len(final), "tabel persiapan tidak cocok dengan dataset final"
    ring = ringkasan(final)
    mingguan(final)
    engagement(final)
    konten(final)
    d = deskriptif(basis, keluar, final)
    with pd.option_context("display.width", 160, "display.max_columns", 20):
        print(persiapan.to_string(index=False), "\n")
        print(ring.to_string(index=False), "\n")
        print(d.to_string(index=False))
    print(f"\nOK: dataset_final.csv = {len(final)} post (4162 - {len(keluar)} dikeluarkan).")


if __name__ == "__main__":
    main()
