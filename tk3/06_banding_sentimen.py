"""Perbandingan metode sentimen pada label manual yang sama.

    python tk3/06_banding_sentimen.py prediksi   # leksikon, ML, dan embedding beku
    python tk3/06_banding_sentimen.py evaluasi   # semua metode, termasuk LLM bila hasilnya sudah ada

Data uji: 181 post dengan label final positif, netral, atau negatif. Pengaturan ditetapkan
sebelum skor metode baru dilihat dan tidak disetel pada data uji.
Sumber luar (unduh ke tk3/lokal/sumber/, lihat tk3/README.md bagian 9): leksikon InSet dan data latih SmSA.
"""
import argparse
import hashlib
import re

import numpy as np
import pandas as pd
from scipy.stats import binomtest
from sklearn.feature_extraction.text import CountVectorizer, TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, cohen_kappa_score, confusion_matrix,
                             precision_recall_fscore_support)
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import make_pipeline
from sklearn.svm import LinearSVC

from umum import LOKAL, TK3, baca, muat, simpan

KELAS = ["negatif", "netral", "positif"]
SEED = 42
N_BOOTSTRAP = 2000
ACUAN = "dl_b_roberta"  # acuan uji selisih
TERPILIH = "llm_opus_few"  # dipakai untuk hasil utama
SUMBER = LOKAL / "sumber"
OUT = TK3 / "output"
PRED = OUT / "banding_prediksi.csv"
PRED_LLM = OUT / "llm_prediksi.csv"
MODEL_EMBEDDING = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
SHA256 = {
    "inset_negative.tsv": "b8d4b231077967d0",
    "inset_positive.tsv": "4d0dc2a6b2fe88a4",
    "smsa_train.tsv": "50f38ceed9b31521",
}
NEGASI = {"tidak", "tak", "bukan", "belum", "jangan", "tanpa", "gak", "ga", "nggak", "ngga", "enggak",
          "gk", "tdk", "blm", "bkn", "kagak"}
KETERANGAN = {
    "baseline_mayoritas": ("Baseline", "Selalu menebak kelas terbanyak", "-"),
    "aturan_inset": ("Rule-based", "Leksikon InSet + negasi", "-"),
    "ml_bow_nb": ("Machine learning", "BoW + Naive Bayes", "SmSA"),
    "ml_bow_lr": ("Machine learning", "BoW + Logistic Regression", "SmSA"),
    "ml_tfidf_lr": ("Machine learning", "TF-IDF + Logistic Regression", "SmSA"),
    "ml_tfidf_svm": ("Machine learning", "TF-IDF + Linear SVM", "SmSA"),
    "cv_tfidf_lr": ("Machine learning", "TF-IDF + Logistic Regression", "label tim, 5-fold"),
    "emb_minilm_lr": ("Embedding beku + ML", "MiniLM + Logistic Regression", "SmSA"),
    "cv_minilm_lr": ("Embedding beku + ML", "MiniLM + Logistic Regression", "label tim, 5-fold"),
    "dl_a_indobert": ("Deep learning", "IndoBERT (model A)", "SmSA, pretrained"),
    "dl_b_roberta": ("Deep learning", "RoBERTa Indonesia (model B)", "SmSA, pretrained"),
    "llm_opus_zero": ("LLM", "Claude Opus 5.5 zero-shot", "prompt"),
    "llm_opus_few": ("LLM", "Claude Opus 5.5 few-shot", "prompt + 6 contoh buatan"),
    "llm_opus_zero_balik": ("LLM (uji stabilitas)", "Claude Opus 5.5 zero-shot, urutan label dibalik", "prompt"),
    "llm_haiku_zero": ("LLM", "Claude Haiku 5.5 zero-shot", "prompt"),
    "llm_haiku_few": ("LLM", "Claude Haiku 5.5 few-shot", "prompt + 6 contoh buatan"),
    "llm_haiku_zero_balik": ("LLM (uji stabilitas)", "Claude Haiku 5.5 zero-shot, urutan label dibalik", "prompt"),
}


def data_uji():
    anotasi = baca(OUT / "anotasi_final.csv")[["post_id", "sentimen_final"]]
    df = anotasi[anotasi["sentimen_final"].isin(KELAS)].merge(
        muat(True)[["post_id", "text_sentiment", "text_embedding", "split_group_id"]],
        on="post_id", how="left", validate="one_to_one")
    assert len(df) == 181 and df["text_sentiment"].notna().all()
    return df


