"""Perbandingan LDA dan NMF dengan BERTopic pada 3.948 post yang sama.

    python tk3/08_banding_topik.py

LDA memakai Bag-of-Words, NMF memakai TF-IDF, dan BERTopic memakai embedding kalimat.
Token, NPMI, dan topic diversity dihitung dengan cara yang sama seperti di 02_topik.py.
"""
import importlib.util

import numpy as np
import pandas as pd
from gensim.corpora import Dictionary
from gensim.models.coherencemodel import CoherenceModel
from sklearn.decomposition import NMF, LatentDirichletAllocation
from sklearn.feature_extraction.text import CountVectorizer, TfidfVectorizer
from sklearn.metrics import normalized_mutual_info_score

from umum import TK3, baca, muat, simpan

spec = importlib.util.spec_from_file_location("topik", TK3 / "02_topik.py")
topik = importlib.util.module_from_spec(spec)
spec.loader.exec_module(topik)

OUT = TK3 / "output"
DAFTAR_K = (8, 10, 13, 15)
K_UTAMA = 13  # sama dengan jumlah topik BERTopic terpilih
SEED = (42, 43, 44)
PILIHAN = "leaf_80_reduksi"


def main():
    df = muat(True)
    dokumen = topik.siapkan_dokumen(df)
    opsi = dict(min_df=topik.MIN_DF, token_pattern=topik.POLA_TOKEN, stop_words=topik.STOPWORD_KUERI)
    analyzer = CountVectorizer(token_pattern=topik.POLA_TOKEN, stop_words=topik.STOPWORD_KUERI).build_analyzer()
    token = [analyzer(d) for d in dokumen]
    kamus = Dictionary(token)
    bow_v, tfidf_v = CountVectorizer(**opsi), TfidfVectorizer(**opsi)
    bow, tfidf = bow_v.fit_transform(dokumen), tfidf_v.fit_transform(dokumen)
    assert (bow_v.get_feature_names_out() == tfidf_v.get_feature_names_out()).all()
    fitur = bow_v.get_feature_names_out()
    # Post tanpa kata di kosakata tidak punya topik yang bermakna pada LDA dan NMF.
    kosong = np.asarray(bow.sum(axis=1)).ravel() == 0
    print(f"kosakata {len(fitur)} kata; post tanpa kata di kosakata: {kosong.sum()}")

    bert = baca(OUT / "topik_per_post.csv").set_index("post_id")["topic_id"].astype(int).loc[df["post_id"]].to_numpy()
    baris, kata_baris = [], []
    for k in DAFTAR_K:
        for metode, seed in [("LDA (BoW)", s) for s in SEED] + [("NMF (TF-IDF)", SEED[0])]:
            if metode.startswith("LDA"):
                model = LatentDirichletAllocation(n_components=k, learning_method="batch", max_iter=50,
                                                  random_state=seed, n_jobs=1)
                bobot = model.fit_transform(bow)
            else:
                model = NMF(n_components=k, init="nndsvda", max_iter=600, random_state=seed)
                bobot = model.fit_transform(tfidf)
            kata = [[fitur[i] for i in np.argsort(-komp, kind="stable")[:topik.N_KATA]] for komp in model.components_]
            npmi = CoherenceModel(topics=kata, texts=token, dictionary=kamus, coherence="c_npmi",
                                  topn=topik.N_KATA, processes=1).get_coherence()
            label = np.where(kosong | (bobot.sum(axis=1) == 0), -1, bobot.argmax(axis=1))
            jumlah = pd.Series(label[label >= 0]).value_counts()
            sama = (label >= 0) & (bert >= 0)
            baris.append({"metode": metode, "k": k, "seed": seed, "npmi": npmi,
                          "diversity": len({w for t in kata for w in t}) / (k * topik.N_KATA),
                          "topik_terbesar_pct": 100 * jumlah.max() / len(df), "topik_terkecil_n": int(jumlah.min()),
                          "n_topik_terisi": len(jumlah), "outlier_pct": 100 * np.mean(label == -1),
                          "nmi_dengan_bertopic": normalized_mutual_info_score(bert[sama], label[sama]),
                          "n_nmi": int(sama.sum())})
            if k == K_UTAMA and seed == SEED[0]:
                kata_baris += [{"metode": metode, "k": k, "topic_id": t, "n": int(jumlah.get(t, 0)),
                                "kata": ", ".join(w)} for t, w in enumerate(kata)]
        print(f"k={k} selesai", flush=True)
    detail = pd.DataFrame(baris)
    simpan(detail.round(4), OUT / "banding_topik_detail.csv")
    simpan(pd.DataFrame(kata_baris), OUT / "banding_topik_kata.csv")

    r = detail.groupby(["metode", "k"], as_index=False).agg(
        n_seed=("seed", "size"), npmi=("npmi", "mean"), npmi_min=("npmi", "min"), npmi_maks=("npmi", "max"),
        diversity=("diversity", "mean"), topik_terbesar_pct=("topik_terbesar_pct", "mean"),
        outlier_pct=("outlier_pct", "mean"), nmi_dengan_bertopic=("nmi_dengan_bertopic", "mean"))
    b = baca(OUT / "eksperimen_topik.csv").set_index("konfig").loc[PILIHAN]
    acuan = {"metode": "BERTopic (embedding)", "k": int(b["n_topik"]), "n_seed": 1, "diversity": float(b["diversity"]),
             "npmi": float(b["npmi"]), "npmi_min": float(b["npmi"]), "npmi_maks": float(b["npmi"]),
             "topik_terbesar_pct": float(b["topik_terbesar_pct"]), "outlier_pct": float(b["outlier_pct"]),
             "nmi_dengan_bertopic": 1.0}
    r = pd.concat([r, pd.DataFrame([acuan])], ignore_index=True)
    simpan(r.round(4), OUT / "banding_topik.csv")
    print(r.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
