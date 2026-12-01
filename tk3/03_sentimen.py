"""Prediksi sentimen dengan dua model (RQ2).

    python tk3/03_sentimen.py            # data sementara
    python tk3/03_sentimen.py --final    # setelah dataset_final.csv dikunci
Prediksi disimpan di cache, jadi mode final tidak menghitung ulang teks yang sama.
"""
import argparse
import time

import pandas as pd
import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from umum import LOKAL, baca, folder, muat, sidik, simpan

MAKS_TOKEN = 256
BATCH = 16
MODEL = {
    # Nama label A berasal dari model card; config-nya hanya memuat LABEL_0..2.
    "a": ("mdhugol/indonesia-bert-sentiment-classification",
          {0: "positif", 1: "netral", 2: "negatif"}),
    "b": ("w11wo/indonesian-roberta-base-sentiment-classifier",
          {0: "positif", 1: "netral", 2: "negatif"}),
}
KALIMAT_UJI = [
    ("positif", "Programnya sangat bagus, aku senang sekali"),
    ("netral", "Pendaftaran dibuka tanggal 3 September"),
    ("negatif", "Programnya buruk dan sangat mengecewakan"),
]


def prediksi(tokenizer, model, peta, teks):
    """Kembalikan label, skor, dan panjang token asli dengan urutan teks tetap."""
    panjang = [len(x) for x in tokenizer(teks, truncation=False, verbose=False)["input_ids"]]
    urutan = sorted(range(len(teks)), key=lambda i: panjang[i])
    label, skor = [None] * len(teks), [None] * len(teks)
    with torch.inference_mode():
        for mulai in range(0, len(urutan), BATCH):
            idx = urutan[mulai:mulai + BATCH]
            masuk = tokenizer([teks[i] for i in idx], truncation=True, max_length=MAKS_TOKEN,
                              padding=True, return_tensors="pt")
            peluang = model(**masuk).logits.softmax(dim=-1)
            nilai, kelas = peluang.max(dim=-1)
            for i, v, k in zip(idx, nilai.tolist(), kelas.tolist()):
                label[i], skor[i] = peta[k], round(v, 4)
    return label, skor, panjang


def jalankan(kode, df):
    nama, peta = MODEL[kode]
    path = LOKAL / f"cache_sentimen_{kode}.csv"
    kunci = pd.DataFrame({"post_id": df["post_id"], "sidik": sidik(df["text_sentiment"])})
    if path.exists():
        cache = baca(path)
        gabung = kunci.merge(cache, on=["post_id", "sidik"], how="left", validate="one_to_one")
        if gabung["label"].notna().all() and gabung["model"].eq(nama).all():
            print(f"model {kode}: memakai cache")
            return gabung

    tokenizer = AutoTokenizer.from_pretrained(nama)
    model = AutoModelForSequenceClassification.from_pretrained(nama).eval()
    print(f"model {kode}: {nama}; config {model.config.id2label}")
    uji, _, _ = prediksi(tokenizer, model, peta, [t for _, t in KALIMAT_UJI])
    for (harapan, teks), dapat in zip(KALIMAT_UJI, uji):
        print(f"  uji: harapan={harapan}, prediksi={dapat} | {teks}")
    if uji != [h for h, _ in KALIMAT_UJI]:
        raise SystemExit(f"Kalimat uji model {kode} tidak sesuai. Periksa urutan label sebelum melanjutkan.")

    mulai = time.time()
    label, skor, panjang = prediksi(tokenizer, model, peta, df["text_sentiment"].tolist())
    hasil = kunci.assign(label=label, skor=skor, n_token=panjang, model=nama)
    simpan(hasil, path)
    print(f"model {kode}: {time.time() - mulai:.0f} detik")
    return hasil


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--final", action="store_true")
    a = p.parse_args()
    df, (out, _) = muat(a.final), folder(a.final)
    keluar, ringkas = pd.DataFrame({"post_id": df["post_id"]}), []
    for kode in MODEL:
        h = jalankan(kode, df)
        assert h["post_id"].tolist() == df["post_id"].tolist()
        keluar[f"label_{kode}"], keluar[f"skor_{kode}"] = h["label"].to_numpy(), h["skor"].to_numpy()
        ringkas.append({"kode": kode, "model": MODEL[kode][0], "n_post": len(h), "max_length": MAKS_TOKEN,
                        "n_terpotong": int((h["n_token"].astype(int) > MAKS_TOKEN).sum()),
                        **{f"n_{k}": int(h["label"].eq(k).sum()) for k in ("positif", "netral", "negatif")}})
    simpan(keluar, out / "sentimen_per_post.csv")
    simpan(pd.DataFrame(ringkas), out / "ringkasan_model_sentimen.csv")
    print(pd.DataFrame(ringkas).to_string(index=False))
    print(f"kedua model memberi label sama: {keluar['label_a'].eq(keluar['label_b']).mean():.1%} "
          "(ini kesepakatan model, bukan akurasi)")
