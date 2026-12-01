"""Evaluasi Orang 3: sampel label manual, kappa, evaluasi sentimen, evaluasi topik, isu RQ1.

Setiap langkah adalah perintah terpisah karena dijalankan pada waktu berbeda:

    python tk3/05_evaluasi.py sampel       # sekali saja: sampel 200 post + lembar label_1/label_2
    python tk3/05_evaluasi.py lembar-xlsx  # versi .xlsx berdropdown dari label_1/label_2 (butuh openpyxl)
    python tk3/05_evaluasi.py baca-topik   # lembar baca contoh topik (lokal)
    python tk3/05_evaluasi.py lembar-topik-xlsx  # versi .xlsx berdropdown untuk evaluasi topik
    python tk3/05_evaluasi.py isu-buat     # sekali saja: lembar 206 kandidat isu RQ1 (lokal)
    python tk3/05_evaluasi.py lembar-isu-xlsx    # versi .xlsx berdropdown untuk isu RQ1
    python tk3/05_evaluasi.py kappa        # setelah label_1 dan label_2 diisi; sekali saja
    python tk3/05_evaluasi.py kunci        # setelah diskusi_label.csv diisi; mengunci anotasi_final
    python tk3/05_evaluasi.py evaluasi     # setelah anotasi_final dikunci dan prediksi diterima
    python tk3/05_evaluasi.py isu-gabung   # setelah baca_isu_rq1.csv diisi
    python tk3/05_evaluasi.py cek-topik    # validasi evaluasi_topik.csv yang diisi manual

File berisi teks hanya ditulis ke tk3/lokal/ (diabaikan Git). Output di tk3/output/ tidak memuat
teks post atau user_hash. Label harus diisi manusia, bukan model atau AI.
"""
import argparse
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
BASE = ROOT / "data/processed/preprocess_20261026_3067bfd95e"
LOKAL, OUT = ROOT / "tk3/lokal", ROOT / "tk3/output"

JUMLAH = {"Periode 1": 110, "Periode 2": 45, "Periode 3": 45}
SENTIMEN = ["positif", "negatif", "netral", "campuran", "ragu"]
STANCE = ["mendukung", "menolak", "netral_tidak_jelas", "tidak_berlaku"]
KELAS = ["negatif", "netral", "positif"]
POLA_ISU = {
    "penuh_waktu": r"diangkat|full ?time|karyawan tetap|pegawai tetap|\bkontrak\b|pkwt",
    "substitusi": r"menggantikan|gantiin|ga(?:k)? (?:buka|rekrut|hire)|loker.{0,20}(?:dikit|sedikit|berkurang|hilang)|substitusi|entry level",
    "eksploitasi": r"eksploit|tenaga murah|buruh murah|tenaga kerja murah|perbudak|gratisan|pekerja murah",
}
PENILAIAN_TOPIK = ["jelas", "campuran", "sulit dibaca"]


def baca(path):
    return pd.read_csv(path, dtype={"post_id": str, "conversation_id": str},
                       keep_default_na=False, encoding="utf-8-sig")


def simpan_out(df, path, **kw):
    """Output repo: UTF-8 tanpa BOM, akhir baris LF (lihat .gitattributes)."""
    df.to_csv(path, encoding="utf-8", lineterminator="\n", **kw)
    print(f"tersimpan: {path.relative_to(ROOT)} ({len(df)} baris)")


def simpan_lokal(df, path):
    """Lembar kerja privat: UTF-8 dengan BOM agar terbaca benar di spreadsheet."""
    df.to_csv(path, index=False, encoding="utf-8-sig")
    print(f"tersimpan (lokal, privat): {path.relative_to(ROOT)} ({len(df)} baris)")


def muat_df():
    final = baca(OUT / "dataset_final.csv")[["post_id", "periode"]]
    teks = baca(BASE / "model_ready_x_tanpa_resmi_media.csv")[["post_id", "text_minimal", "text_sentiment"]]
    df = final.merge(teks, on="post_id", how="left", validate="one_to_one")
    assert len(df) == 3948 and df["text_sentiment"].ne("").all()
    return df


def bersihkan(s):
    return s.astype(str).str.strip().str.lower()


# ---------------------------------------------------------------- 3. label manual

