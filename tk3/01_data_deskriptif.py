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
# Palet kategoris 3 seri, sudah dicek pemisahan buta warna; teks memakai tinta, bukan warna seri.
WARNA = {"Periode 1": "#2a78d6", "Periode 2": "#eb6834", "Periode 3": "#1baf7a"}
TINTA, TINTA_2, GRID, GARIS, PERMUKAAN = "#0b0b0b", "#52514e", "#e8e7e3", "#bdbcb6", "#ffffff"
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
    return f"{d.day} {BULAN[d.month - 1]}"


def teratas(counter, n):
    """most_common dengan urutan abjad untuk jumlah yang sama, supaya keluaran deterministik."""
    return sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))[:n]


def senin(tanggal):
    t = pd.to_datetime(tanggal)
    return (t - pd.to_timedelta(t.dt.day_of_week, unit="D")).dt.strftime("%Y-%m-%d")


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
    t = t.astype(object)  # baris persentase berupa teks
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

    gambar_mingguan(m, len(final))
    return m


def gaya(ax):
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(GARIS)
    ax.tick_params(colors=TINTA_2, labelsize=8, length=0)
    ax.grid(axis="y", color=GRID, lw=0.6)
    ax.set_axisbelow(True)


def judul(fig, utama, sub):
    fig.text(0.012, 0.975, utama, fontsize=11, weight="bold", color=TINTA, va="top")
    fig.text(0.012, 0.915, sub, fontsize=8.5, color=TINTA_2, va="top")


def gambar_mingguan(m, n_final):
    mulai = pd.to_datetime(m["minggu"])
    kamis = mulai + pd.Timedelta(days=3)  # warna mengikuti periode yang memuat sebagian besar hari minggu itu
    periode = [next((nama for nama, a, b in PERIODE.values() if pd.Timestamp(a) <= k <= pd.Timestamp(b)),
                    "Periode 1") for k in kamis]
    terpotong = (m["hari_kena_batas"] == 7) & ~m["minggu_tidak_penuh"]

    fig, ax = plt.subplots(figsize=(7.2, 3.9))
    fig.subplots_adjust(left=0.07, right=0.985, top=0.74, bottom=0.2)
    for x, y, p, arsir in zip(mulai, m["post"], periode, terpotong):
        ax.bar(x + pd.Timedelta(hours=12), y, width=6, align="edge", color=WARNA[p], lw=0,
               edgecolor=PERMUKAAN, hatch="////" if arsir else None)
    gaya(ax)
    puncak = m["post"].max()
    ax.set_ylim(0, puncak * 1.22)
    ax.set_ylabel("Post per minggu", fontsize=8.5, color=TINTA_2)

    sebelum_p2 = mulai < pd.Timestamp("2026-08-31")
    di_p2 = (mulai >= pd.Timestamp("2026-08-31")) & (mulai < pd.Timestamp("2026-09-21"))
    for i in [m["post"].idxmax(), m.loc[sebelum_p2, "post"].idxmax(), m.loc[di_p2, "post"].idxmax()]:
        ax.text(mulai[i] + pd.Timedelta(days=3.5), m.loc[i, "post"] + puncak * 0.02, ribuan(m.loc[i, "post"]),
                ha="center", va="bottom", fontsize=8, color=TINTA, zorder=5,
                bbox={"boxstyle": "square,pad=0.1", "fc": PERMUKAAN, "ec": "none"})
    awal = m.index[m["minggu_tidak_penuh"]][0]
    ax.text(mulai[awal] + pd.Timedelta(days=3.5), m.loc[awal, "post"] + puncak * 0.02, "5 hari",
            ha="center", va="bottom", fontsize=7, color=TINTA_2)
    akhir = m["post"].idxmax()
    ax.annotate("termasuk pengambilan\nulang 18–25 Okt", xy=(mulai[akhir], puncak * 0.8),
                xytext=(mulai[akhir] - pd.Timedelta(days=15), puncak * 0.6), fontsize=7, color=TINTA_2,
                ha="center", arrowprops={"arrowstyle": "-", "color": TINTA_2, "lw": 0.6})

    for i, (t, _) in enumerate(PERISTIWA, start=1):
        x = pd.Timestamp(t) + pd.Timedelta(hours=12)
        ax.plot([x, x], [0, puncak * 1.12], color=TINTA_2, lw=0.6, ls=(0, (2, 2)), zorder=1)
        ax.scatter([x], [puncak * 1.15], s=95, color=PERMUKAAN, edgecolor=TINTA_2, lw=0.7, zorder=3)
        ax.text(x, puncak * 1.15, str(i), ha="center", va="center", fontsize=6.5, color=TINTA, zorder=4)

    ax.xaxis.set_major_locator(mdates.MonthLocator())
    ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda x, _: tgl_id(mdates.num2date(x))))
    ax.set_xlim(pd.Timestamp("2026-06-28"), pd.Timestamp("2026-10-27"))

    judul(fig, "Post naik saat pendaftaran dibuka dan saat uang saku terlambat cair",
          f"Jumlah post X per minggu (Senin–Minggu, WIB), dataset final n = {ribuan(n_final)}")
    tangan = [Patch(color=WARNA[p], label=f"{p} ({tgl_id(pd.Timestamp(a))}–{tgl_id(pd.Timestamp(b))})")
              for p, a, b in PERIODE.values()]
    tangan.append(Patch(facecolor=TINTA_2, edgecolor=PERMUKAAN, hatch="////", lw=0,
                        label="semua hari terkena batas kolektor"))
    fig.legend(handles=tangan, loc="upper left", bbox_to_anchor=(0.005, 0.86), ncol=4, fontsize=7.2,
               frameon=False, handlelength=1.2, columnspacing=1.2)
    catatan = ("Jadwal: (1) 15 Jul daftar peserta Batch I   (2) 7 Agu pengumuman Batch I   (3) 10 Agu mulai magang Batch I\n"
               "(4) 21 Agu daftar mitra Batch 2   (5) 3 Sep daftar peserta Batch 2   (6) 18 Sep pengumuman Batch 2\n"
               "Batang berarsir: kolektor terkena batas setiap hari, jumlah sebenarnya bisa lebih besar.")
    fig.text(0.012, 0.02, catatan, fontsize=6.8, color=TINTA_2, va="bottom")
    fig.savefig(GAMBAR / "g1_post_mingguan.png", dpi=300, facecolor=PERMUKAAN)
    plt.close(fig)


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

    gambar_like(t)
    return t


