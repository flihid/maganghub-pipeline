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
| Pemodelan topik | Selesai, 13 topik | `tk3/02_topik.py`, `tk3/08_banding_topik.py` |
| Sentimen dan evaluasi | Selesai, hasil utama memakai Claude Opus 5.5 *few-shot* | `tk3/03_sentimen.py` sampai `tk3/07_llm_sentimen.py` |
| Analisis temporal | Selesai | `tk3/09_temporal.py` |
| Hasil akhir dan perbandingan metode | Selesai; proses pelabelan perlu dikonfirmasi | [tk3/README.md bagian 9](tk3/README.md#9-hasil-akhir-dan-perbandingan-metode) |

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
**Belum terverifikasi:** tanggal mulai magang Batch 2 (artikel CNBC berhenti di pengumuman 18
September) dan seluruh jadwal Batch 3. Keduanya belum boleh ditulis sebagai fakta di laporan
sampai ada sumber, sebaiknya siaran pers Kemnaker.

## Hasil *descriptive analytics*

**Gambar 1.** Jumlah post per minggu.

![Gambar 1. Post per minggu](tk3/gambar/g1_post_mingguan.png)

Aktivitas naik bersama tahap pendaftaran: 382 sampai 503 post per minggu selama pendaftaran
Batch I, lalu turun ke sekitar 50 setelah magang dimulai. Lonjakan tertinggi (594 post, minggu
19 Oktober) bertepatan dengan keluhan pencairan uang saku. Batang berarsir menandai minggu yang
setiap harinya terkena batas kolektor (seluruh Periode 2 dan minggu terakhir), jadi tinggi
batang **tidak** bisa dipakai untuk membandingkan besarnya perhatian publik antarperiode.

**Gambar 2.** Median like per periode.

![Gambar 2. Like per periode](tk3/gambar/g2_like_periode.png)

*Engagement* sangat timpang: 1% post teratas memegang 38% sampai 61% seluruh like, sehingga
median lebih tepat daripada rata-rata. Median like Periode 3 hanya 1 karena metrik diambil sekali
pada 26 Oktober, saat post Periode 3 baru berumur sekitar 5 hari. *Engagement* Periode 3 tidak
bisa dibandingkan dengan periode lain.

**Gambar 3.** Istilah paling khas tiap periode.

![Gambar 3. Istilah khas per periode](tk3/gambar/g3_istilah_khas.png)

Fokus percakapan bergeser dari kelayakan akun (*merah*, *eligible*, *pddikti*) ke pencairan uang
saku (*cair*, *uang*, *saku*, *mandiri*, *bni*). Istilah Periode 3 jauh lebih khas (z sampai
6,87) daripada Periode 2, yang isinya campuran wawancara, doa menunggu hasil, serta gaji dan
APBN (z di bawah 2,5). Metodenya *weighted log-odds* dengan prior Dirichlet informatif
[Monroe dkk. 2008], dan ini analisis kata, bukan topik.

Hashtag jarang dipakai (`#maganghub` hanya di 10,9% post), sehingga analisis konten memakai teks.
Hashtag kampanye `#2tahunkonkrit` dan `#jagaindonesia` hanya muncul di Periode 3.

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
menghasilkan berkas yang sama setiap kali dijalankan. Skrip ini sudah diuji tanpa peringatan
(`python -W error`) dengan dua kombinasi: pandas 2.3.3, numpy 2.3.4, matplotlib 3.10.7, dan
pandas 3.1.2, numpy 2.4.6, matplotlib 3.11.2 (versi di `requirements-tk3.txt`). Semua CSV
keluarannya identik; gambar PNG hanya berbeda byte karena versi matplotlib. `cek_angka_readme.py` memeriksa hash data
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

## Keluaran topik dan sentimen

| Berkas | Isi | Kolom wajib |
|---|---|---|
| `tk3/output/topik_per_post.csv` | Topik BERTopic per post | `post_id,topic_id` |
| `tk3/output/topik_info.csv` | Nama, jumlah, dan kata teratas per topik | |
| `tk3/output/sentimen_llm_per_post.csv` | Label Claude untuk hasil utama | `post_id,label_llm` |
| `tk3/output/sentimen_per_post.csv` | Prediksi model A dan B sebagai pembanding | `post_id,label_a,skor_a,label_b,skor_b` |
| `tk3/output/hasil_gabungan.csv` | Gabungan periode, topik, dan sentimen | `post_id,fase,periode,minggu,topic_id,label_a,label_b,label_llm,label_final` |
| `tk3/output/anotasi_final.csv` | Label manual dua pelabel pada 200 sampel | `post_id,sentimen_1,sentimen_2,sentimen_final,stance_1,stance_2,stance_final` |
| `tk3/output/isu_rq1.csv` | Pengodean terarah tiga isu RQ1 | `post_id,isu,cocok,stance` |

Label sentimen memakai nilai `positif`, `netral`, atau `negatif`. Masukan teks yang tersedia di
basis adalah `text_embedding` (untuk *embedding*), `text_topic_repr` (untuk kata topik), dan
`text_sentiment` (untuk klasifikasi sentimen); satu post punya `text_topic_repr` kosong.

## Keputusan yang masih terbuka

Butir 1 masih perlu diputuskan, dan dampaknya belum diuji. Untuk butir 2, post berhashtag kampanye
dan akun *menfess* sudah diuji dalam analisis sensitivitas. Tiga akun informasi belum diuji secara
terpisah. Dataset akhir belum diubah.

1. **Mempertahankan pengecualian akun lembaga selain bank (160 post).** Rencana awal hanya
   mengeluarkan akun layanan bank. Akun pemerintah, media, dan organisasi ikut dikeluarkan karena
   RQ menanyakan sikap publik. Bila keputusan ini dibatalkan, hapus baris beralasan
   `akun_lembaga_pemerintah`, `akun_media`, dan `akun_organisasi` dari `pengecualian.csv`, lalu
   jalankan ulang `01_data_deskriptif.py`. Dataset akan menjadi 4.108 post, dan semua analisis
   lanjutan perlu diulang.
2. **Akun di perbatasan yang saat ini dipertahankan.**
   - Tiga akun informasi (kampus, lowongan, dan berita politik) dengan total 22 post. Isinya
     mirip berita, tetapi akunnya bukan lembaga resmi.
   - 31 post dari 24 akun dengan hashtag kampanye `#2tahunkonkrit` atau `#jagaindonesia`, semuanya
     23 September sampai 19 Oktober (Periode 3). Isinya mendukung program dan bisa menggeser
     sentimen Periode 3 ke arah positif.
   - Satu akun *menfess* lowongan kerja dengan 105 post (78 di Periode 1). Satu akun ini mewakili
     kiriman banyak orang, tetapi bisa mendominasi satu topik.

   Pilihannya: tetap dipertahankan dan dicatat sebagai batasan, dikeluarkan, atau diuji sebagai
   analisis sensitivitas (hitung ulang proporsi tanpa kelompok ini, tanpa melatih ulang model).
   Analisis sensitivitas adalah pilihan yang paling aman karena tidak mengubah dataset yang sudah
   dikunci.

## Etika dan privasi

- Pengumpulan tidak menyamarkan otomatisasi, tidak menyalin *cookie*, dan berhenti ketika
  platform menolak.
- `username` diganti hash SHA-256 bergaram di seluruh keluaran olahan. Keluaran TK3 tidak memuat
  teks post maupun `user_hash`. Nama akun yang ditulis di repo hanya akun lembaga.
- Data mentah di repo ini masih memuat `username` dan teks asli atas keputusan tim demi
  reproduktibilitas. Contoh post di laporan selalu diparafrasekan tanpa identitas.

- Untuk klasifikasi sentimen, teks dari semua 3.948 post dikirim ke Anthropic dengan persetujuan tim.
  Teks diperiksa dari username, URL, dan pola kontak. Satu username pribadi yang tersisa disamarkan
  sebelum dikirim. Label manual dan `post_id` tidak dikirim. Claude juga membantu penulisan kode, analisis, dan dokumentasi. Rinciannya ada di
  [tk3/README.md](tk3/README.md) bagian 9.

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

## Rujukan

- Burt L. Monroe, Michael P. Colaresi, and Kevin M. Quinn. 2008. Fightin' Words: Lexical Feature
  Selection and Evaluation for Identifying the Content of Political Conflict. *Political Analysis*
  16, 4 (2008), 372–403. https://doi.org/10.1093/pan/mpn018