def cmd_sampel(_):
    LOKAL.mkdir(parents=True, exist_ok=True)
    path_sampel = OUT / "sampel_anotasi.csv"
    assert not path_sampel.exists(), "sampel sudah ada, jangan dibuat ulang"
    for i in (1, 2):
        assert not (LOKAL / f"label_{i}.csv").exists(), f"label_{i}.csv sudah ada, jangan ditimpa"
    df = muat_df()
    urut = df.sort_values("post_id")
    sampel = pd.concat([urut[urut["periode"].eq(p)].sample(n, random_state=42) for p, n in JUMLAH.items()])
    sampel = sampel.sample(frac=1, random_state=42).reset_index(drop=True)
    sampel.insert(0, "no", range(1, 201))
    assert len(sampel) == 200 and sampel["post_id"].is_unique
    assert sampel["periode"].value_counts().to_dict() == JUMLAH
    simpan_out(sampel[["no", "post_id", "periode"]], path_sampel, index=False)

    lembar = sampel[["no", "text_sentiment"]].assign(sentimen="", stance="", catatan="")
    for i in (1, 2):
        simpan_lokal(lembar, LOKAL / f"label_{i}.csv")


def muat_sampel():
    return baca(OUT / "sampel_anotasi.csv")


PANDUAN_LABEL = [
    ("Kolom", "Nilai", "Arti"),
    ("sentimen", "(semua)", "Polaritas ekspresi penulis: emosi/penilaian yang tertulis di post"),
    ("sentimen", "campuran", "Ada unsur positif dan negatif sekaligus"),
    ("sentimen", "ragu", "Makna bergantung pada post yang dibalas/dikutip (tidak tersimpan); jangan menebak"),
    ("stance", "(semua)", "Sikap terhadap PROGRAM/KEBIJAKAN MagangHub, bukan mood penulis"),
    ("stance", "mendukung", "Mendukung program sebagai kebijakan (senang/berharap lolos belum tentu mendukung)"),
    ("stance", "menolak", "Menolak/mengkritik program sebagai kebijakan. Keluhan teknis belum tentu menolak"),
    ("stance", "netral_tidak_jelas", "Membahas program (keluhan teknis, pertanyaan, pengalaman), sikap ke kebijakan tidak terlihat"),
    ("stance", "tidak_berlaku", "TIDAK didefinisikan di panduan TK2: sepakati dulu dengan pelabel lain sebelum memakainya"),
    ("", "", ""),
    ("Contoh", "", "'Uang saku batch 2 kok belum cair juga ya 😭' -> negatif, netral_tidak_jelas"),
    ("Contoh", "", "'Program ini cuma bikin perusahaan nggak buka lowongan tetap' -> negatif, menolak"),
    ("Contoh", "", "'Semoga keterima' belum tentu mendukung kebijakan. Pertanyaan/info tidak otomatis positif"),
    ("Sumber", "", "data/processed/preprocess_20261026_3067bfd95e/PANDUAN_LABEL.md dan handover Orang 3"),
    ("Aturan", "", "Label dibuat sendiri oleh manusia: jangan pakai AI atau prediksi model"),
    ("Aturan", "", "Jangan lihat lembar pelabel lain. Jangan menebak isi post yang dibalas/dikutip"),
    ("Aturan", "", "Jangan ubah kolom 'no', jangan urutkan ulang, jangan hapus baris. Isi semua 200 baris"),
    ("Aturan", "", "Simpan tetap sebagai .xlsx dengan nama yang sama (label_1.xlsx / label_2.xlsx)"),
]


