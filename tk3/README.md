# TK3: analisis data X MagangHub

Folder ini memuat kode dan keluaran Tugas Kelompok 3 (CSIE604284 Analitika Media Sosial). TK3
hanya membaca hasil TK2 di `data/processed/preprocess_20261026_3067bfd95e/` dan tidak menjalankan
ulang pengumpulan maupun *preprocessing*. Aturan membaca data ada di
[README utama](../README.md).

**Status 1 Desember 2026:** dataset final (**3.948 post**), *descriptive analytics*, pemodelan topik,
klasifikasi sentimen, evaluasi, dan perbandingan metode selesai. Hasil akhirnya ada di
[bagian 9](#9-hasil-akhir-dan-perbandingan-metode). Konfirmasi proses pelabelan masih diperlukan
sebelum skor Claude dilaporkan sebagai akurasi terhadap label manusia.

## 1. Struktur

```
tk3/
├── 01_data_deskriptif.py      kunci dataset final, statistik deskriptif, grafik
├── output/
│   ├── pengecualian.csv       MASUKAN: daftar post yang dikeluarkan, hasil pembacaan manual
│   ├── dataset_final.csv      post_id, tanggal_wib, fase, periode, minggu (3.948 baris)
│   ├── tabel_persiapan.csv    jumlah tiap tahap, dari 5.257 post unik sampai 3.948
│   ├── ringkasan_periode.csv  post, hash penulis, post per hari, jenis post per periode
│   ├── deskriptif.csv         hasil validasi dan konsentrasi penulis
│   ├── mingguan.csv           post per minggu dan hari yang terkena batas kolektor
│   ├── engagement_periode.csv like, repost, reply per periode, termasuk umur post
│   ├── hashtag_teratas.csv    15 hashtag teratas per periode
│   ├── istilah_teratas.csv    20 istilah tersering per periode
│   └── istilah_pembeda_periode.csv  istilah khas per periode (log-odds berbobot)
├── gambar/
│   ├── g1_post_mingguan.png   300 dpi
│   ├── g2_like_periode.png    300 dpi
│   └── g3_istilah_khas.png    300 dpi
└── lokal/                     tidak di-commit: teks anotasi dan cache embedding
```

Tidak ada teks post atau `user_hash` di keluaran yang di-commit. Teks lengkap dibaca lewat
`post_id` dari berkas TK2.

## 2. Dependensi dan cara menjalankan

Daftar versi tim ada di [`requirements-tk3.txt`](../requirements-tk3.txt). Skrip `01_data_deskriptif.py`
hanya memakai pandas, numpy, dan matplotlib. Skrip ini diuji di Windows dengan Python 3.13.9 dan dua
kombinasi library:

| pandas | numpy | matplotlib | Hasil |
|---|---|---|---|
| 2.3.3 | 2.3.4 | 3.10.7 | lulus tanpa peringatan (`python -W error`) |
| 3.1.2 | 2.4.6 | 3.11.2 | lulus tanpa peringatan; semua CSV identik dengan baris di atas |

Gambar PNG dari dua kombinasi itu sama secara visual tetapi berbeda byte karena versi
matplotlib. Python 3.11.9 yang dipakai untuk BERTopic belum diuji untuk skrip ini.

Jalankan dari root repo:

```powershell
python tk3/01_data_deskriptif.py
```

Skrip berhenti dengan `AssertionError` bila jumlah basis bukan 4.162, ada `post_id` di
`pengecualian.csv` yang tidak ada di basis, rentang tanggal tidak cocok dengan periode, atau
tabel persiapan tidak sama dengan dataset final. Hasilnya deterministik: menjalankan ulang
menghasilkan berkas yang sama.

Urutan seluruh TK3:

| Urutan | Analisis | Perintah | Butuh | Status |
|---:|---|---|---|---|
| 1 | Dataset final dan deskriptif | `python tk3/01_data_deskriptif.py` | berkas TK2, `pengecualian.csv` | selesai |
| 2 | Topik dan sentimen | `tk3/02_topik.py`, `tk3/03_sentimen.py` | `dataset_final.csv` | selesai |
| 3 | Gabungan hasil | `tk3/04_gabung.py` | keluaran langkah 2, model terpilih | selesai |
| 4 | Evaluasi | `tk3/05_evaluasi.py` (lihat [bagian 8](#8-evaluasi-05_evaluasipy)) | label manual, keluaran langkah 2 | selesai |
| 5 | Perbandingan sentimen | `tk3/06_banding_sentimen.py`, `tk3/07_llm_sentimen.py` | label manual, sumber di bagian 9 | selesai |
| 6 | Perbandingan topik | `tk3/08_banding_topik.py` | `topik_per_post.csv` | selesai |
| 7 | Analisis temporal | `tk3/09_temporal.py` | `hasil_gabungan.csv` | selesai |

Konfigurasi, urutan perintah lengkap, dan hasilnya ada di [bagian 9](#9-hasil-akhir-dan-perbandingan-metode).

## 3. Dataset final

### Tahapan

| Tahap | Total | P1 | P2 | P3 |
|---|---:|---:|---:|---:|
| Post unik hasil pengumpulan TK2 | 5.257 | 2.473 | 936 | 1.848 |
| Dikeluarkan filter relevansi/promosi TK2 | 974 | 122 | 36 | 816 |
| Pending (peninjau ragu), tidak dipakai | 20 | 6 | 5 | 9 |
| Lolos filter TK2 (*model-ready*) | 4.263 | 2.345 | 895 | 1.023 |
| Akun resmi, daftar `config.py` TK2 | 78 | 57 | 1 | 20 |
| Akun media, daftar `config.py` TK2 | 23 | 14 | 1 | 8 |
| TK3: akun layanan bank | 53 | 0 | 0 | 53 |
| TK3: unggahan promosi bank | 1 | 0 | 0 | 1 |
| TK3: akun lembaga pemerintah | 65 | 41 | 3 | 21 |
| TK3: akun media | 87 | 55 | 3 | 29 |
| TK3: akun organisasi (partai, universitas, BUMN, perusahaan) | 8 | 6 | 1 | 1 |
| **Dataset final TK3** | **3.948** | **2.172** | **886** | **890** |
| Persen post unik yang masuk dataset final | 75,1% | 87,8% | 94,7% | 48,2% |

Sumber: `output/tabel_persiapan.csv`. P1, P2, dan P3 adalah Periode 1, 2, dan 3.

### Mengapa 214 post dikeluarkan lagi

Pertanyaan penelitian menanyakan sikap **publik**. Daftar akun resmi dan media TK2 hanya memuat
satu akun pemerintah (`kemnakerri`) dan beberapa media nasional, sehingga banyak akun lembaga
masih lolos. Unggahan lembaga berisi pengumuman, berita, atau promosi program, bukan opini
warganet, dan akan menggeser hasil sentimen ke arah netral atau positif.

Aturannya: post dikeluarkan bila **akunnya** jelas milik lembaga, yaitu instansi pemerintah
(kementerian, lapas, rutan, bapas, kantor pertanahan, kantor imigrasi, polres), media berita,
partai, universitas, BUMN, atau perusahaan, termasuk layanan pelanggan bank. Keputusan dibuat
per akun, bukan per isi post. Keluhan warganet tentang bank tetap dipertahankan. Daftar
lengkapnya ada di `output/pengecualian.csv` (kolom `post_id`, `alasan`, `catatan`).

Akun lembaga dicari lewat tiga penelusuran, lalu setiap akun yang tertangkap dibaca isinya:

1. Pola `livin|sahabat|sobat bri`: 65 kandidat. Sebanyak 51 post berasal dari
   akun layanan pelanggan Bank Mandiri, BRI, dan BTN, ditambah 1 unggahan promosi BRI. Dua post
   lain dari akun yang sama tidak memuat pola itu tetapi ikut dikeluarkan. Sisanya keluhan
   pengguna atau unggahan instansi pemerintah yang ditangani di butir 2.
2. Pola nama akun dan hashtag lembaga (misalnya `lapas`, `rutan`, `kantah`, `atrbpn`, `kemen`,
   `#SobATRBPN`, `#Kemenimipas`).
3. Akun dengan minimal 2 post yang 80% atau lebih berupa unggahan asli bertautan, ciri khas akun
   berita.

Akun informasi lowongan, akun *menfess* (kiriman anonim), dan akun yang menulis bernada
kampanye tetap dipertahankan, karena bukan akun lembaga resmi. Penelusuran ini tidak menjamin
semua akun lembaga tertangkap. Akun lembaga dengan nama dan pola tulisan yang tidak biasa
mungkin masih tersisa.

### Hasil validasi (3.948 post)

| Pemeriksaan | Hasil |
|---|---|
| `post_id` unik | ya |
| Rentang tanggal WIB | 1 Juli sampai 25 Oktober 2026, sesuai batas periode |
| Teks kosong (`text_sentiment`, `text_embedding`) | 0 |
| `text_topic_repr` kosong | 1 post |
| `content_type` dan `n_quote` kosong | 44 post, semuanya Periode 3 dari kolektor browser yang tidak mencatat jenis post; nilai kosong **bukan 0** |
| `text_truncated` tidak diketahui | 3.904 post, yaitu semua post dari `twscrape` yang tidak mengisi kolom ini |
| Post dalam grup teks identik | 26 post dalam 9 grup, dipertahankan karena ID berbeda |
| Hash penulis unik | 2.299; 1.673 di antaranya hanya punya 1 post |
| Porsi 10 hash teraktif | 7,1% post; satu hash menyumbang 105 post |

Hash teraktif adalah akun *menfess* lowongan kerja. Satu hash di akun semacam ini mewakili
kiriman banyak orang, sehingga jumlah hash tidak sama dengan jumlah orang.

## 4. Jadwal program (sudah dicek 1 Desember 2026)

| Batch | Kegiatan | Tanggal | Sumber |
|---|---|---|---|
| Batch I Angkatan 2 | Pendaftaran perusahaan dan K/L | 29 Juni sampai 15 Juli | Kompas TV |
| Batch I Angkatan 2 | Pendaftaran peserta | 15 sampai 28 Juli | Kompas TV |
| Batch I Angkatan 2 | Seleksi oleh penyelenggara | 29 Juli sampai 5 Agustus | Kompas TV |
| Batch I Angkatan 2 | Pengumuman peserta | 7 Agustus | Kompas TV |
| Batch I Angkatan 2 | Hari pertama magang | 10 Agustus | Kompas TV |
| Batch 2 Angkatan II | Pendaftaran mitra | 21 sampai 31 Agustus | CNBC Indonesia |
| Batch 2 Angkatan II | Verifikasi mitra | 1 sampai 3 September | CNBC Indonesia |
| Batch 2 Angkatan II | Pendaftaran peserta | 3 sampai 8 September | CNBC Indonesia |
| Batch 2 Angkatan II | Rekrutmen dan pengusulan | 9 sampai 15 September | CNBC Indonesia |
| Batch 2 Angkatan II | Seleksi dan penetapan | 16 sampai 18 September | CNBC Indonesia |
| Batch 2 Angkatan II | Pengumuman hasil seleksi | 18 September | CNBC Indonesia |

Rujukan ACM untuk daftar pustaka:

- Dian Nita. 2026. Timeline Pemagangan Nasional 2026 Batch I, Pendaftaran Peserta Dibuka Kapan?
  *Kompas TV*, 30 Juni 2026. Diakses 1 Desember 2026 dari
  https://www.kompas.tv/ekonomi/677997/timeline-pemagangan-nasional-2026-batch-i-pendaftaran-peserta-dibuka-kapan
- Tim Redaksi CNBC Indonesia. 2026. MagangHub Batch 2 Dibuka, Ini Jadwal Lengkapnya! *CNBC
  Indonesia*, 23 Agustus 2026. Diakses 1 Desember 2026 dari
  https://www.cnbcindonesia.com/news/20260823131622-4-761616/maganghub-batch-2-dibuka-ini-jadwal-lengkapnya

Yang **belum terverifikasi**: tanggal mulai magang Batch 2 (artikel CNBC berhenti di
pengumuman, jadi tanggal mulai magang Batch 2 belum punya sumber) dan seluruh jadwal
Batch 3. Grafik `g1` hanya menandai tanggal yang sudah dicek. Kedua artikel mengutip kanal
Kemnaker, jadi bila sempat, rujuk siaran pers Kemnaker sebagai sumber primer.

## 5. Hasil descriptive analytics dan cara membacanya

Bahan untuk bagian Hasil dan Diskusi laporan. Setiap butir memuat angka, *insight*, dan
batasannya.

### Tabel 1. Ringkasan per periode (`output/ringkasan_periode.csv`)

| Periode | Hari | Post | % post | Post/hari | Hash penulis | *Original* | *Reply* | *Quote* |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Periode 1 (1 Jul sampai 31 Agu) | 62 | 2.172 | 55,0 | 35,0 | 1.215 | 1.583 | 362 | 227 |
| Periode 2 (1 sampai 20 Sep) | 20 | 886 | 22,4 | 44,3 | 623 | 635 | 144 | 107 |
| Periode 3 (21 Sep sampai 25 Okt) | 35 | 890 | 22,5 | 25,4 | 675 | 505 | 282 | 59 |
| Total | 117 | 3.948 | 100 | 33,7 | 2.299 | 2.723 | 788 | 393 |

- *Insight:* Periode 2 paling padat per hari meski paling pendek. Periode 3 punya porsi *reply*
  tertinggi (282 dari 890, 31,7%), sejalan dengan percakapan keluhan pencairan uang saku yang
  berbentuk balasan ke akun bank dan Kemnaker.
- Batasan: 44 post Periode 3 tidak punya `content_type`, jadi porsi *reply* di periode itu
  dihitung dari 846 post yang jenisnya diketahui bila ingin tepat (282/846 = 33,3%).

### Gambar 1. Post per minggu (`gambar/g1_post_mingguan.png`, `output/mingguan.csv`)

Batang berwarna per periode. Lingkaran bernomor 1 sampai 6 adalah jadwal program yang sudah dicek
(daftar di bawah gambar). Batang berarsir adalah minggu yang setiap harinya terkena batas
kolektor.

- *Insight:* aktivitas naik bersama tahap pendaftaran. Minggu 13 Juli sampai 9 Agustus
  (pendaftaran sampai pengumuman Batch I) berisi 382 sampai 503 post per minggu, lalu turun ke
  sekitar 50 setelah magang dimulai. Pola yang sama berulang pada pendaftaran Batch 2 (373 post
  pada minggu 31 Agustus). Lonjakan tertinggi, 594 post pada minggu 19 Oktober, bertepatan
  dengan keluhan pencairan uang saku (lihat Gambar 3).
- Batasan 1: **50 dari 117 hari** terkena batas kolektor (Periode 1: 19 dari 62, Periode 2:
  **20 dari 20**, Periode 3: 11 dari 35). Pada minggu berarsir, jumlah post adalah batas bawah.
  Periode 2 kemungkinan paling terpotong.
- Batasan 2: tanggal 18 sampai 25 Oktober pernah diambil ulang dengan batas lebih tinggi, jadi
  lonjakan 594 post sebagian bisa berasal dari cara pengambilan.
- Batasan 3: minggu pertama (mulai 29 Juni) hanya berisi 5 hari data.
- Kesimpulan yang aman: bentuk naik turunnya mengikuti jadwal program. Jangan membandingkan
  tinggi batang antarperiode sebagai ukuran besarnya perhatian publik, dan jangan menyimpulkan
  resistensi dari jumlah post.

### Gambar 2. Sebaran like (`gambar/g2_like_periode.png`, `output/engagement_periode.csv`)

| Periode | Median like | Q1 sampai Q3 | Rata-rata | Maks | Post tanpa like | Umur post saat metrik diambil (median) |
|---|---:|---:|---:|---:|---:|---:|
| Periode 1 | 15 | 4 sampai 126,5 | 281,1 | 38.038 | 0,5% | 89,6 hari |
| Periode 2 | 40 | 5 sampai 374,5 | 852,0 | 181.174 | 0,3% | 47,3 hari |
| Periode 3 | 1 | 0 sampai 6 | 76,5 | 10.056 | 47,1% | 4,6 hari |
| Total | 10 | 3 sampai 108 | 363,1 | 181.174 | 11,0% | 75,7 hari |

- *Insight:* *engagement* sangat timpang. Rata-rata jauh di atas median, dan 1% post teratas
  memegang 38,1% (P1), 50,9% (P2), dan 60,6% (P3) dari seluruh like. Pakai median, bukan
  rata-rata. Post Periode 2 punya median like tertinggi meski lebih muda dari Periode 1. Ini
  bisa berarti sebagian post di periode itu menyebar luas, tetapi isinya belum diperiksa.
- Batasan utama: metrik diambil sekali pada 26 Oktober. Post Periode 3 baru berumur sekitar 5
  hari, sehingga median like 1 terutama mencerminkan umur post, **bukan** minat yang rendah.
  Jangan membandingkan *engagement* Periode 3 dengan periode lain.

### Tabel 2. Hashtag (`output/hashtag_teratas.csv`)

- Hashtag jarang dipakai: `#maganghub` hanya muncul di 430 post (10,9%) dan `#kemnaker` di 65
  (1,6%). Analisis konten sebaiknya memakai teks, bukan hashtag.
- `#2tahunkonkrit` (17 post) dan `#jagaindonesia` (14 post) hanya muncul di Periode 3. Keduanya
  hashtag kampanye pemerintahan, sejalan dengan temuan konten kampanye terkoordinasi di TK2.
  Hasil pemodelan topik perlu dicek apakah post ini membentuk topik sendiri.

### Gambar 3. Istilah khas per periode (`gambar/g3_istilah_khas.png`, `output/istilah_pembeda_periode.csv`)

Gambar menampilkan 8 istilah dengan z tertinggi per periode, tanpa nama bulan. Panjang batang
adalah persentase post periode itu yang memuat istilah, sedangkan urutannya mengikuti z.

Metode: *weighted log-odds* dengan prior Dirichlet informatif [Monroe, Colaresi, dan Quinn 2008].
Setiap periode dibandingkan dengan gabungan dua periode lainnya. Frekuensi dihitung per post,
prior memakai frekuensi seluruh korpus, dan hanya kata yang muncul di minimal 10 post yang
dinilai. Tiga kata kueri (`maganghub`, `magang`, `hub`) dibuang. Nilai z di atas 1,96 berarti
kata itu khas untuk periode tersebut.

| Periode | Istilah paling khas (z) | Tema yang tampak |
|---|---|---|
| Periode 1 | merah (3,33), eligible (2,87), pantauloker (2,56), pengumuman (2,44), data (2,33), web (2,25), pddikti (2,25) | Kendala kelayakan akun dan data PDDikti saat pendaftaran |
| Periode 2 | ro (*reach out*, 2,49), pasar (2,39), wawancara (2,17), gaji (1,92), apbn (1,91), lowongan (1,87), merusak (1,86) | Campuran: wawancara dan *reach out*, doa menunggu hasil (*hamba*, *allah*), serta gaji, APBN, dan lowongan |
| Periode 3 | cair (6,87), uang (5,78), saku (5,49), mandiri (5,20), konkrit (3,67), presiden (3,43), bank (3,38), bni (3,32), bri (3,29) | Keterlambatan pencairan uang saku lewat bank penyalur, serta konten kampanye |

- *Insight:* fokus percakapan bergeser dari **kelayakan akun** (Periode 1) ke **pencairan uang
  saku** (Periode 3). Istilah Periode 3 jauh lebih khas (z sampai 6,87) daripada Periode 2
  (semua z di bawah 2,5), jadi Periode 2 belum punya tema tunggal yang kuat. Pergeseran ini
  perlu diuji dengan BERTopic dan sentimen per periode untuk RQ3.
- Batasan: ini analisis kata, bukan topik. Satu kata bisa punya beberapa makna, misalnya "merah"
  untuk status akun yang belum lolos verifikasi. Daftar kata hanya petunjuk awal.

## 6. Keputusan yang masih terbuka

Butir 1 masih perlu diputuskan, dan dampaknya belum diuji. Untuk butir 2, post berhashtag kampanye
dan akun *menfess* sudah diuji dalam analisis sensitivitas (bagian 9). Tiga akun informasi belum
diuji secara terpisah. Dataset akhir belum diubah.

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

## 7. Keputusan dan batasan yang perlu ditulis di laporan

1. Dataset final 3.948 post, turun dari 4.263 post yang lolos filter TK2, karena akun lembaga
   dikeluarkan. Tulis aturannya di Metodologi (bagian 3 di atas).
2. Periode 3 paling banyak tersaring: hanya 48,2% post uniknya masuk dataset final, sedangkan
   Periode 1 87,8% dan Periode 2 94,7%. Penyebab terbesarnya filter relevansi dan promosi TK2 (816
   post) dan akun layanan bank (54 post). Komposisi Periode 3 karena itu paling bergantung pada keputusan filter.
3. Cakupan pengambilan tidak merata antarhari (50 dari 117 hari terkena batas), sehingga volume
   bukan ukuran perhatian publik.
4. Metrik *engagement* diambil sekali dan dipengaruhi umur post.
5. Hash penulis tidak sama dengan orang, terutama untuk akun *menfess*.
6. Penelusuran akun lembaga berbasis pola dan pembacaan manual, jadi akun lembaga yang namanya
   tidak biasa mungkin tersisa.

## 8. Evaluasi (`05_evaluasi.py`)

Skrip ini dipecah menjadi perintah terpisah karena tiap langkah menunggu pekerjaan manual.
Langkah yang hanya boleh sekali (`sampel`, `isu-buat`, `kappa`, `kunci`) menolak berjalan ulang
bila keluarannya sudah ada. Lembar kerja berisi teks hanya ditulis ke `tk3/lokal/`. Semua label
dan penilaian diisi manusia; skrip hanya membuat lembar, memeriksa isian, dan menghitung.

```powershell
python tk3/05_evaluasi.py sampel             # 200 post acak, proporsional per periode, seed 42
python tk3/05_evaluasi.py lembar-xlsx        # label_1.xlsx / label_2.xlsx berdropdown
python tk3/05_evaluasi.py kappa              # Cohen's kappa dari label awal, sebelum diskusi
python tk3/05_evaluasi.py kunci              # label final hasil diskusi -> anotasi_final.csv
python tk3/05_evaluasi.py evaluasi           # butuh tk3/lokal/sentimen_per_post.csv
python tk3/05_evaluasi.py baca-topik         # contoh topik + template evaluasi_topik.csv
python tk3/05_evaluasi.py lembar-topik-xlsx  # baca_topik.xlsx berdropdown
python tk3/05_evaluasi.py cek-topik          # ringkas penilaian topik -> evaluasi_topik.csv
python tk3/05_evaluasi.py isu-buat           # 206 kandidat isu RQ1 dari pola kata kunci
python tk3/05_evaluasi.py lembar-isu-xlsx    # baca_isu_rq1.xlsx berdropdown
python tk3/05_evaluasi.py isu-gabung         # isian manual -> isu_rq1.csv
```

Dependensi: pandas, scikit-learn, dan openpyxl (untuk lembar `.xlsx`). Diuji di macOS dengan
Python 3.12.11, pandas 3.1.0, scikit-learn 1.9.1, dan openpyxl 3.1.5.

| Keluaran | Isi |
|---|---|
| `output/sampel_anotasi.csv` | `no,post_id,periode` untuk 200 post sampel (110/45/45) |
| `output/kappa.csv` | Kesepakatan dan Cohen's kappa dua pelabel, dihitung sebelum diskusi |
| `output/anotasi_final.csv` | Label awal kedua pelabel dan label final, per `post_id` |
| `output/evaluasi_sentimen.csv` | Precision, recall, F1 per kelas, macro-F1, accuracy untuk model A, B, dan baseline |
| `output/confusion_{a,b,baseline}.csv` | Baris = label manual, kolom = prediksi |
| `output/sentimen_stance.csv` | Tabel silang sentimen × stance dari label manual (hanya sampel) |
| `output/evaluasi_topik.csv` | Penilaian keterbacaan tiap topik dari 10 post acak |
| `output/isu_rq1.csv` | Pengodean terarah tiga isu RQ1: `post_id,isu,cocok,stance` |

### Label manual

Dua pelabel mengisi sentimen (`positif`, `negatif`, `netral`, `campuran`, `ragu`) dan stance
terhadap program (`mendukung`, `menolak`, `netral_tidak_jelas`, `tidak_berlaku`) secara terpisah
untuk 200 post. Kappa dihitung dari label awal, lalu 56 post yang berbeda (63 sel) didiskusikan
tanpa melihat prediksi model. Alasan tiap keputusan diskusi disimpan di lembar kerja lokal.

| Label | n | Kesepakatan | Cohen's κ |
|---|---:|---:|---:|
| Sentimen | 200 | 79,5% | 0,712 |
| Stance | 200 | 89,0% | 0,566 |

Kappa stance lebih rendah walau kesepakatannya tinggi karena 177 dari 200 label final adalah
`netral_tidak_jelas`; distribusi yang timpang menurunkan kappa. Ketidaksepakatan stance terbanyak
ada di `tidak_berlaku` lawan `netral_tidak_jelas` (13 post).

Label final: sentimen negatif 89, netral 46, positif 46, campuran 11, ragu 8; stance
`netral_tidak_jelas` 177, `tidak_berlaku` 13, `menolak` 8, `mendukung` 2. Dari 89 post negatif,
hanya 6 yang menolak program. Karena itu hasil sentimen dibaca sebagai **sentimen negatif**, bukan
penolakan. TK1 merencanakan 500 post berlabel; yang dikerjakan 200 karena keterbatasan waktu.

### Evaluasi model sentimen

Metrik dihitung pada 181 post berlabel final positif, netral, atau negatif; 11 `campuran` dan
8 `ragu` tidak masuk. Baseline selalu menebak kelas terbanyak di sampel (negatif).

| Model | Macro-F1 | Accuracy | F1 negatif | Precision negatif | Recall negatif | F1 netral | F1 positif |
|---|---:|---:|---:|---:|---:|---:|---:|
| A: `mdhugol/indonesia-bert-sentiment-classification` | 0,596 | 0,630 | 0,747 | 0,805 | 0,697 | 0,550 | 0,492 |
| **B: `w11wo/indonesian-roberta-base-sentiment-classifier`** | **0,666** | **0,702** | **0,786** | 0,720 | 0,865 | 0,574 | 0,639 |
| Baseline (selalu negatif) | 0,220 | 0,492 | 0,659 | 0,492 | 1,000 | 0 | 0 |

Dari perbandingan awal A, B, dan baseline, model B dipilih karena macro-F1-nya tertinggi dan di
atas batas kerja tim 0,60. **Hasil utama kemudian diganti ke Claude** setelah lebih banyak metode
dibandingkan (bagian 9). Cara membaca hasil model B:

- **B cenderung memberi label negatif.** Pada sampel, B memprediksi 107 post negatif dari 89 yang
  negatif menurut label manual (precision negatif 0,72); 13 post positif dan 17 post netral
  dianggap negatif. Di seluruh data, B melabeli 2.146 dari 3.948 post (54,4%) negatif. Proporsi
  negatif hasil model karena itu kemungkinan lebih tinggi dari proporsi sebenarnya.
- **Kelas positif paling lemah:** recall 0,50, separuh post positif terlewat.
- A dan B hanya sepakat pada 59,8% post di seluruh data, jadi pilihan model memengaruhi angka
  sentimen secara nyata.
- Skor B bisa sedikit terlalu optimistis karena sampel yang sama dipakai untuk memilih dan
  mengevaluasi model, dan n tiap kelas kecil (46–89 post).

Confusion matrix model B (baris = label manual, kolom = prediksi):

| | negatif | netral | positif |
|---|---:|---:|---:|
| negatif | 77 | 11 | 1 |
| netral | 17 | 27 | 2 |
| positif | 13 | 10 | 23 |

Prediksi dibuat dengan `03_sentimen.py --final` (batas 256 token; 13 teks terpotong di A dan
16 di B). Kedua model dilatih pada SmSA, bukan data MagangHub.

Dari 20 prediksi B yang salah (dipilih acak), pola utamanya: makna tersirat seperti keluhan
retoris, sindiran, atau pujian bersyarat; kata atau emoji bernada negatif yang dipakai untuk lega,
bercanda, atau sekadar melapor (mis. 😭, "gagal", "nganggur", negasi); dan doa atau harapan tanpa
kata emosi. Pola ini sejalan dengan kecenderungan B memberi label negatif.

### Evaluasi topik (setelan `leaf_80_reduksi`)

Tiap topik dinilai dari 10 post acak (selain 5 post terdekat pusat topik).

| Penilaian | Topik | n topik |
|---|---|---:|
| jelas | T1, T2, T3, T5, T7, T8, T12 | 7 |
| campuran | T0, T4, T6, T10, T11 | 5 |
| sulit dibaca | T9 (3 dari 10 post acak cocok) | 1 |

Post acak yang cocok berkisar 3–10 dari 10 per topik; total 91 dari 130 (70%). T11 dan T12 berisi doa
dan harapan yang hampir sama (beda T12 hanya kata "batch"), dan T0 tumpang tindih dengan T4, T11,
dan T12. Nama T6 dan T9 diubah sesuai isinya. Alasan tiap penilaian ada di `output/evaluasi_topik.csv`.

### Isu khusus RQ1 (pengodean terarah berbasis kata kunci)

Pola kata kunci menghasilkan 206 pasangan post–isu dari 198 post. Semuanya dibaca manual.

| Isu | Kandidat | Cocok | Tidak | Ragu | Stance (yang cocok): mendukung / menolak / netral_tidak_jelas |
|---|---:|---:|---:|---:|---|
| Kerja penuh waktu | 169 | 58 | 110 | 1 | 6 / 5 / 47 |
| Substitusi | 25 | 11 | 13 | 1 | 1 / 8 / 2 |
| Eksploitasi | 12 | 11 | 1 | 0 | 0 / 7 / 4 |
| **Total** | **206** | **80** | **124** | **2** | **7 / 20 / 53** |

Yang cocok berasal dari 79 post unik. Pola `penuh_waktu` paling sering salah tangkap (110 dari
169), sedangkan hampir semua kandidat eksploitasi memang membahas isu itu. Post tanpa kata kunci
tidak diperiksa, jadi angka ini **bukan prevalensi isu**. Post yang cocok menunjukkan persepsi
atau klaim, bukan bukti bahwa substitusi atau eksploitasi terjadi.

## 9. Hasil akhir dan perbandingan metode

### Menjalankan

Jalankan dari root repo setelah memasang `requirements-tk3.txt`. Diuji di Windows dengan Python
3.11.9. Langkah LLM membutuhkan Claude Code CLI yang sudah login.

```powershell
python -X utf8 tk3/02_topik.py coba --final
python -X utf8 tk3/02_topik.py pilih --konfig leaf_80_reduksi --final
python -X utf8 tk3/03_sentimen.py --final
python -X utf8 tk3/06_banding_sentimen.py prediksi
python -X utf8 tk3/07_llm_sentimen.py jalankan --model opus --izinkan-kirim   # 181 post uji
python -X utf8 tk3/07_llm_sentimen.py validasi
python -X utf8 tk3/06_banding_sentimen.py evaluasi
python -X utf8 tk3/07_llm_sentimen.py semua --model opus --izinkan-kirim      # 3.767 post lainnya
python -X utf8 tk3/07_llm_sentimen.py rekap-semua --model opus
python -X utf8 tk3/04_gabung.py --final               # pembanding model A dan B
python -X utf8 tk3/04_gabung.py --model llm --final   # hasil utama; jalankan setelah baris di atas
python -X utf8 tk3/08_banding_topik.py
python -X utf8 tk3/09_temporal.py
```

Perintah dengan `--izinkan-kirim` **mengirim teks post ke Anthropic**. Skrip berhenti mengirim
permintaan baru jika pemakaian langganan mencapai `BATAS_KUOTA` atau tidak terbaca. Hasil yang
sudah selesai tersimpan, jadi perintah yang sama bisa melanjutkan sisanya.

`06_banding_sentimen.py prediksi` membutuhkan tiga file di `tk3/lokal/sumber/`. Skrip memeriksa
awalan SHA-256 ketiganya.

| Simpan sebagai | Sumber |
|---|---|
| `inset_positive.tsv`, `inset_negative.tsv` | `positive.tsv` dan `negative.tsv` dari [fajri91/InSet](https://github.com/fajri91/InSet), commit `9cb9d2971c57` |
| `smsa_train.tsv` | `dataset/smsa_doc-sentiment-prosa/train_preprocess.tsv` dari [IndoNLP/indonlu](https://github.com/IndoNLP/indonlu), commit `ce728f6926a3` |

### Konfigurasi akhir

| Bagian | Konfigurasi |
|---|---|
| Embedding | `paraphrase-multilingual-MiniLM-L12-v2` pada `text_embedding`, dinormalisasi, maksimal 128 token |
| UMAP | `n_neighbors=15`, `n_components=5`, `min_dist=0.0`, `metric=cosine`, `random_state=42` |
| HDBSCAN | `leaf`, `min_cluster_size=80`, `min_samples=5` |
| Outlier | `reduce_outliers(strategy="c-tf-idf", threshold=0.1)`; tersisa 810 post (20,5%) |
| Kata topik | Unigram dan bigram dari `text_topic_repr` yang muncul di minimal 2 **post**; tiga kata kueri dibuang |
| Sentimen (hasil utama) | `claude-opus-5-5`, prompt *few-shot*, effort `medium`, maksimal 20 post per permintaan |
| Sentimen (pembanding) | Model A dan B pada `text_sentiment`, maksimal 256 token; hasilnya di `model_a/` dan `model_b/` |

Batas minimal 2 post dihitung sebelum BERTopic dijalankan, bukan per topik. Dari 15 setelan,
`leaf_80_reduksi` memiliki NPMI tertinggi di antara tujuh setelan yang memenuhi patokan kerja dan
dinilai manual.

### Hasil RQ2 dan RQ3

Hasil utama memakai prediksi Claude Opus 5.5 *few-shot* untuk 3.948 post: 44,3% negatif, 27,4%
netral, dan 28,3% positif. Sentimen negatif tidak sama dengan menolak program. Model B, pilihan pada
evaluasi awal (bagian 8), diganti karena macro-F1 Claude lebih tinggi.

| Topik dengan prediksi negatif tertinggi | n | Negatif | Interval Wilson 95% |
|---|---:|---:|---|
| T10: Pencairan uang saku (campuran) | 123 | 57,7% | 48,9–66,1% |
| T1: Gaji, perusahaan, dan peluang kerja | 396 | 57,3% | 52,4–62,1% |
| T8: Pengalaman kerja dan kondisi lulusan baru | 167 | 56,9% | 49,3–64,2% |
| T2: Kendala web dan verifikasi akun | 390 | 56,4% | 51,5–61,2% |

Proporsinya berdekatan dan intervalnya tumpang tindih, jadi tidak ada satu topik yang jelas paling
negatif. Keempatnya tetap di posisi empat teratas pada semua skenario sensitivitas, tetapi urutannya
berubah.

| Periode | n | Negatif | Interval Wilson 95% | Netral | Positif |
|---|---:|---:|---|---:|---:|
| Periode 1 | 2.172 | 44,0% | 41,9–46,1% | 26,5% | 29,5% |
| Periode 2 | 886 | **48,0%** | 44,7–51,3% | 20,4% | 31,6% |
| Periode 3 | 890 | 41,1% | 37,9–44,4% | 36,6% | 22,2% |

Periode 2 cenderung tertinggi, tetapi intervalnya tumpang tindih dengan Periode 1. Hubungan sentimen
dan periode lemah (Cramér's V 0,091). Nilainya 0,243 untuk topik × periode dan 0,354 untuk topik ×
sentimen. Semua p Holm < 0,001, tetapi ujinya eksploratif karena satu penulis bisa memiliki beberapa
post. T10 naik dari 1,1% ke 1,9%, lalu 9,3%. Pada model B, urutan topik berbeda dan Periode 1
tertinggi, jadi **temuan sentimen bergantung pada pilihan model**.

### Perbandingan metode sentimen

Semua metode diuji pada 181 post yang sama dan tidak disetel pada data uji. Interval memakai 2.000
*bootstrap*. Perbedaan dengan model B, pilihan pada evaluasi awal, diuji dengan McNemar eksak dan
koreksi Holm.

| Pendekatan | Metode | Macro-F1 | Interval 95% | Accuracy | p Holm vs B |
|---|---|---:|---|---:|---:|
| LLM | Claude Opus 5.5 *few-shot* | **0,955** | 0,923–0,982 | 0,956 | < 0,001 |
| LLM | Claude Opus 5.5 *zero-shot* | 0,942 | 0,907–0,971 | 0,939 | < 0,001 |
| *Deep learning* | RoBERTa Indonesia (model B) | 0,666 | 0,589–0,736 | 0,702 | – |
| *Deep learning* | IndoBERT (model A) | 0,596 | 0,519–0,669 | 0,630 | 0,173 |
| ML, label tim | TF-IDF + Logistic Regression, 5-fold | 0,592 | 0,516–0,668 | 0,619 | 0,173 |
| Embedding + ML, label tim | MiniLM beku + Logistic Regression, 5-fold | 0,580 | 0,502–0,654 | 0,597 | 0,134 |
| ML, SmSA | TF-IDF + Linear SVM | 0,495 | 0,413–0,574 | 0,569 | 0,004 |
| ML, SmSA | BoW + Logistic Regression | 0,481 | 0,405–0,553 | 0,547 | 0,002 |
| ML, SmSA | TF-IDF + Logistic Regression | 0,403 | 0,340–0,471 | 0,519 | < 0,001 |
| *Rule-based* | Leksikon InSet + negasi | 0,379 | 0,312–0,442 | 0,481 | < 0,001 |
| Embedding + ML, SmSA | MiniLM beku + Logistic Regression | 0,356 | 0,297–0,416 | 0,453 | < 0,001 |
| ML, SmSA | BoW + Naive Bayes | 0,294 | 0,235–0,360 | 0,497 | < 0,001 |
| Baseline | Selalu menebak negatif | 0,220 | 0,197–0,240 | 0,492 | < 0,001 |

Claude memiliki skor tertinggi. Model B tidak terbukti lebih baik dari model A atau kedua model
5-fold. ML dengan label tim mendapat skor lebih tinggi daripada metode yang sama dengan data SmSA.
Penyebab perbedaan antarmetode tidak diuji.

#### Prompt dan validasi LLM

Prompt ada di [`prompt/`](prompt/) dan tidak diubah setelah skor keluar. Prompt *few-shot* terdiri
dari `zero.txt` dan enam contoh buatan di `few_contoh.json`.

- **Model:** `claude-opus-5-5`, effort `medium`, Claude Code CLI 2.1.281, 1 Desember 2026. Suhu dan
  seed tidak bisa diatur. Claude Haiku 4.5 berjalan sebagai proses pendukung CLI, jadi teks mungkin
  ikut diproses. Semua jawaban label berasal dari Opus 5.5.
- **Proses:** maksimal 20 post per permintaan, dalam sesi baru tanpa *tools* atau MCP. Label manual
  dan `post_id` tidak dikirim. Label 181 post uji berasal dari *few-shot* putaran 1.
- **Validasi:** format, nomor, dan label diperiksa. Jawaban bermasalah diulang sekali, lalu dihitung
  salah jika tetap tidak valid. Semua 905 label uji (181 × 5 putaran) dan 3.767 label lainnya valid
  pada percobaan pertama.

| Uji konsistensi | Kesepakatan | Kappa |
|---|---:|---:|
| *Zero-shot*, prompt sama, dua putaran | 97,2% | 0,957 |
| ***Few-shot*, prompt sama, dua putaran** | **96,1%** | **0,939** |
| *Zero-shot* dan urutan label dibalik | 96,1% | 0,940 |
| *Zero-shot* dan *few-shot* | 97,2% | 0,957 |

Macro-F1 *few-shot* adalah **0,955 pada putaran 1 dan 0,941 pada putaran 2**. Confusion matrix
putaran 1 ada di `output/confusion_llm.csv`.

**Batasan:**
- Saat label awal kedua pelabel sama, Claude cocok dengan label final pada 147 dari 148 post
  (99,3%). Saat berbeda, hasilnya 26 dari 33 (78,8%). **Proses pelabelan perlu dikonfirmasi sebelum
  skor ini disebut akurasi terhadap label manusia.** Rinciannya ada di `output/llm_vs_pelabel.csv`.
- Claude dipilih dan dievaluasi pada data yang sama, jadi skornya bisa terlalu optimistis. Post
  `campuran` dan `ragu` (19 post) tidak diuji.
- Sebanyak 3.767 post hanya dilabeli sekali. Post dalam satu permintaan bisa saling memengaruhi,
  layanan bisa berubah, dan post lama mungkin ada dalam data pelatihan.
- Semua post diberi satu dari tiga label, termasuk yang sentimennya campuran atau tidak jelas.

### Perbandingan metode topik

LDA memakai BoW, NMF memakai TF-IDF, dan BERTopic memakai embedding. Semuanya dibandingkan pada 13
topik. Skor LDA adalah rata-rata tiga seed. Hasil untuk jumlah topik lain ada di
`output/banding_topik.csv`.

| Metode | NPMI | Topic diversity | Topik terbesar | Outlier | NMI dengan BERTopic |
|---|---:|---:|---:|---:|---:|
| BERTopic | **0,068** | 0,654 | 17,0% | 20,5% | – |
| NMF (TF-IDF) | 0,055 | **0,823** | 18,4% | 0,5% | 0,206 |
| LDA (BoW) | 0,029 | 0,687 | 15,6% | 0,5% | 0,150 |

BERTopic memiliki NPMI tertinggi pada 13 topik, sedangkan NMF unggul dalam *diversity*. NMF juga
memiliki NPMI lebih tinggi pada 8 dan 10 topik. Jadi, **tidak ada metode yang unggul di semua
ukuran**. Perbandingannya juga tidak sepenuhnya setara karena BERTopic dipilih dari 15 setelan.
BERTopic dipertahankan karena sesuai rencana penelitian dan sudah dievaluasi manual. Isi topik LDA
dan NMF belum dievaluasi manual.

### Analisis temporal

Tabel berikut menunjukkan proporsi prediksi negatif di sekitar pengumuman. Uji Fisher membandingkan
7 hari sebelum dan sesudah pengumuman.

| Pengumuman | 7 hari sebelum | Hari pengumuman | 7 hari sesudah | Selisih sesudah − sebelum | p Holm |
|---|---:|---:|---:|---:|---:|
| Batch 1, 7 Agustus | 36,5% (n = 444) | 50,9% (n = 112) | 37,3% (n = 209) | +0,8 poin | 0,862 |
| Batch 2, 18 September | 53,1% (n = 241) | 46,8% (n = 62) | 46,4% (n = 110) | −6,7 poin | 0,503 |

Belum ada bukti yang cukup bahwa proporsinya berubah dari sebelum ke sesudah pengumuman. *Burst
detection* menandai **17 hari** (z robust > 3,5 dan minimal 30 post), dan 13 di antaranya pernah
terkena batas pengambilan. Hasil ini hanya menggambarkan post yang terkumpul. Kesamaan waktu dengan
suatu peristiwa tidak membuktikan sebab-akibat.

Analisis jejaring tidak dilakukan karena tidak menjawab RQ, dan data olahan tidak menyimpan relasi
antarakun.

### Penggunaan AI

Claude Opus 5.5 digunakan untuk klasifikasi sentimen hasil utama. Teks 3.948 post dikirim ke
Anthropic dengan persetujuan tim. Satu username pribadi yang tersisa disamarkan sebelum dikirim.
Claude juga membantu penulisan kode, analisis, pengusulan nama topik, dan dokumentasi. Bantuan AI
juga digunakan untuk skrip evaluasi. Pernyataan penggunaan AI seluruh anggota dicantumkan di laporan.

## Rujukan

Burt L. Monroe, Michael P. Colaresi, and Kevin M. Quinn. 2008. Fightin' Words: Lexical Feature
Selection and Evaluation for Identifying the Content of Political Conflict. *Political Analysis*
16, 4 (2008), 372–403. https://doi.org/10.1093/pan/mpn018