def gambar_like(t):
    t = t.set_index("periode")
    fig, ax = plt.subplots(figsize=(7.2, 2.7))
    fig.subplots_adjust(left=0.12, right=0.6, top=0.76, bottom=0.2)
    for y, p in enumerate(reversed(URUT)):
        q1, med, q3 = (np.log1p(t.loc[p, k]) for k in ("n_like_q1", "n_like_median", "n_like_q3"))
        ax.plot([q1, q3], [y, y], color=WARNA[p], lw=6, solid_capstyle="round", alpha=0.35)
        ax.scatter([med], [y], s=70, color=WARNA[p], edgecolor=PERMUKAAN, lw=1.5, zorder=3)
        ax.text(med, y + 0.28, f"median {t.loc[p, 'n_like_median']:g}", ha="center", fontsize=7.5, color=TINTA)
        info = (f"n = {ribuan(int(t.loc[p, 'n']))}   umur post {t.loc[p, 'umur_post_saat_metrik_median_hari']:.0f} hari"
                f"   tanpa like {str(t.loc[p, 'n_like_persen_nol']).replace('.', ',')}%")
        ax.text(1.03, y, info, transform=ax.get_yaxis_transform(), va="center", fontsize=7.2, color=TINTA_2)
    ax.set_yticks(range(3), list(reversed(URUT)), fontsize=8.5, color=TINTA)
    tik = [0, 1, 10, 100, 1000]
    ax.set_xticks(np.log1p(tik), [ribuan(v) for v in tik])
    ax.set_xlim(-0.2, np.log1p(1500))
    ax.set_ylim(-0.6, 2.7)
    gaya(ax)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=GRID, lw=0.6)
    ax.set_xlabel("Like per post (skala logaritmik)", fontsize=8, color=TINTA_2)
    judul(fig, "Like Periode 3 rendah karena post baru berumur sekitar 5 hari saat diambil",
          "Titik = median, batang = kuartil 1 sampai 3. Metrik diambil sekali pada 26 Oktober 2026.")
    fig.savefig(GAMBAR / "g2_like_periode.png", dpi=300, facecolor=PERMUKAAN)
    plt.close(fig)


def gambar_istilah(pembeda, final, n_atas=8):
    """Small multiples istilah paling khas; nama bulan dilewati karena hanya menandai waktu."""
    bulan = {"juli", "agustus", "september", "oktober", "november"}
    fig, axes = plt.subplots(1, 3, figsize=(7.2, 3.4))
    fig.subplots_adjust(left=0.13, right=0.985, top=0.71, bottom=0.17, wspace=0.95)
    tema = {"Periode 1": "akses dan kelayakan akun", "Periode 2": "wawancara, harapan, dan gaji",
            "Periode 3": "pencairan uang saku"}
    for ax, p in zip(axes, URUT):
        d = pembeda[(pembeda["periode"] == p) & ~pembeda["istilah"].isin(bulan)].head(n_atas).iloc[::-1]
        ax.barh(d["istilah"], d["persen_post_periode"], color=WARNA[p], height=0.7)
        for y, v in enumerate(d["persen_post_periode"]):
            ax.text(v + 0.25, y, f"{v:.1f}%".replace(".", ","), va="center", fontsize=7, color=TINTA)
        ax.set_xlim(0, pembeda["persen_post_periode"].max() * 1.35)
        gaya(ax)
        ax.grid(False)
        ax.set_xticks([])
        ax.spines["bottom"].set_visible(False)
        ax.tick_params(axis="y", labelsize=8, colors=TINTA)
        n = (final["periode"] == p).sum()
        ax.set_title(f"{p} (n = {ribuan(n)})\n{tema[p]}", fontsize=8.5, color=TINTA, loc="left")
    judul(fig, "Fokus percakapan bergeser dari kelayakan akun ke pencairan uang saku",
          "Istilah paling khas tiap periode; batang = % post periode itu yang memuat istilah")
    fig.text(0.012, 0.02, "Diurutkan menurut skor z log-odds berbobot dengan prior Dirichlet (Monroe dkk. 2008) terhadap"
             " dua periode lain.\nNama bulan dilewati. Label tema adalah tafsiran peneliti atas daftar istilah.",
             fontsize=6.8, color=TINTA_2, va="bottom")
    fig.savefig(GAMBAR / "g3_istilah_khas.png", dpi=300, facecolor=PERMUKAAN)
    plt.close(fig)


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
    pembeda = istilah_pembeda(final)
    tulis(pembeda, "istilah_pembeda_periode.csv")
    gambar_istilah(pembeda, final)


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