def cmd_lembar_xlsx(_):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation

    for i in (1, 2):
        path = LOKAL / f"label_{i}.xlsx"
        assert not path.exists(), f"{path.name} sudah ada, jangan ditimpa"
        sumber = baca(LOKAL / f"label_{i}.csv")
        assert len(sumber) == 200
        assert sumber[["sentimen", "stance"]].eq("").all().all(), f"label_{i}.csv sudah berisi label"
        wb = Workbook()
        ws = wb.active
        ws.title = "label"
        ws.append(["no", "text_sentiment", "sentimen", "stance", "catatan"])
        for r in sumber.itertuples(index=False):
            ws.append([int(r.no), r.text_sentiment, None, None, None])
        akhir = ws.max_row
        for kolom, pilihan in (("C", SENTIMEN), ("D", STANCE)):
            dv = DataValidation(type="list", formula1='"' + ",".join(pilihan) + '"', allow_blank=True,
                                showErrorMessage=True, errorTitle="Nilai tidak valid",
                                error="Pilih dari daftar: " + ", ".join(pilihan))
            ws.add_data_validation(dv)
            dv.add(f"{kolom}2:{kolom}{akhir}")
        tebal, isi = Font(bold=True), PatternFill("solid", fgColor="FFF2CC")
        for sel in ws[1]:
            sel.font = tebal
        for baris in ws.iter_rows(min_row=2, max_row=akhir):
            baris[1].alignment = Alignment(wrap_text=True, vertical="top")
            baris[0].alignment = Alignment(vertical="top")
            for sel in baris[2:4]:
                sel.fill = isi
                sel.alignment = Alignment(vertical="top")
        for kolom, lebar in (("A", 6), ("B", 90), ("C", 14), ("D", 22), ("E", 30)):
            ws.column_dimensions[kolom].width = lebar
        ws.freeze_panes = "C2"

        pd_ws = wb.create_sheet("panduan")
        for b in PANDUAN_LABEL:
            pd_ws.append(list(b))
        for sel in pd_ws[1]:
            sel.font = tebal
        for kolom, lebar in (("A", 10), ("B", 22), ("C", 90)):
            pd_ws.column_dimensions[kolom].width = lebar
        wb.save(path)
        print(f"tersimpan (lokal, privat): {path.relative_to(ROOT)} (200 baris)")


