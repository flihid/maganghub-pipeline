"""Pemodelan topik BERTopic (RQ1).

    python tk3/02_topik.py coba                      # bandingkan semua konfigurasi
    python tk3/02_topik.py pilih --konfig leaf_80_reduksi  # simpan topik untuk satu konfigurasi
    python tk3/02_topik.py pilih --konfig leaf_80_reduksi --kandidat   # hanya untuk dibaca
Tambahkan --final setelah dataset_final.csv dikunci.
"""
import argparse
import time

import numpy as np
import pandas as pd
from bertopic import BERTopic
from bertopic.dimensionality import BaseDimensionalityReduction
from gensim.corpora import Dictionary
from gensim.models.coherencemodel import CoherenceModel
from hdbscan import HDBSCAN
from sklearn.cluster import KMeans
from sklearn.feature_extraction.text import CountVectorizer
from umap import UMAP

from umum import LOKAL, TK3, baca, folder, muat, sidik, simpan

MODEL_EMBEDDING = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
SEED = 42
STOPWORD_KUERI = ["maganghub", "magang", "hub"]
POLA_TOKEN = r"(?u)\b[a-z][a-z]+\b"
N_KATA = 10
MIN_DF = 2

KONFIG = {f"leaf_{m}": {"metode": "hdbscan_leaf", "min_cluster_size": m, "min_samples": 5}
          for m in (15, 25, 40, 60, 80)}
# Pengurangan outlier (rencana TK1): outlier dipindah ke topik dengan kata paling mirip.
# Post yang kemiripannya di bawah ambang tetap menjadi outlier.
KONFIG |= {f"leaf_{m}_reduksi": {"metode": "hdbscan_leaf", "min_cluster_size": m, "min_samples": 5,
                                 "ambang_reduksi": 0.1} for m in (60, 80)}
KONFIG |= {f"kmeans_{k}": {"metode": "kmeans", "ruang": "umap", "n_clusters": k} for k in (8, 10, 12, 15)}
# KMeans di embedding asli: kelompok kecil yang dipisahkan UMAP tidak menghabiskan jatah topik.
KONFIG |= {f"kmeans_asli_{k}": {"metode": "kmeans", "ruang": "embedding", "n_clusters": k}
           for k in (8, 10, 12, 15)}


def ambil_embedding(df):
    """Embedding text_embedding. Cache dicocokkan dengan post_id dan isi teks."""
    path = LOKAL / "embedding_minilm.npz"
    kunci = [f"{i}:{s}" for i, s in zip(df["post_id"], sidik(df["text_embedding"]))]
    if path.exists():
        cache = np.load(path)
        posisi = {k: n for n, k in enumerate(cache["kunci"].tolist())}
        if all(k in posisi for k in kunci):
            print("embedding: memakai cache")
            return cache["vektor"][[posisi[k] for k in kunci]]
    from sentence_transformers import SentenceTransformer
    mulai = time.time()
    model = SentenceTransformer(MODEL_EMBEDDING)
    vektor = model.encode(df["text_embedding"].tolist(), batch_size=64, normalize_embeddings=True)
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez(path, kunci=np.array(kunci), vektor=vektor)
    print(f"embedding: {vektor.shape}, {time.time() - mulai:.0f} detik")
    return vektor


def siapkan_dokumen(df):
    kosong = df["text_topic_repr"].str.strip().eq("")
    print(f"text_topic_repr kosong: {kosong.sum()} (diganti text_embedding huruf kecil)")
    return df["text_topic_repr"].where(~kosong, df["text_embedding"].str.lower()).tolist()


def buat_kosakata(dokumen):
    """Kata dan bigram yang muncul di minimal MIN_DF post.

    Daftarnya dibuat per post karena BERTopic menghitung min_df per TOPIK. Kalau min_df
    diberikan langsung ke BERTopic, kata yang hanya muncul di satu topik ikut terbuang,
    padahal kata itu justru paling khas.
    """
    v = CountVectorizer(ngram_range=(1, 2), min_df=MIN_DF, token_pattern=POLA_TOKEN,
                        stop_words=STOPWORD_KUERI).fit(dokumen)
    return sorted(v.vocabulary_)