def cek_sumber():
    for nama, awal in SHA256.items():
        path = SUMBER / nama
        if not path.exists():
            raise SystemExit(f"{path} belum ada. Lihat cara mengunduhnya di tk3/README.md bagian 9.")
        assert hashlib.sha256(path.read_bytes()).hexdigest().startswith(awal), f"isi {nama} berbeda dari acuan"


# ------------------------------------------------------------------ rule-based

def muat_inset():
    """Gabungkan kamus positif dan negatif. Kata yang ada di keduanya dijumlahkan bobotnya."""
    kamus = {}
    for nama in ("inset_positive.tsv", "inset_negative.tsv"):
        t = pd.read_csv(SUMBER / nama, sep="\t").dropna()
        for kata, bobot in zip(t["word"].str.lower().str.strip(), t["weight"]):
            kamus[kata] = kamus.get(kata, 0) + float(bobot)
    return kamus


def prediksi_inset(teks, kamus):
    """Frasa terpanjang (maksimal 3 kata) dicocokkan lebih dulu; negasi di 2 kata sebelumnya membalik bobot.

    Skor > 0 positif, < 0 negatif, dan 0 (termasuk tanpa kata kamus) netral.
    """
    hasil, tercakup = [], []
    for t in teks:
        kata = re.findall(r"[a-z]+", re.sub(r"\[[A-Z]+\]", " ", t).lower())
        skor, i, kena = 0.0, 0, 0
        while i < len(kata):
            for n in (3, 2, 1):
                frasa = " ".join(kata[i:i + n])
                if i + n <= len(kata) and frasa in kamus and frasa not in NEGASI:
                    balik = any(k in NEGASI for k in kata[max(0, i - 2):i])
                    skor += -kamus[frasa] if balik else kamus[frasa]
                    kena += 1
                    i += n
                    break
            else:
                i += 1
        hasil.append("positif" if skor > 0 else "negatif" if skor < 0 else "netral")
        tercakup.append(kena > 0)
    print(f"InSet: {len(kamus)} entri, {np.mean(tercakup):.1%} post memuat kata kamus")
    return hasil


# ------------------------------------------------------------------ ML dan embedding

def muat_smsa():
    t = pd.read_csv(SUMBER / "smsa_train.tsv", sep="\t", header=None, names=["teks", "label"], quoting=3)
    t = t.drop_duplicates("teks").reset_index(drop=True)
    t["label"] = t["label"].map({"positive": "positif", "neutral": "netral", "negative": "negatif"})
    assert t["label"].notna().all()
    print("SmSA latih tanpa duplikat:", len(t), t["label"].value_counts().to_dict())
    return t


def bersih(teks):
    """Placeholder dibuang agar sama dengan SmSA yang tidak memuatnya."""
    return [re.sub(r"\[[A-Z]+\]", " ", t).lower() for t in teks]


def lr():
    return LogisticRegression(max_iter=2000, class_weight="balanced", random_state=SEED)


def vek(jenis):
    return jenis(ngram_range=(1, 2), min_df=2, token_pattern=r"(?u)\b\w+\b")


def embedding(teks, nama):
    path = LOKAL / f"emb_{nama}.npz"
    kunci = hashlib.sha256("\n".join(teks).encode("utf-8")).hexdigest()
    if path.exists():
        c = np.load(path)
        if str(c["kunci"]) == kunci:
            return c["vektor"]
    from sentence_transformers import SentenceTransformer
    v = SentenceTransformer(MODEL_EMBEDDING).encode(teks, batch_size=32, normalize_embeddings=True)
    np.savez(path, kunci=np.array(kunci), vektor=v)
    return v


def lipat(df, buat_model, fitur):
    """Prediksi out-of-fold. Semua langkah yang belajar dari data di-fit ulang pada fold latih saja."""
    y, hasil = df["sentimen_final"].to_numpy(), np.empty(len(df), dtype=object)
    grup = df["split_group_id"].where(df["split_group_id"].ne(""), df["post_id"])
    cv = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=SEED)
    for latih, uji in cv.split(np.zeros(len(df)), y, grup):
        hasil[uji] = buat_model().fit(fitur[latih], y[latih]).predict(fitur[uji])
    assert all(h in KELAS for h in hasil)
    return hasil


