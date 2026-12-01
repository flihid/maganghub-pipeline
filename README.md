# MagangHub: opini publik di X tentang Program Magang Nasional

Repositori penelitian **"Analisis Pro Kontra Publik terhadap Program Magang Nasional MagangHub
pada Media Sosial X"**, mata kuliah CSIE604284 Analitika Media Sosial, Fasilkom UI, Semester
Gasal 2026/2027. Repositori ini memuat pengumpulan dan *preprocessing* data (TK2) serta analisis
data (TK3).

| Tahap | Status | Lokasi |
|---|---|---|
| Pengumpulan X dan Threads | Selesai, dibekukan sebagai *snapshot* `20261026_3067bfd95e` | `data/raw/`, `data/processed/` |
| *Preprocessing* dan review filter | Selesai | `preprocess_tk2.py`, `tk2prep/`, `alat_review/` |
| Dataset final TK3 | Selesai, **3.948 post X** | `tk3/output/dataset_final.csv` |
| *Descriptive analytics* | Selesai | `tk3/output/`, `tk3/gambar/`, [tk3/README.md](tk3/README.md) |
| Pemodelan topik | Belum | rencana `tk3/02_topik.py` |
| Klasifikasi sentimen dan evaluasinya | Belum | rencana `tk3/03_sentimen.py` sampai `tk3/05_evaluasi.py` |

## Pertanyaan penelitian

| RQ | Pertanyaan | Analisis |
|---|---|---|
| RQ1 | Topik apa yang muncul dalam dukungan dan keberatan publik, khususnya soal substitusi kerja, eksploitasi, dan peluang kerja penuh waktu? | Pemodelan topik BERTopic, ditambah pengodean terarah untuk tiga isu khusus |
| RQ2 | Bagaimana sentimen di tiap topik, dan topik mana yang paling banyak memuat resistensi? | Klasifikasi sentimen positif, netral, dan negatif, disilangkan dengan topik |
| RQ3 | Bagaimana topik dan sentimen berubah antarperiode program, dan kapan resistensi memuncak? | Perbandingan proporsi per periode dan per minggu |

Analisis TK3 hanya memakai korpus **X**. Korpus Threads dikumpulkan sebagai pelengkap di TK2,
tetapi cara pencarian dan kriteria relevansinya berbeda, sehingga tidak digabung.

Sentimen negatif belum tentu berarti menolak program. Keluhan uang saku yang terlambat, misalnya,
bernada negatif tanpa menolak program. Karena itu sampel evaluasi juga dilabeli *stance* (sikap
terhadap program), dan klaim "penolakan" hanya dibuat bila ada bukti *stance*.

## Data

### Hasil pengumpulan dan *preprocessing* (TK2)

| Tahap | X | Threads |
|---|---:|---:|
| Post unik | 5.257 | 6.028 |
| Dikeluarkan (tidak relevan, promosi, di luar periode) | 974 | 2.838 |
| Pending (peninjau ragu) | 20 | 0 |
| Lolos filter (*model-ready*) | 4.263 | 3.190 |
| Lolos filter, tanpa akun resmi/media di `config.py` | 4.162 | 2.992 |

Periode pengumpulan 1 Juli sampai 25 Oktober 2026 (WIB). X dikumpulkan dengan `twscrape` 0.20.1
(5.128 post) dan kolektor browser (129 post) memakai kueri
`(maganghub OR "magang hub" OR "magang nasional" OR "magang kemnaker" OR "pemagangan nasional") lang:in`
per hari. Presisi filter X yang diukur dari sampel berstrata 200 post adalah 91,5% ± 5,0 poin
(satu peninjau). Rincian pengumpulan ada di [README_TWSCRAPE.md](README_TWSCRAPE.md) dan rincian
*preprocessing* di [README_PREPROCESSING.md](README_PREPROCESSING.md).

```mermaid
flowchart TD
    A[Kata kunci dan periode WIB] --> X[X: twscrape 0.20.1 dan kolektor browser]
    A --> T[Threads: Playwright Chromium]
    X --> R[Raw JSONL per platform]
    T --> R
    R --> S[Snapshot: batas byte, SHA-256, manifest]
    S --> P[pandas: validasi, deduplikasi, fase, relevansi, promosi, versi teks]
    P --> H[Review manusia, keputusan append-only]
    H --> P
    P --> K[model_ready_x_tanpa_resmi_media.csv]
    K --> F[TK3: pengecualian akun lembaga]
    F --> D[dataset_final.csv, 3.948 post]
    D --> G[Descriptive analytics]
    D --> M[Topik dan sentimen]
```