def reduksi(vektor):
    return UMAP(n_neighbors=15, n_components=5, min_dist=0.0, metric="cosine",
                random_state=SEED).fit_transform(vektor)


def latih(dokumen, vektor, vektor_umap, konfig, kosakata):
    """Latih satu konfigurasi. UMAP sudah dihitung sekali dan dipakai bersama."""
    masukan = vektor if konfig.get("ruang") == "embedding" else vektor_umap
    if konfig["metode"] == "kmeans":
        klaster = KMeans(n_clusters=konfig["n_clusters"], random_state=SEED, n_init=10)
    else:
        klaster = HDBSCAN(min_cluster_size=konfig["min_cluster_size"], min_samples=konfig["min_samples"],
                          metric="euclidean", cluster_selection_method="leaf")
    vectorizer = CountVectorizer(ngram_range=(1, 2), token_pattern=POLA_TOKEN,
                                 stop_words=STOPWORD_KUERI, vocabulary=kosakata)
    model = BERTopic(umap_model=BaseDimensionalityReduction(), hdbscan_model=klaster,
                     vectorizer_model=vectorizer)
    topik, _ = model.fit_transform(dokumen, embeddings=masukan)
    if "ambang_reduksi" in konfig:
        topik = model.reduce_outliers(dokumen, topik, strategy="c-tf-idf", threshold=konfig["ambang_reduksi"])
        model.update_topics(dokumen, topics=topik, vectorizer_model=vectorizer)
    return model, np.array(topik)


def kata_unigram(model, topik, topic_id):
    """Sepuluh unigram dengan bobot c-TF-IDF tertinggi."""
    baris = sorted(set(topik.tolist())).index(topic_id)
    assert model.c_tf_idf_.shape[0] == len(set(topik.tolist()))
    bobot = model.c_tf_idf_[baris].toarray().ravel()
    fitur = model.vectorizer_model.get_feature_names_out()
    urut = (i for i in np.argsort(-bobot, kind="stable") if bobot[i] > 0 and " " not in fitur[i])
    return [fitur[i] for _, i in zip(range(N_KATA), urut)]


def hitung_metrik(model, topik, token, kamus):
    ids = sorted(set(topik.tolist()) - {-1})
    hasil = {"n_topik": len(ids), "outlier_pct": round(100 * float(np.mean(topik == -1)), 1)}
    if not ids:
        return hasil | {"topik_terbesar_pct": np.nan, "topik_terkecil_n": 0, "topik_kurang_kata": 0, "npmi": np.nan, "diversity": np.nan}
    jumlah = [int(np.sum(topik == t)) for t in ids]
    kata = [kata_unigram(model, topik, t) for t in ids]
    # Topik yang terlalu kecil bisa punya kurang dari 10 kata. NPMI dikosongkan agar tidak
    # dibandingkan dengan konfigurasi lain, dan konfigurasinya tidak lolos patokan.
    kurang = sum(len(k) < N_KATA for k in kata)
    npmi = np.nan if kurang else CoherenceModel(
        topics=kata, texts=token, dictionary=kamus, coherence="c_npmi",
        topn=N_KATA, processes=1).get_coherence()
    semua = [k for daftar in kata for k in daftar]
    return hasil | {
        "topik_terbesar_pct": round(100 * max(jumlah) / len(topik), 1),
        "topik_terkecil_n": min(jumlah), "topik_kurang_kata": kurang,
        "npmi": round(float(npmi), 4),
        "diversity": round(len(set(semua)) / len(semua), 3),
    }