def prediksi():
    cek_sumber()
    df, smsa = data_uji(), muat_smsa()
    uji = bersih(df["text_sentiment"])
    # Jika ada teks uji yang sama dengan data latih, hasilnya bocor.
    assert not set(" ".join(t.split()) for t in uji) & set(" ".join(t.split()) for t in bersih(smsa["teks"]))
    x, y = bersih(smsa["teks"]), smsa["label"]
    out = df[["post_id", "sentimen_final"]].copy()
    out["baseline_mayoritas"] = df["sentimen_final"].mode()[0]
    out["aturan_inset"] = prediksi_inset(df["text_sentiment"], muat_inset())
    for nama, model in {
        "ml_bow_nb": make_pipeline(vek(CountVectorizer), MultinomialNB()),
        "ml_bow_lr": make_pipeline(vek(CountVectorizer), lr()),
        "ml_tfidf_lr": make_pipeline(vek(TfidfVectorizer), lr()),
        "ml_tfidf_svm": make_pipeline(vek(TfidfVectorizer), LinearSVC(class_weight="balanced", random_state=SEED)),
    }.items():
        out[nama] = model.fit(x, y).predict(uji)
        print("selesai:", nama)
    out["cv_tfidf_lr"] = lipat(df, lambda: make_pipeline(vek(TfidfVectorizer), lr()), np.array(uji, dtype=object))
    e_uji, e_smsa = embedding(uji, "uji181"), embedding(x, "smsa")
    out["emb_minilm_lr"] = lr().fit(e_smsa, y).predict(e_uji)
    out["cv_minilm_lr"] = lipat(df, lr, e_uji)
    dl = baca(OUT / "sentimen_per_post.csv")
    out = out.merge(dl[["post_id", "label_a", "label_b"]], on="post_id", validate="one_to_one")
    out = out.rename(columns={"label_a": "dl_a_indobert", "label_b": "dl_b_roberta"})
    simpan(out, PRED)


# ------------------------------------------------------------------ evaluasi

def macro_f1(y, p):
    """Macro-F1 tiga kelas. Label di luar tiga kelas (LLM tidak valid) tetap dihitung salah."""
    f = []
    for k in KELAS:
        tp = np.sum((y == k) & (p == k))
        penyebut = np.sum(y == k) + np.sum(p == k)
        f.append(2 * tp / penyebut if penyebut else 0.0)
    return float(np.mean(f))


def holm(p):
    urut, hasil, maks = np.argsort(p), np.empty(len(p)), 0.0
    for i, idx in enumerate(urut):
        maks = max(maks, min(1.0, p[idx] * (len(p) - i)))
        hasil[idx] = maks
    return hasil