### Dataset final TK3

Dataset final berisi **3.948 post X**: 4.162 post yang lolos filter TK2 dikurangi **214 post
dari akun lembaga**. Akun yang dikeluarkan adalah layanan pelanggan dan promosi bank (54 post),
instansi pemerintah seperti kementerian, lapas, rutan, dan kantor pertanahan (65), media berita
(87), serta partai, universitas, BUMN, dan perusahaan (8). Pertanyaan penelitian menanyakan sikap
publik, sedangkan unggahan lembaga berisi pengumuman, berita, atau promosi. Keputusan dibuat per
akun dan tercatat di [`tk3/output/pengecualian.csv`](tk3/output/pengecualian.csv). Keluhan
warganet tentang bank tetap dipertahankan.

| Periode | Rentang | Hari | Post | Post/hari | Hash penulis |
|---|---|---:|---:|---:|---:|
| Periode 1 | 1 Juli sampai 31 Agustus | 62 | 2.172 | 35,0 | 1.215 |
| Periode 2 | 1 sampai 20 September | 20 | 886 | 44,3 | 623 |
| Periode 3 | 21 September sampai 25 Oktober | 35 | 890 | 25,4 | 675 |
| Total | | 117 | 3.948 | 33,7 | 2.299 |

Batas periode mengikuti jadwal program. Jadwal Batch I dan Batch 2 sudah dicek di artikel Kompas
TV dan CNBC Indonesia; tabel dan rujukannya ada di [tk3/README.md](tk3/README.md) bagian 4.

## Hasil *descriptive analytics*

![Post per minggu](tk3/gambar/g1_post_mingguan.png)

1. **Fokus percakapan bergeser dari akses, ke kebijakan, lalu ke pelaksanaan.** Istilah paling
   khas Periode 1 adalah *merah*, *eligible*, *pddikti*, dan *web* (kendala kelayakan akun saat
   pendaftaran). Periode 2 memuat *gaji*, *apbn*, *lowongan*, dan *merusak* (perdebatan dampak
   program). Periode 3 didominasi *cair*, *uang saku*, *mandiri*, *bri*, dan *bni* (keterlambatan
   pencairan uang saku). Metode: *weighted log-odds* dengan prior Dirichlet informatif.
2. **Aktivitas naik bersama tahap pendaftaran**, 382 sampai 503 post per minggu selama pendaftaran
   Batch I, lalu turun ke sekitar 50 setelah magang dimulai. Lonjakan tertinggi (594 post, minggu
   19 Oktober) bertepatan dengan keluhan pencairan uang saku.
3. **Volume post tidak bisa dipakai sebagai ukuran perhatian publik.** Sebanyak 50 dari 117 hari
   terkena batas kolektor, termasuk seluruh 20 hari Periode 2, dan 18 sampai 25 Oktober pernah
   diambil ulang dengan batas lebih tinggi.
4. ***Engagement* sangat timpang dan dipengaruhi umur post.** Median like 15, 40, dan 1 untuk
   Periode 1, 2, dan 3, tetapi metrik diambil sekali pada 26 Oktober, saat post Periode 3 baru
   berumur sekitar 5 hari. 1% post teratas memegang 38% sampai 61% seluruh like.
5. **Hashtag jarang dipakai** (`#maganghub` hanya di 10,9% post). Hashtag kampanye
   `#2tahunkonkrit` dan `#jagaindonesia` hanya muncul di Periode 3.

Angka lengkap, cara membaca tiap tabel dan grafik, serta batasannya ada di
[tk3/README.md](tk3/README.md).

## Menjalankan ulang

Jalankan dari root repo. Skrip deskriptif hanya membutuhkan pandas, numpy, dan matplotlib.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install pandas numpy matplotlib
.\.venv\Scripts\python.exe tk3/01_data_deskriptif.py
.\.venv\Scripts\python.exe -X utf8 cek_angka_readme.py
```

`01_data_deskriptif.py` berhenti dengan `AssertionError` bila jumlah antartahap tidak cocok, dan
menghasilkan berkas yang sama setiap kali dijalankan. `cek_angka_readme.py` memeriksa hash data
mentah dan jumlah TK2 terhadap *snapshot*. Versi library untuk pemodelan topik dan sentimen ada di
[`requirements-tk3.txt`](requirements-tk3.txt); torch dipasang terpisah dari indeks CPU:

```powershell
.\.venv\Scripts\python.exe -m pip install torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install -r requirements-tk3.txt
```

Membaca dataset final bersama teks dan metadatanya:

```python
import pandas as pd