def coba(df, out):
    dokumen = siapkan_dokumen(df)
    vektor = ambil_embedding(df)
    vektor_umap = reduksi(vektor)
    analyzer = CountVectorizer(token_pattern=POLA_TOKEN, stop_words=STOPWORD_KUERI).build_analyzer()
    token = [analyzer(d) for d in dokumen]
    kamus = Dictionary(token)
    kosakata = buat_kosakata(dokumen)
    baris, daftar_kata = [], []
    for nama, konfig in KONFIG.items():
        mulai = time.time()
        model, topik = latih(dokumen, vektor, vektor_umap, konfig, kosakata)
        metrik = hitung_metrik(model, topik, token, kamus)
        metrik["lolos_patokan"] = bool(metrik["n_topik"] >= 2 and metrik["outlier_pct"] <= 40
                                       and metrik["topik_kurang_kata"] == 0
                                       and metrik["topik_terbesar_pct"] <= 50)
        baris.append({"konfig": nama, "n_post": len(df), **konfig, **metrik,
                      "min_df_per_post": MIN_DF, "umap": "n_neighbors=15;n_components=5;min_dist=0.0;metric=cosine", "seed": SEED,
                      "detik": round(time.time() - mulai)})
        for t in sorted(set(topik.tolist()) - {-1}):
            daftar_kata.append({"konfig": nama, "topic_id": t, "n": int(np.sum(topik == t)),
                                "kata": ", ".join(kata_unigram(model, topik, t))})
        print(nama, metrik)
    simpan(pd.DataFrame(baris), out / "eksperimen_topik.csv")
    simpan(pd.DataFrame(daftar_kata), out / "eksperimen_topik_kata.csv")


def pilih(df, out, nama):
    dokumen = siapkan_dokumen(df)
    vektor = ambil_embedding(df)
    model, topik = latih(dokumen, vektor, reduksi(vektor), KONFIG[nama], buat_kosakata(dokumen))
    simpan(pd.DataFrame({"post_id": df["post_id"], "topic_id": topik}), out / "topik_per_post.csv")

    acak = np.random.default_rng(SEED)
    info, contoh = [], []
    for t in sorted(set(topik.tolist())):
        idx = np.flatnonzero(topik == t)
        info.append({
            "topic_id": t, "nama": "Outlier" if t == -1 else "", "n": len(idx),
            "pct": round(100 * len(idx) / len(df), 1),
            "penulis_unik": df.iloc[idx]["user_hash"].nunique(),
            "kata": "" if t == -1 else ", ".join(kata_unigram(model, topik, t)), "konfig": nama,
        })
        if t == -1:
            continue
        pusat = vektor[idx].mean(axis=0)
        dekat = idx[np.argsort(-(vektor[idx] @ pusat))[:5]]
        sisa = np.setdiff1d(idx, dekat)
        for jenis, pilihan in (("terdekat", dekat),
                               ("acak", acak.choice(sisa, size=min(10, len(sisa)), replace=False))):
            contoh += [{"topic_id": t, "jenis": jenis, "post_id": df.iloc[i]["post_id"]} for i in pilihan]
    # Nama ditulis manual di nama_topik.csv, jadi tidak hilang saat skrip dijalankan ulang.
    info = pd.DataFrame(info)
    daftar = baca(TK3 / "nama_topik.csv")
    daftar = daftar[daftar["konfig"].eq(nama)].assign(topic_id=lambda x: x["topic_id"].astype(int))
    info = info.drop(columns="nama").merge(daftar[["topic_id", "nama", "status"]], on="topic_id",
                                           how="left", validate="one_to_one")
    info.loc[info["topic_id"].eq(-1), ["nama", "status"]] = ["Outlier", "bukan topik"]
    info = info.rename(columns={"status": "status_nama"}).fillna({"nama": "", "status_nama": "belum dinamai"})
    simpan(info, out / "topik_info.csv")
    contoh = pd.DataFrame(contoh)
    simpan(contoh, out / "contoh_topik.csv")
    # Versi berisi teks hanya untuk dibaca tim; tetap di folder lokal.
    simpan(contoh.merge(df[["post_id", "text_minimal"]], on="post_id", validate="many_to_one"),
           LOKAL / f"baca_topik_{nama}.csv")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("perintah", choices=["coba", "pilih"])
    p.add_argument("--konfig", choices=KONFIG)
    p.add_argument("--final", action="store_true")
    p.add_argument("--kandidat", action="store_true",
                   help="simpan hasil pilih di tk3/lokal/kandidat/ untuk dibaca tim, bukan sebagai hasil akhir")
    a = p.parse_args()
    if a.perintah == "pilih" and not a.konfig:
        p.error("pilih membutuhkan --konfig")
    data, (keluar, _) = muat(a.final), folder(a.final)
    if a.perintah == "coba":
        coba(data, keluar)
    else:
        pilih(data, LOKAL / "kandidat" / a.konfig if a.kandidat else keluar, a.konfig)