def evaluasi():
    df = baca(PRED)
    if PRED_LLM.exists():
        df = df.merge(baca(PRED_LLM), on="post_id", how="left", validate="one_to_one")
        assert df.notna().all().all(), "prediksi LLM tidak lengkap"
    else:
        print("llm_prediksi.csv belum ada, jadi LLM belum ikut dibandingkan")
    assert len(df) == 181
    y = df["sentimen_final"].to_numpy()
    metode = [m for m in KETERANGAN if m in df]
    acak = np.random.default_rng(SEED)
    sampel = [acak.integers(0, len(y), len(y)) for _ in range(N_BOOTSTRAP)]
    boot = {m: np.array([macro_f1(y[i], df[m].to_numpy()[i]) for i in sampel]) for m in metode}
    acuan_benar = df[ACUAN].to_numpy() == y

    ringkas, per_kelas = [], []
    for m in metode:
        p = df[m].to_numpy()
        pr, rc, f1, n = precision_recall_fscore_support(y, p, labels=KELAS, zero_division=0)
        assert abs(f1.mean() - macro_f1(y, p)) < 1e-9
        for i, k in enumerate(KELAS):
            per_kelas.append({"metode": m, "kelas": k, "precision": pr[i], "recall": rc[i], "f1": f1[i], "n": n[i]})
        bawah, atas = np.percentile(boot[m], [2.5, 97.5])
        beda = np.percentile(boot[m] - boot[ACUAN], [2.5, 97.5])
        benar = p == y
        hanya_m, hanya_acuan = int(np.sum(benar & ~acuan_benar)), int(np.sum(~benar & acuan_benar))
        jumlah = hanya_m + hanya_acuan
        ringkas.append({
            "metode": m, "pendekatan": KETERANGAN[m][0], "detail": KETERANGAN[m][1], "data_latih": KETERANGAN[m][2],
            "macro_f1": f1.mean(), "ci_bawah": bawah, "ci_atas": atas, "accuracy": accuracy_score(y, p),
            "f1_negatif": f1[0], "f1_netral": f1[1], "f1_positif": f1[2], "kappa_vs_manusia": cohen_kappa_score(y, p),
            "n_prediksi_negatif": int(np.sum(p == "negatif")), "n_tidak_valid": int(np.sum(~np.isin(p, KELAS))),
            "beda_f1_vs_b": f1.mean() - macro_f1(y, df[ACUAN].to_numpy()), "beda_ci_bawah": beda[0],
            "beda_ci_atas": beda[1], "hanya_metode_benar": hanya_m, "hanya_b_benar": hanya_acuan,
            "p_mcnemar": np.nan if m == ACUAN else (binomtest(hanya_m, jumlah).pvalue if jumlah else 1.0),
        })
    r = pd.DataFrame(ringkas)
    uji = r["metode"].ne(ACUAN)
    r.loc[uji, "p_holm"] = holm(r.loc[uji, "p_mcnemar"].to_numpy())
    r = r.sort_values("macro_f1", ascending=False).reset_index(drop=True)
    simpan(r.round(4), OUT / "banding_sentimen.csv")
    simpan(pd.DataFrame(per_kelas).round(4), OUT / "banding_sentimen_kelas.csv")
    print(r[["metode", "macro_f1", "ci_bawah", "ci_atas", "accuracy", "f1_negatif", "f1_netral", "f1_positif",
             "n_prediksi_negatif", "n_tidak_valid", "beda_ci_bawah", "beda_ci_atas", "p_holm"]].round(3).to_string(index=False))
    if TERPILIH in df:
        cm = pd.DataFrame(confusion_matrix(y, df[TERPILIH], labels=KELAS), index=KELAS, columns=KELAS)
        simpan(cm.rename_axis("label_manual").reset_index(), OUT / "confusion_llm.csv")
    grafik(r)


def grafik(r):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({"font.family": ["Segoe UI", "DejaVu Sans"], "font.size": 9})
    # Uji stabilitas prompt bukan metode tersendiri, jadi tidak masuk grafik.
    r = r[~r["metode"].str.endswith("_balik")].reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(7.2, 1.2 + 0.34 * len(r)))
    for i, b in r.iterrows():
        warna = "#257de0" if b["metode"] == TERPILIH else "#8a8a8a"
        ax.plot([b["ci_bawah"], b["ci_atas"]], [i, i], color=warna, linewidth=2, solid_capstyle="round")
        ax.scatter(b["macro_f1"], i, s=44, color=warna, edgecolor="white", linewidth=1.5, zorder=3)
        ax.text(max(b["ci_atas"], b["macro_f1"]) + 0.012, i, f"{b['macro_f1']:.3f}".replace(".", ","),
                va="center", fontsize=8, color="#191919")
    label = [f"{b['pendekatan']}: {b['detail']}" + (f" ({b['data_latih']})" if "5-fold" in b["data_latih"] else "")
             for _, b in r.iterrows()]
    ax.set_yticks(range(len(r)), label)
    ax.invert_yaxis()
    ax.set(xlim=(0, 1.08), xticks=[0, 0.2, 0.4, 0.6, 0.8, 1.0], xticklabels=["0", "0,2", "0,4", "0,6", "0,8", "1,0"],
           xlabel="Macro-F1 pada 181 post berlabel manual (garis = interval bootstrap 95%)")
    ax.grid(axis="x", color="#e7e7e7", linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0, colors="#666666")
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.set_title("Perbandingan metode klasifikasi sentimen (biru = metode hasil utama)", loc="left", fontsize=10.5, fontweight="bold")
    path = TK3 / "gambar/banding_sentimen.png"
    fig.savefig(path, dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("tersimpan:", path.name)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("perintah", choices=["prediksi", "evaluasi"])
    {"prediksi": prediksi, "evaluasi": evaluasi}[p.parse_args().perintah]()