def tulis_xlsx(path, lembar, panduan):
    """Tulis lembar kerja .xlsx. lembar = [(nama_sheet, df, {kolom: pilihan}, {kolom: lebar})]."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.datavalidation import DataValidation

    assert not path.exists(), f"{path.name} sudah ada, jangan ditimpa"
    wb = Workbook()
    wb.remove(wb.active)
    tebal, isi = Font(bold=True), PatternFill("solid", fgColor="FFF2CC")
    for nama, df, dropdown, lebar in lembar:
        ws = wb.create_sheet(nama)
        ws.append(list(df.columns))
        for baris in df.itertuples(index=False):
            ws.append([None if v == "" else v for v in baris])
        akhir = max(ws.max_row, 2)
        for sel in ws[1]:
            sel.font = tebal
        for j, kolom in enumerate(df.columns, start=1):
            huruf = get_column_letter(j)
            ws.column_dimensions[huruf].width = lebar.get(kolom, 14)
            for (sel,) in ws.iter_rows(min_row=2, max_row=akhir, min_col=j, max_col=j):
                sel.alignment = Alignment(wrap_text=lebar.get(kolom, 14) >= 40, vertical="top")
                if kolom in dropdown:
                    sel.fill = isi
            if kolom in dropdown:
                pilihan = dropdown[kolom]
                dv = DataValidation(type="list", formula1='"' + ",".join(pilihan) + '"', allow_blank=True,
                                    showErrorMessage=True, errorTitle="Nilai tidak valid",
                                    error="Pilih dari daftar: " + ", ".join(pilihan))
                ws.add_data_validation(dv)
                dv.add(f"{huruf}2:{huruf}{akhir}")
        ws.freeze_panes = "B2"
    ws = wb.create_sheet("panduan")
    for b in panduan:
        ws.append(list(b))
    for sel in ws[1]:
        sel.font = tebal
    for huruf, w in (("A", 14), ("B", 22), ("C", 100)):
        ws.column_dimensions[huruf].width = w
    wb.save(path)
    print(f"tersimpan (lokal, privat): {path.relative_to(ROOT)}")


def baca_xlsx(path, sheet):
    return pd.read_excel(path, sheet_name=sheet, dtype=str, keep_default_na=False)


def baca_lembar_label(i):
    """Pakai label_i.xlsx jika ada (lembar dropdown), selain itu label_i.csv."""
    xlsx = LOKAL / f"label_{i}.xlsx"
    if xlsx.exists():
        print(f"membaca {xlsx.relative_to(ROOT)}")
        x = pd.read_excel(xlsx, sheet_name="label", dtype=str, keep_default_na=False)
    else:
        print(f"membaca {(LOKAL / f'label_{i}.csv').relative_to(ROOT)}")
        x = baca(LOKAL / f"label_{i}.csv")
    return x


def baca_label(i, sampel):
    x = baca_lembar_label(i)[["no", "sentimen", "stance"]]
    x["no"] = x["no"].astype(int)
    for k in ("sentimen", "stance"):
        x[k] = bersihkan(x[k])
    assert len(x) == 200 and set(x["no"]) == set(sampel["no"].astype(int)), f"nomor label {i} tidak lengkap"
    salah_s = x.loc[~x["sentimen"].isin(SENTIMEN), "no"].tolist()
    salah_t = x.loc[~x["stance"].isin(STANCE), "no"].tolist()
    assert not salah_s, f"label_{i}: sentimen kosong/tidak valid di no {salah_s[:20]}"
    assert not salah_t, f"label_{i}: stance kosong/tidak valid di no {salah_t[:20]}"
    return x


def muat_dua(sampel):
    return baca_label(1, sampel).merge(baca_label(2, sampel), on="no", suffixes=("_1", "_2"),
                                       validate="one_to_one")


def cmd_kappa(_):
    from sklearn.metrics import cohen_kappa_score

    path_kappa = OUT / "kappa.csv"
    path_diskusi = LOKAL / "diskusi_label.csv"
    assert not path_kappa.exists(), "kappa sudah dihitung, jangan dihitung ulang setelah diskusi"
    assert not path_diskusi.exists(), "lembar diskusi sudah ada, jangan ditimpa"
    sampel = muat_sampel()
    sampel["no"] = sampel["no"].astype(int)
    dua = muat_dua(sampel)
    kappa = pd.DataFrame([{"label": k, "n": len(dua),
                           "kesepakatan": (dua[f"{k}_1"] == dua[f"{k}_2"]).mean(),
                           "kappa": cohen_kappa_score(dua[f"{k}_1"], dua[f"{k}_2"])}
                          for k in ("sentimen", "stance")])
    simpan_out(kappa, path_kappa, index=False)
    print(kappa.round(3).to_string(index=False))

    for k in ("sentimen", "stance"):
        dua[f"{k}_final"] = dua[f"{k}_1"].where(dua[f"{k}_1"] == dua[f"{k}_2"], "")
    df = muat_df()
    lembar = sampel[["no", "post_id"]].merge(dua, on="no").merge(df[["post_id", "text_sentiment"]], on="post_id")
    assert len(lembar) == 200
    simpan_lokal(lembar.drop(columns="post_id"), path_diskusi)
    beda = lembar[["sentimen_final", "stance_final"]].eq("").any(axis=1).sum()
    print(f"{beda} baris perlu didiskusikan; isi hanya sel *_final yang kosong.")


def cmd_kunci(_):
    path_akhir = OUT / "anotasi_final.csv"
    assert not path_akhir.exists(), "label final sudah dikunci"
    sampel = muat_sampel()
    sampel["no"] = sampel["no"].astype(int)
    dua = muat_dua(sampel)  # label awal diambil dari lembar asli, bukan dari lembar diskusi
    akhir = baca(LOKAL / "diskusi_label.csv")
    akhir["no"] = akhir["no"].astype(int)
    assert len(akhir) == 200 and set(akhir["no"]) == set(sampel["no"])
    for k, pilihan in (("sentimen", SENTIMEN), ("stance", STANCE)):
        akhir[f"{k}_final"] = bersihkan(akhir[f"{k}_final"])
        kurang = akhir.loc[~akhir[f"{k}_final"].isin(pilihan), "no"].tolist()
        assert not kurang, f"{k}_final belum lengkap/tidak valid di no {kurang[:20]}"
    # Sel yang sudah sepakat tidak boleh berubah saat diskusi.
    cek = dua.merge(akhir[["no", "sentimen_final", "stance_final"]], on="no", validate="one_to_one")
    for k in ("sentimen", "stance"):
        sepakat = cek[f"{k}_1"] == cek[f"{k}_2"]
        berubah = cek.loc[sepakat & (cek[f"{k}_final"] != cek[f"{k}_1"]), "no"].tolist()
        assert not berubah, f"{k}_final berubah padahal kedua pelabel sepakat, no {berubah[:20]}"
    akhir = sampel[["no", "post_id"]].merge(cek, on="no", validate="one_to_one")
    assert len(akhir) == 200
    kolom = ["post_id", "sentimen_1", "sentimen_2", "sentimen_final", "stance_1", "stance_2", "stance_final"]
    simpan_out(akhir[kolom], path_akhir, index=False)
    print(akhir["sentimen_final"].value_counts().to_string())


# ---------------------------------------------------------------- 4. evaluasi model sentimen

def cmd_evaluasi(args):
    from sklearn.metrics import accuracy_score, confusion_matrix, precision_recall_fscore_support

    anotasi = baca(OUT / "anotasi_final.csv")
    prediksi = baca(Path(args.prediksi))
    gabung = anotasi.merge(prediksi, on="post_id", how="left", validate="one_to_one")
    assert len(gabung) == 200 and gabung[["label_a", "label_b"]].isin(KELAS).all().all()
    jumlah = gabung["sentimen_final"].value_counts()
    print("Label final (campuran dan ragu tidak masuk metrik):")
    print(jumlah.to_string())
    uji = gabung[gabung["sentimen_final"].isin(KELAS)].copy()
    assert len(uji) > 0
    uji["baseline"] = uji["sentimen_final"].mode()[0]  # selalu menebak kelas terbanyak
    print(f"n uji = {len(uji)}; baseline menebak '{uji['baseline'].iat[0]}'")

    baris = []
    for nama, kolom in (("A", "label_a"), ("B", "label_b"), ("baseline", "baseline")):
        y, p = uji["sentimen_final"], uji[kolom]
        pr, rc, f1, n = precision_recall_fscore_support(y, p, labels=KELAS, zero_division=0)
        for i, kelas in enumerate(KELAS):
            baris.append({"model": nama, "kelas": kelas, "precision": pr[i], "recall": rc[i], "f1": f1[i],
                          "n": n[i], "macro_f1": f1.mean(), "accuracy": accuracy_score(y, p)})
        cm = pd.DataFrame(confusion_matrix(y, p, labels=KELAS), index=KELAS, columns=KELAS)
        simpan_out(cm, OUT / f"confusion_{nama.lower()}.csv", index_label="label_manual")
    hasil = pd.DataFrame(baris)
    simpan_out(hasil, OUT / "evaluasi_sentimen.csv", index=False)
    print(hasil.round(3).to_string(index=False))

    ringkas = hasil.drop_duplicates("model").set_index("model")["macro_f1"]
    neg = hasil[hasil["kelas"].eq("negatif")].set_index("model")["f1"]
    print("\nmacro-F1:", ringkas.round(3).to_dict(), "| F1 negatif:", neg.round(3).to_dict())
    terbaik = ringkas[["A", "B"]].idxmax() if ringkas["A"] != ringkas["B"] else None
    if terbaik is None:
        print("Seri: putuskan bersama Orang 2 berdasarkan F1 kelas negatif.")
    else:
        status = ("eksploratif" if ringkas[terbaik] < 0.60 or ringkas[terbaik] <= ringkas["baseline"]
                  else "layak dilaporkan (tetap sertakan metrik kelas negatif)")
        print(f"Model dengan macro-F1 tertinggi: {terbaik} -> {status}")

    silang = pd.crosstab(gabung["sentimen_final"], gabung["stance_final"])
    simpan_out(silang, OUT / "sentimen_stance.csv")

    # Lembar baca prediksi salah (lokal, berisi teks) untuk analisis kesalahan.
    df = muat_df()
    salah = uji.merge(df[["post_id", "text_sentiment"]], on="post_id", how="left")
    for nama, kolom in (("a", "label_a"), ("b", "label_b")):
        s = salah[salah[kolom] != salah["sentimen_final"]]
        s = s.sample(n=min(20, len(s)), random_state=42) if len(s) else s
        simpan_lokal(s[["post_id", "sentimen_final", kolom, "text_sentiment"]].assign(dugaan_penyebab=""),
                     LOKAL / f"salah_model_{nama}.csv")


# ---------------------------------------------------------------- 2. evaluasi topik

def cmd_baca_topik(_):
    LOKAL.mkdir(parents=True, exist_ok=True)
    df = muat_df()
    contoh = baca(OUT / "contoh_topik.csv")
    bacaan = contoh.merge(df[["post_id", "text_minimal"]], on="post_id", how="left", validate="many_to_one")
    assert len(bacaan) == 195 and bacaan["text_minimal"].notna().all()
    nama = baca(ROOT / "tk3/nama_topik.csv")[["topic_id", "nama"]]
    nama["topic_id"] = nama["topic_id"].astype(str)
    bacaan["topic_id"] = bacaan["topic_id"].astype(str)
    bacaan = bacaan.merge(nama.rename(columns={"nama": "nama_usulan"}), on="topic_id", how="left")
    bacaan = bacaan[["topic_id", "nama_usulan", "jenis", "post_id", "text_minimal"]].assign(cocok="")
    simpan_lokal(bacaan, LOKAL / "baca_topik.csv")

    path_eval = OUT / "evaluasi_topik.csv"
    if path_eval.exists():
        print(f"{path_eval.relative_to(ROOT)} sudah ada, tidak ditimpa")
        return
    kosong = nama.rename(columns={"nama": "usulan_nama"}).assign(
        penilaian="", n_acak_cocok="", n_acak_dibaca="", alasan="")
    kosong = kosong[["topic_id", "penilaian", "n_acak_cocok", "n_acak_dibaca", "alasan", "usulan_nama"]]
    simpan_out(kosong, path_eval, index=False)
    print("Isi evaluasi_topik.csv secara manual, lalu jalankan: python tk3/05_evaluasi.py cek-topik")


PANDUAN_TOPIK = [
    ("Langkah", "", "Isi"),
    ("1", "sheet contoh", "Baca post tiap topik. Isi 'cocok' (ya/tidak) minimal untuk SEMUA baris jenis=acak"),
    ("", "", "cocok=ya jika post memang sesuai dengan kata teratas/nama topik itu"),
    ("", "", "Post 'terdekat' adalah contoh terbaik; penilaian kecocokan dihitung dari 10 post ACAK saja"),
    ("2", "sheet penilaian", "Isi 'penilaian' tiap topik: jelas / campuran / sulit dibaca, dan 'alasan' singkat"),
    ("", "", "Isi 'nama_final' hanya jika nama usulan perlu diganti (kosong = pakai nama usulan)"),
    ("Cek khusus", "", "T0 dan T4 (terlihat campuran), T11 dan T12 (sama-sama doa/harapan), T7 (28 dari 31 post hashtag kampanye)"),
    ("Aturan", "", "Hashtag saja tidak membuktikan koordinasi akun. Jangan ubah topik_per_post.csv secara manual"),
    ("Aturan", "", "Setelan dan nama topik disepakati bersama Orang 2. Penilaian dibuat manusia"),
    ("Selesai", "", "Simpan .xlsx dengan nama sama di tk3/lokal/, lalu: python tk3/05_evaluasi.py cek-topik"),
]


def cmd_lembar_topik_xlsx(_):
    bacaan = baca(LOKAL / "baca_topik.csv")
    info = baca(OUT / "topik_info.csv").astype({"topic_id": str})
    info = info[info["topic_id"] != "-1"]
    contoh = bacaan[["topic_id", "nama_usulan", "jenis", "post_id", "text_minimal"]].assign(cocok="")
    penilaian = info[["topic_id", "n", "pct", "kata", "nama"]].rename(columns={"nama": "nama_usulan"}).assign(
        penilaian="", alasan="", nama_final="")
    tulis_xlsx(LOKAL / "baca_topik.xlsx", [
        ("contoh", contoh, {"cocok": ["ya", "tidak"]},
         {"topic_id": 8, "nama_usulan": 28, "jenis": 10, "post_id": 21, "text_minimal": 90}),
        ("penilaian", penilaian, {"penilaian": PENILAIAN_TOPIK},
         {"topic_id": 8, "n": 7, "pct": 7, "kata": 45, "nama_usulan": 32, "penilaian": 14, "alasan": 50,
          "nama_final": 32}),
    ], PANDUAN_TOPIK)


def topik_dari_xlsx(path):
    """Ringkas baca_topik.xlsx menjadi baris evaluasi_topik.csv."""
    contoh = baca_xlsx(path, "contoh")
    nilai = baca_xlsx(path, "penilaian")
    contoh["cocok"] = bersihkan(contoh["cocok"])
    salah = contoh.loc[~contoh["cocok"].isin(["ya", "tidak", ""]), ["topic_id", "post_id"]]
    assert salah.empty, f"nilai cocok tidak valid:\n{salah}"
    acak = contoh[contoh["jenis"].eq("acak")]
    belum = acak.loc[acak["cocok"].eq(""), "topic_id"].value_counts()
    assert belum.empty, f"post acak belum dinilai (topic_id: jumlah): {belum.to_dict()}"
    hitung = acak.groupby("topic_id").agg(n_acak_dibaca=("cocok", "size"),
                                          n_acak_cocok=("cocok", lambda s: int(s.eq("ya").sum())))
    nilai["usulan_nama"] = nilai["nama_final"].str.strip().where(nilai["nama_final"].str.strip().ne(""),
                                                                 nilai["nama_usulan"])
    ev = nilai.merge(hitung, left_on="topic_id", right_index=True, how="left", validate="one_to_one")
    return ev[["topic_id", "penilaian", "n_acak_cocok", "n_acak_dibaca", "alasan", "usulan_nama"]]


def cmd_cek_topik(_):
    xlsx = LOKAL / "baca_topik.xlsx"
    if xlsx.exists():
        print(f"membaca {xlsx.relative_to(ROOT)}")
        ev = topik_dari_xlsx(xlsx)
    else:
        ev = baca(OUT / "evaluasi_topik.csv")
    info = baca(OUT / "topik_info.csv")
    harus = set(info.loc[info["topic_id"].astype(str) != "-1", "topic_id"].astype(str))
    assert set(ev["topic_id"].astype(str)) == harus, "topic_id tidak cocok dengan topik_info.csv"
    ev["penilaian"] = bersihkan(ev["penilaian"])
    salah = ev.loc[~ev["penilaian"].isin(PENILAIAN_TOPIK), "topic_id"].tolist()
    assert not salah, f"penilaian kosong/tidak valid di topik {salah}"
    for k in ("n_acak_cocok", "n_acak_dibaca"):
        ev[k] = pd.to_numeric(ev[k], errors="raise").astype(int)
    assert (ev["n_acak_cocok"] <= ev["n_acak_dibaca"]).all() and (ev["n_acak_dibaca"] <= 10).all()
    if xlsx.exists():
        simpan_out(ev, OUT / "evaluasi_topik.csv", index=False)
    print(ev[["topic_id", "penilaian", "n_acak_cocok", "n_acak_dibaca", "usulan_nama"]].to_string(index=False))
    print("\n", ev["penilaian"].value_counts().to_string())


# ---------------------------------------------------------------- 5. isu RQ1

def cmd_isu_buat(_):
    LOKAL.mkdir(parents=True, exist_ok=True)
    df = muat_df()
    bagian = [df.loc[df["text_sentiment"].str.contains(pola, case=False, regex=True),
                     ["post_id", "text_sentiment"]].assign(isu=isu)
              for isu, pola in POLA_ISU.items()]
    isu = pd.concat(bagian, ignore_index=True)
    assert len(isu) == 206 and isu["post_id"].nunique() == 198
    isu.insert(0, "no", range(1, len(isu) + 1))
    path_kunci, path_isu = LOKAL / "kunci_isu.csv", LOKAL / "baca_isu_rq1.csv"
    assert not path_kunci.exists() and not path_isu.exists(), "lembar isu sudah ada"
    simpan_lokal(isu[["no", "post_id", "isu"]], path_kunci)
    simpan_lokal(isu[["no", "isu", "text_sentiment"]].assign(cocok="", stance=""), path_isu)
    print(isu["isu"].value_counts().to_string())


PANDUAN_ISU = [
    ("Kolom", "Nilai", "Arti"),
    ("isu", "penuh_waktu", "Peluang diangkat / kerja penuh waktu / karyawan tetap / kontrak setelah magang"),
    ("isu", "substitusi", "Persepsi bahwa peserta magang menggantikan pekerja atau lowongan kerja menyempit"),
    ("isu", "eksploitasi", "Persepsi bahwa peserta dipakai sebagai tenaga kerja murah / dieksploitasi"),
    ("cocok", "ya", "Post memang membahas isu di kolom 'isu' itu"),
    ("cocok", "tidak", "Kata kunci salah tangkap (mis. 'kontrak' rumah, 'diangkat' topik lain)"),
    ("cocok", "ragu", "Tidak bisa dipastikan, mis. bergantung pada post yang dibalas/dikutip"),
    ("stance", "(hanya jika cocok=ya)", "Sama seperti label: sikap terhadap PROGRAM sebagai kebijakan"),
    ("stance", "", "mendukung / menolak / netral_tidak_jelas / tidak_berlaku; KOSONGKAN jika cocok bukan ya"),
    ("", "", ""),
    ("Aturan", "", "Satu post bisa muncul di beberapa baris (beberapa isu); nilai tiap baris untuk isunya sendiri"),
    ("Aturan", "", "Post yang cocok = persepsi/klaim, bukan bukti bahwa substitusi atau eksploitasi terjadi"),
    ("Aturan", "", "Dinilai manusia, bukan AI. Jangan ubah kolom 'no' atau urutan baris"),
    ("Selesai", "", "Simpan .xlsx dengan nama sama di tk3/lokal/, lalu: python tk3/05_evaluasi.py isu-gabung"),
]


def cmd_lembar_isu_xlsx(_):
    isu = baca(LOKAL / "baca_isu_rq1.csv")
    assert isu[["cocok", "stance"]].eq("").all().all(), "baca_isu_rq1.csv sudah berisi isian"
    tulis_xlsx(LOKAL / "baca_isu_rq1.xlsx", [
        ("isu", isu[["no", "isu", "text_sentiment", "cocok", "stance"]],
         {"cocok": ["ya", "tidak", "ragu"], "stance": STANCE},
         {"no": 6, "isu": 13, "text_sentiment": 90, "cocok": 10, "stance": 22}),
    ], PANDUAN_ISU)


def cmd_isu_gabung(_):
    kunci = baca(LOKAL / "kunci_isu.csv")
    xlsx = LOKAL / "baca_isu_rq1.xlsx"
    if xlsx.exists():
        print(f"membaca {xlsx.relative_to(ROOT)}")
        isian = baca_xlsx(xlsx, "isu")[["no", "cocok", "stance"]]
    else:
        isian = baca(LOKAL / "baca_isu_rq1.csv")[["no", "cocok", "stance"]]
    for x in (kunci, isian):
        x["no"] = x["no"].astype(int)
    for k in ("cocok", "stance"):
        isian[k] = bersihkan(isian[k])
    hasil = kunci.merge(isian, on="no", how="left", validate="one_to_one")
    assert len(isian) == len(kunci) == 206
    salah = hasil.loc[~hasil["cocok"].isin(["ya", "tidak", "ragu"]), "no"].tolist()
    assert not salah, f"cocok kosong/tidak valid di no {salah[:20]}"
    ya = hasil["cocok"].eq("ya")
    salah = hasil.loc[ya & ~hasil["stance"].isin(STANCE), "no"].tolist()
    assert not salah, f"stance wajib diisi untuk cocok=ya, cek no {salah[:20]}"
    salah = hasil.loc[~ya & hasil["stance"].ne(""), "no"].tolist()
    assert not salah, f"stance harus kosong jika cocok bukan ya, cek no {salah[:20]}"
    simpan_out(hasil[["post_id", "isu", "cocok", "stance"]], OUT / "isu_rq1.csv", index=False)
    print(pd.crosstab(hasil["isu"], hasil["cocok"], margins=True).to_string())
    print()
    print(pd.crosstab(hasil.loc[ya, "isu"], hasil.loc[ya, "stance"], margins=True).to_string())


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="perintah", required=True)
    for nama, fungsi in (("sampel", cmd_sampel), ("lembar-xlsx", cmd_lembar_xlsx),
                         ("kappa", cmd_kappa), ("kunci", cmd_kunci),
                         ("baca-topik", cmd_baca_topik), ("lembar-topik-xlsx", cmd_lembar_topik_xlsx),
                         ("cek-topik", cmd_cek_topik), ("isu-buat", cmd_isu_buat),
                         ("lembar-isu-xlsx", cmd_lembar_isu_xlsx), ("isu-gabung", cmd_isu_gabung)):
        sub.add_parser(nama).set_defaults(fungsi=fungsi)
    ev = sub.add_parser("evaluasi")
    ev.add_argument("--prediksi", default=str(LOKAL / "sentimen_per_post.csv"),
                    help="sentimen_per_post.csv dari Orang 2 (bawaan: tk3/lokal/)")
    ev.set_defaults(fungsi=cmd_evaluasi)
    args = p.parse_args()
    args.fungsi(args)


if __name__ == "__main__":
    main()