BASE = "data/processed/preprocess_20261026_3067bfd95e/"

def baca(path):
    return pd.read_csv(path, dtype={"post_id": str, "conversation_id": str},
                       keep_default_na=False, encoding="utf-8-sig")

basis = baca(BASE + "model_ready_x_tanpa_resmi_media.csv")
final = baca("tk3/output/dataset_final.csv")
df = final[["post_id", "periode", "minggu"]].merge(
    basis, on="post_id", how="left", validate="one_to_one", indicator=True)
assert len(df) == 3948 and (df["_merge"] == "both").all()
df = df.drop(columns="_merge")
```

Aturan yang berlaku untuk semua analisis lanjutan:

- `post_id` selalu dibaca sebagai string. ID X 19 digit rusak bila dibaca sebagai angka.
- Tabel digabung berdasarkan `post_id`, bukan urutan baris.
- Metrik *engagement* diubah dengan `pd.to_numeric(..., errors="coerce")` supaya nilai kosong
  tidak menjadi 0.
- `preprocess_tk2.py snapshot`, `run`, `all`, dan `import-review` **tidak dijalankan** untuk TK3.
  Perintah itu bisa membuat *snapshot* lain atau mengubah keluaran acuan.
- Teks untuk anotasi dan *cache embedding* disimpan di `tk3/lokal/`, yang diabaikan Git.

## Langkah berikutnya: topik dan sentimen

| Berkas | Isi | Kolom wajib |
|---|---|---|
| `tk3/output/topik_per_post.csv` | Topik BERTopic per post | `post_id,topic_id` |
| `tk3/output/topik_info.csv` | Nama, jumlah, dan kata teratas per topik | |
| `tk3/output/sentimen_per_post.csv` | Prediksi dua model sentimen | `post_id,label_a,skor_a,label_b,skor_b` |
| `tk3/output/hasil_gabungan.csv` | Gabungan periode, topik, dan sentimen | `post_id,fase,periode,minggu,topic_id,label_a,label_b,label_final` |
| `tk3/output/anotasi_final.csv` | Label manual dua pelabel pada 200 sampel | `post_id,sentimen_1,sentimen_2,sentimen_final,stance_1,stance_2,stance_final` |
| `tk3/output/isu_rq1.csv` | Pengodean terarah tiga isu RQ1 | `post_id,isu,cocok,stance` |

Label sentimen memakai nilai `positif`, `netral`, atau `negatif`. Masukan teks yang tersedia di
basis adalah `text_embedding` (untuk *embedding*), `text_topic_repr` (untuk kata topik), dan
`text_sentiment` (untuk klasifikasi sentimen); satu post punya `text_topic_repr` kosong. Temuan
deskriptif di atas menunjukkan beberapa hal yang perlu dicek pada hasil topik: kelompok keluhan
pencairan uang saku di Periode 3, konten kampanye dengan hashtag `#2tahunkonkrit`, dan akun
*menfess* dengan 105 post yang mewakili kiriman banyak orang.

## Etika dan privasi

- Pengumpulan tidak menyamarkan otomatisasi, tidak menyalin *cookie*, dan berhenti ketika
  platform menolak.
- `username` diganti hash SHA-256 bergaram di seluruh keluaran olahan. Keluaran TK3 tidak memuat
  teks post maupun `user_hash`. Nama akun yang ditulis di repo hanya akun lembaga.
- Data mentah di repo ini masih memuat `username` dan teks asli atas keputusan tim demi
  reproduktibilitas. Contoh post di laporan selalu diparafrasekan tanpa identitas.

## Batasan utama

1. Cakupan pengambilan tidak merata antarhari (50 dari 117 hari terkena batas), jadi volume post
   bukan ukuran perhatian publik.
2. Periode 3 paling banyak tersaring: hanya 48,2% post uniknya masuk dataset final, dibandingkan
   87,8% (Periode 1) dan 94,7% (Periode 2).
3. Metrik *engagement* diambil sekali dan dipengaruhi umur post.
4. Hash penulis tidak sama dengan orang, terutama untuk akun *menfess*.
5. Akun lembaga dicari lewat pola nama, hashtag, dan pembacaan manual, sehingga akun lembaga
   dengan nama yang tidak biasa mungkin masih tersisa.
6. Presisi filter diukur oleh satu peninjau; kesepakatan antarpeninjau untuk filter TK2 belum
   tersedia.
