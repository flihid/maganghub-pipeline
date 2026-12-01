"""Klasifikasi sentimen dengan Claude (Opus 5.5 dan Haiku 5.5) dan validasi output-nya.

    python tk3/07_llm_sentimen.py jalankan --model opus --izinkan-kirim   # 181 post uji
    python tk3/07_llm_sentimen.py validasi                                 # format dan konsistensi
    python tk3/07_llm_sentimen.py semua --model opus --izinkan-kirim      # sisa dari 3.948 post
    python tk3/07_llm_sentimen.py rekap-semua --model opus                # satu label per post

Perintah dengan --izinkan-kirim mengirim teks post ke Anthropic.

Claude dipanggil lewat Claude Code CLI dengan login langganan, bukan API key. Setiap permintaan
adalah sesi baru di folder kosong tanpa tools, MCP, atau riwayat, sehingga Claude tidak bisa
membuka berkas label. Yang dikirim hanya prompt, nomor urut, dan teks post. Label manual dan
post_id tidak dikirim. Suhu dan seed tidak bisa diatur, jadi keterulangan diuji dengan putaran kedua.

Aturan label di tk3/prompt/ ditulis sebelum skor LLM dilihat. Setelah skor keluar, prompt tidak
diubah. Contoh few-shot dibuat sendiri dan bukan post dari dataset.
"""
import argparse
import glob
import json
import re
import subprocess
import tempfile
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from datetime import datetime

import pandas as pd
from sklearn.metrics import cohen_kappa_score, f1_score

from umum import LOKAL, ROOT, TK3, baca, muat, simpan

MODEL = {"opus": "claude-opus-5-5", "haiku": "claude-haiku-5-5"}
N_PARALEL = 4
EFFORT = "medium"
UKURAN_BATCH = 20
KELAS = ["negatif", "netral", "positif"]
TIDAK_VALID = "tidak_valid"
# Putaran 2 memakai prompt dan batch yang sama untuk mengukur keterulangan. Prompt few-shot dipakai
# untuk seluruh data, jadi keterulangannya juga diuji. Haiku tersedia sebagai pilihan, tetapi hasil
# akhir memakai Opus karena model dan prompt-nya sudah dievaluasi pada label manual.
DASAR = [("zero", 1), ("few", 1), ("zero_balik", 1), ("zero", 2)]
JALANKAN = {"opus": DASAR + [("few", 2)], "haiku": DASAR + [("few", 2)]}
VARIAN_AKHIR = "few"
# Batas pemakaian langganan (0-1). Permintaan baru dihentikan jika batas tercapai atau tidak terbaca.
BATAS_KUOTA = {"five_hour": 0.95, "seven_day": 0.85}
# Akun lembaga atau komunitas publik. Username lain yang masih tersisa di teks disamarkan.
AKUN_PUBLIK = {"kemnakerri", "bankmandiri", "pegadaian", "ugm_fess"}
PENGINGAT = ("Jawaban sebelumnya tidak lengkap atau tidak sesuai format untuk post berikut. "
             "Beri label lagi dan ikuti format JSON yang diminta.\n\n")
PROMPT = TK3 / "prompt"
OUT = TK3 / "output"
MENTAH = LOKAL / "llm_mentah.jsonl"
MENTAH_SEMUA = LOKAL / "llm_mentah_semua.jsonl"


def prompt_sistem(varian):
    if varian != "few":
        return (PROMPT / f"{varian}.txt").read_text(encoding="utf-8").strip()
    contoh = json.loads((PROMPT / "few_contoh.json").read_text(encoding="utf-8"))
    teks = [bungkus(i, c["teks"]) for i, c in enumerate(contoh, 1)]
    jawab = {"hasil": [{"no": i, "sentimen": c["sentimen"]} for i, c in enumerate(contoh, 1)]}
    return (prompt_sistem("zero") + "\n\nContoh masukan (bukan bagian dari data yang dinilai):\n" + "\n".join(teks)
            + "\n\nContoh jawaban:\n" + json.dumps(jawab, ensure_ascii=False))


def bungkus(no, teks):
    # Tag di dalam post dihapus agar isi post tidak bisa keluar dari bagian data.
    isi = re.sub(r"</?post[^>]*>", "", teks)
    return f'<post no="{no}">{isi}</post>'


def tanya(model_id, sistem, pesan):
    """Satu sesi Claude baru yang terisolasi. Berhenti bila isolasi atau modelnya tidak sesuai."""
    perintah = ["claude", "-p", "--model", model_id, "--effort", EFFORT, "--system-prompt", sistem, "--tools", "",
                "--strict-mcp-config", "--safe-mode", "--disable-slash-commands", "--no-session-persistence",
                "--output-format", "stream-json", "--verbose"]
    with tempfile.TemporaryDirectory() as kosong:
        p = subprocess.run(perintah, input=pesan, capture_output=True, text=True, encoding="utf-8",
                           cwd=kosong, timeout=300)
    kejadian = [json.loads(b) for b in p.stdout.splitlines() if b.strip().startswith("{")]
    awal = next((k for k in kejadian if k.get("type") == "system" and k.get("subtype") == "init"), None)
    akhir = next((k for k in kejadian if k.get("type") == "result"), None)
    if awal is None or akhir is None or akhir.get("is_error"):
        raise SystemExit(f"Claude gagal (kode {p.returncode}): {(akhir or {}).get('result') or p.stderr[:300]}")
    model = {k["message"]["model"] for k in kejadian if k.get("type") == "assistant"}
    assert awal["tools"] == [] and awal["mcp_servers"] == [], "isolasi gagal: tools atau MCP masih aktif"
    assert model == {model_id}, f"model penjawab tidak sesuai: {model}"
    kuota = {}
    for k in kejadian:
        if k.get("type") == "rate_limit_event":
            jendela = (k.get("rate_limit_info") or {}).get("unifiedWindows") or {}
            kuota |= {n: v.get("utilization") for n, v in jendela.items()}
    pakai = {"kuota": kuota, "token": akhir.get("modelUsage") or {}}
    return akhir["result"], awal["claude_code_version"], pakai


def validasi_jawaban(teks, nomor):
    """Kembalikan (label per nomor, masalah per nomor). Nomor bermasalah akan dicoba ulang."""
    bersih = re.sub(r"^```(?:json)?\s*|\s*```$", "", teks.strip())
    try:
        data = json.loads(bersih)
    except json.JSONDecodeError:
        return {}, {n: "bukan_json" for n in nomor}
    if not isinstance(data, dict) or set(data) != {"hasil"} or not isinstance(data["hasil"], list):
        return {}, {n: "struktur_salah" for n in nomor}
    hasil = data["hasil"]
    if not all(isinstance(h, dict) and set(h) == {"no", "sentimen"} and type(h["no"]) is int for h in hasil):
        return {}, {n: "struktur_salah" for n in nomor}
    if not {h["no"] for h in hasil} <= set(nomor):
        return {}, {n: "nomor_asing" for n in nomor}
    label, masalah = {}, {}
    for n in nomor:
        cocok = [h["sentimen"] for h in hasil if h["no"] == n]
        if len(cocok) != 1:
            masalah[n] = "nomor_ganda" if cocok else "nomor_hilang"
        elif cocok[0] not in KELAS:
            masalah[n] = "label_di_luar_daftar"
        else:
            label[n] = cocok[0]
    return label, masalah


def data_uji():
    anotasi = baca(OUT / "anotasi_final.csv")[["post_id", "sentimen_final"]]
    df = anotasi[anotasi["sentimen_final"].isin(KELAS)].merge(
        muat(True)[["post_id", "text_sentiment"]], on="post_id", how="left", validate="one_to_one")
    assert len(df) == 181 and df["text_sentiment"].notna().all()
    return df


def rapi(teks):
    return " ".join(teks.lower().split())


def cek_sebelum_kirim(df):
    """Contoh few-shot bukan dari dataset, dan teks yang dikirim tidak memuat kontak atau @username."""
    semua = {rapi(t) for t in muat(True)["text_sentiment"]}
    contoh = json.loads((PROMPT / "few_contoh.json").read_text(encoding="utf-8"))
    assert all(rapi(c["teks"]) not in semua and c["sentimen"] in KELAS for c in contoh)
    pola = r"@\w+|https?://|\b(?:\+?62|0)8\d{7,}\b|\b\d{16}\b|[\w.+-]+@[\w-]+\.\w+"
    assert not df["text_sentiment"].str.contains(pola, regex=True).any(), "ada data pribadi yang belum disamarkan"


def samarkan(df):
    """Ganti username yang masih tersisa dengan [USER], kecuali akun lembaga atau komunitas publik."""
    nama = set()
    for path in glob.glob(str(ROOT / "data/raw/x_*.jsonl")):
        with open(path, encoding="utf-8") as f:
            nama |= {str(json.loads(b).get("username") or "").lower().lstrip("@") for b in f}
    nama = {n for n in nama if len(n) >= 4} - AKUN_PUBLIK

    def ganti(m):
        kata = m.group(0).lstrip("@")
        rahasia = kata.lower() in nama or (m.group(0).startswith("@") and kata.lower() not in AKUN_PUBLIK)
        return "[USER]" if rahasia else kata

    hasil = df.assign(text_sentiment=df["text_sentiment"].str.replace(r"@*\w+", ganti, regex=True))
    print("post yang teksnya disamarkan atau dirapikan:", int(hasil["text_sentiment"].ne(df["text_sentiment"]).sum()))
    return hasil


def baca_mentah(path):
    if not path.exists():
        return []
    return [json.loads(b) for b in path.read_text(encoding="utf-8").splitlines()]


def proses_batch(nama_model, varian, putaran, b, potongan):
    sistem, model_id = prompt_sistem(varian), MODEL[nama_model]
    # Nomor hanya urutan di dalam batch, bukan post_id.
    teks = dict(enumerate(potongan["text_sentiment"], 1))
    ids = dict(enumerate(potongan["post_id"], 1))
    jawab1, versi, pakai = tanya(model_id, sistem, "\n".join(bungkus(n, t) for n, t in teks.items()))
    label, masalah1 = validasi_jawaban(jawab1, list(teks))
    jawab2, masalah2, pemakaian = "", {}, [pakai]
    if masalah1:  # satu kali percobaan ulang, hanya untuk nomor yang bermasalah
        jawab2, _, pakai2 = tanya(model_id, sistem, PENGINGAT + "\n".join(bungkus(n, teks[n]) for n in masalah1))
        pemakaian.append(pakai2)
        ulang, masalah2 = validasi_jawaban(jawab2, list(masalah1))
        label |= ulang
    return {"varian": varian, "putaran": putaran, "batch": b, "model": model_id, "effort": EFFORT,
            "versi_cli": versi, "waktu": datetime.now().astimezone().isoformat(timespec="seconds"),
            "jawaban_1": jawab1, "jawaban_2": jawab2, "pemakaian": pemakaian,
            "post": [{"post_id": ids[n], "label": label.get(n, TIDAK_VALID),
                      "masalah_1": masalah1.get(n, ""), "masalah_2": masalah2.get(n, "")} for n in teks]}


def alasan_berhenti(kuota):
    """Kembalikan alasan berhenti, atau string kosong jika masih boleh mengirim."""
    for nama, batas in BATAS_KUOTA.items():
        nilai = kuota.get(nama)
        if nilai is None:
            return f"pemakaian {nama} tidak terbaca"
        if nilai >= batas:
            return f"pemakaian {nama} {nilai:.0%}, batasnya {batas:.0%}"
    return ""


def kirim(nama_model, tugas, path, maks=None):
    """tugas = [(varian, putaran, nomor_batch, potongan)]. Hasil langsung disimpan, jadi bisa dilanjutkan."""
    selesai = {(r["model"], r["varian"], r["putaran"], r["batch"]) for r in baca_mentah(path)}
    sisa = [t for t in tugas if (MODEL[nama_model], *t[:3]) not in selesai][:maks]
    print(f"{nama_model}: {len(tugas)} batch, akan dikirim {len(sisa)}", flush=True)
    mulai, bermasalah, ke, alasan, antre = time.time(), 0, 0, "", list(sisa)
    with ThreadPoolExecutor(N_PARALEL) as kolam, path.open("a", encoding="utf-8") as f:
        # Satu batch dijalankan lebih dulu, jadi kuota sudah diketahui sebelum pengiriman paralel.
        jalan = {kolam.submit(proses_batch, nama_model, *antre.pop(0))} if antre else set()
        while jalan:
            beres, jalan = wait(jalan, return_when=FIRST_COMPLETED)
            for hasil in beres:
                r, ke = hasil.result(), ke + 1
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
                f.flush()
                bermasalah += sum(x["masalah_1"] != "" for x in r["post"])
                kuota = r["pemakaian"][-1]["kuota"]
                alasan = alasan or alasan_berhenti(kuota)
                if ke == 1 or ke % 10 == 0 or ke == len(sisa) or alasan:
                    persen = ", ".join(f"{k} {v:.0%}" for k, v in kuota.items() if v is not None)
                    print(f"{ke}/{len(sisa)}, {time.time() - mulai:.0f} dtk, post bermasalah {bermasalah}, {persen}",
                          flush=True)
            while antre and not alasan and len(jalan) < N_PARALEL:
                jalan.add(kolam.submit(proses_batch, nama_model, *antre.pop(0)))
    if antre:
        print(f"BERHENTI: {alasan}. Sisa {len(antre)} batch; jalankan perintah yang sama untuk melanjutkan.", flush=True)
    else:
        print("SELESAI", flush=True)


def potong(df):
    return [df.iloc[i:i + UKURAN_BATCH] for i in range(0, len(df), UKURAN_BATCH)]


def jalankan(nama_model, maks=None):
    asli = data_uji()
    df = samarkan(asli)
    # Skor Opus dibuat dari teks asli. Jika teks uji berubah, perbandingannya tidak lagi adil.
    assert df["text_sentiment"].equals(asli["text_sentiment"])
    cek_sebelum_kirim(df)
    kirim(nama_model, [(v, p, b, x) for v, p in JALANKAN[nama_model] for b, x in enumerate(potong(df))],
          MENTAH, maks)


def data_sisa():
    """Post selain 181 data uji, diacak agar satu batch tidak berisi post dari waktu yang sama."""
    df = muat(True)[["post_id", "text_sentiment"]]
    df = df[~df["post_id"].isin(data_uji()["post_id"])].sort_values("post_id")
    assert len(df) == 3948 - 181
    return df.sample(frac=1, random_state=42).reset_index(drop=True)


def semua(nama_model, maks=None):
    df = samarkan(data_sisa())
    cek_sebelum_kirim(df)
    kirim(nama_model, [(VARIAN_AKHIR, 1, b, x) for b, x in enumerate(potong(df))], MENTAH_SEMUA, maks)


def rekap_semua(nama_model, _maks=None):
    """Gabungkan label 181 data uji (putaran 1, yang dievaluasi) dengan label post lainnya."""
    model_id = MODEL[nama_model]
    pilih = lambda r: r["model"] == model_id and r["varian"] == VARIAN_AKHIR and r["putaran"] == 1  # noqa: E731
    uji = [r for r in baca_mentah(MENTAH) if pilih(r)]
    lain = [r for r in baca_mentah(MENTAH_SEMUA) if pilih(r)]
    t = pd.DataFrame([x for r in uji + lain for x in r["post"]])
    final = muat(True)[["post_id"]]
    assert t["post_id"].is_unique and set(t["post_id"]) == set(final["post_id"]), "label belum lengkap"
    gagal, invalid = t["masalah_1"].ne(""), t["label"].eq(TIDAK_VALID)
    waktu = [r["waktu"] for r in lain]
    ringkas = {"model": model_id, "effort": EFFORT, "prompt": VARIAN_AKHIR, "n_post": len(t),
               "n_dari_data_uji": sum(len(r["post"]) for r in uji), "ukuran_batch": UKURAN_BATCH,
               "diulang": int(gagal.sum()), "tetap_tidak_valid": int(invalid.sum()),
               **{f"n_{k}": int(t["label"].eq(k).sum()) for k in ("positif", "netral", "negatif")},
               "versi_cli": "; ".join(sorted({r["versi_cli"] for r in uji + lain})),
               "mulai": min(waktu), "selesai": max(waktu)}
    simpan(pd.DataFrame([ringkas]), OUT / "ringkasan_llm_semua.csv")
    print(pd.Series(ringkas).to_string())
    if invalid.any():
        raise SystemExit(f"{int(invalid.sum())} post tidak punya label valid. Putuskan bersama tim sebelum dipakai.")
    hasil = final.merge(t[["post_id", "label"]], on="post_id", validate="one_to_one")
    simpan(hasil.rename(columns={"label": "label_llm"}), OUT / "sentimen_llm_per_post.csv")


def validasi():
    df = data_uji()
    rekam = baca_mentah(MENTAH)
    manusia = df["sentimen_final"].to_numpy()
    prediksi, format_, konsisten = df[["post_id"]].copy(), [], []

    for nama_model, model_id in MODEL.items():
        milik = [r for r in rekam if r["model"] == model_id]
        if not milik:
            print(f"{nama_model}: belum dijalankan")
            continue
        t = pd.DataFrame([{"varian": r["varian"], "putaran": r["putaran"], **x} for r in milik for x in r["post"]])
        assert not t.duplicated(["varian", "putaran", "post_id"]).any()
        assert set(zip(t["varian"], t["putaran"])) == set(JALANKAN[nama_model]), f"{nama_model}: putaran belum lengkap"
        assert len(t) == len(JALANKAN[nama_model]) * len(df) and set(t["post_id"]) == set(df["post_id"])
        print(f"{nama_model}: {model_id} | CLI {sorted({r['versi_cli'] for r in milik})} | "
              f"{min(r['waktu'] for r in milik)} sampai {max(r['waktu'] for r in milik)}")
        hasil = {k: g.set_index("post_id")["label"].loc[df["post_id"]].to_numpy()
                 for k, g in t.groupby(["varian", "putaran"])}
        for v in ("zero", "few", "zero_balik"):
            prediksi[f"llm_{nama_model}_{v}"] = hasil[(v, 1)]
        for (v, putaran), g in t.groupby(["varian", "putaran"], sort=False):
            gagal = g["masalah_1"].ne("")
            jenis = "; ".join(f"{k}={n}" for k, n in g.loc[gagal, "masalah_1"].value_counts().items())
            format_.append({"model": model_id, "effort": EFFORT, "prompt": v, "putaran": putaran, "n": len(g),
                            "valid_percobaan_1": int((~gagal).sum()), "diulang": int(gagal.sum()),
                            "valid_setelah_ulang": int((gagal & g["label"].ne(TIDAK_VALID)).sum()),
                            "tetap_tidak_valid": int(g["label"].eq(TIDAK_VALID).sum()), "jenis_masalah": jenis or "-"})
        pasangan = [("zero-shot putaran 1 vs 2", hasil[("zero", 1)], hasil[("zero", 2)])]
        if ("few", 2) in hasil:
            pasangan.append(("few-shot putaran 1 vs 2", hasil[("few", 1)], hasil[("few", 2)]))
        pasangan += [("zero-shot vs urutan label dibalik", hasil[("zero", 1)], hasil[("zero_balik", 1)]),
                     ("zero-shot vs few-shot", hasil[("zero", 1)], hasil[("few", 1)])]
        pasangan += [(f"{v} putaran {n} vs label manual", manusia, x) for (v, n), x in hasil.items()]
        konsisten += [{"model": model_id, "perbandingan": nama, "n": len(a),
                       "kesepakatan": round(float((a == b).mean()), 4),
                       "kappa": round(float(cohen_kappa_score(a, b)), 4),
                       "macro_f1": (round(float(f1_score(a, b, labels=KELAS, average="macro")), 4)
                                    if "label manual" in nama else None)} for nama, a, b in pasangan]

    if {"llm_opus_few", "llm_haiku_few"} <= set(prediksi):
        a, b = prediksi["llm_opus_few"], prediksi["llm_haiku_few"]
        konsisten.append({"model": "opus vs haiku", "perbandingan": "few-shot putaran 1", "n": len(a),
                          "kesepakatan": round(float((a == b).mean()), 4),
                          "kappa": round(float(cohen_kappa_score(a, b)), 4)})
    simpan(prediksi, OUT / "llm_prediksi.csv")
    simpan(pd.DataFrame(format_), OUT / "llm_validasi_format.csv")
    simpan(pd.DataFrame(konsisten), OUT / "llm_konsistensi.csv")
    print(pd.DataFrame(format_).to_string(index=False))
    print(pd.DataFrame(konsisten).to_string(index=False))
    cek_pelabel(prediksi)

    # Lembar privat untuk dibaca manusia.
    salah = df.merge(prediksi, on="post_id", validate="one_to_one")
    for c in [k for k in prediksi if k.endswith("_few")]:
        x = salah[salah[c].ne(salah["sentimen_final"])]
        x = x.sample(min(20, len(x)), random_state=42)
        simpan(x[["post_id", "sentimen_final", c, "text_sentiment"]].assign(dugaan_penyebab=""),
               LOKAL / f"salah_{c}.csv")


def cek_pelabel(llm):
    """Bandingkan model dengan tiap pelabel, dan pisahkan post yang label awalnya sama atau berbeda."""
    d = baca(OUT / "anotasi_final.csv").merge(llm, on="post_id", validate="one_to_one").merge(
        baca(OUT / "sentimen_per_post.csv")[["post_id", "label_b"]], on="post_id", validate="one_to_one")
    assert len(d) == 181
    sumber = {"pelabel 1": "sentimen_1", "pelabel 2": "sentimen_2", "label final": "sentimen_final"}
    sama = d["sentimen_1"].eq(d["sentimen_2"])
    baris = []
    nama_llm = {"Claude Opus 5.5 few-shot": "llm_opus_few", "Claude Haiku 5.5 few-shot": "llm_haiku_few"}
    for nama, kolom in {"pelabel 1": "sentimen_1", **{k: v for k, v in nama_llm.items() if v in d},
                        "model B": "label_b"}.items():
        for target, k in sumber.items():
            if kolom != k:
                baris.append(("semua", nama, target, d[kolom], d[k]))
        if kolom != "sentimen_1":
            baris.append(("pelabel sepakat", nama, "label final", d.loc[sama, kolom], d.loc[sama, "sentimen_final"]))
            baris.append(("pelabel berbeda", nama, "label final", d.loc[~sama, kolom], d.loc[~sama, "sentimen_final"]))
    t = pd.DataFrame([{"kelompok": g, "sumber": x, "pembanding": y, "n": len(u), "n_sama": int((u == v).sum()),
                       "kesepakatan": round(float((u == v).mean()), 4), "kappa": round(float(cohen_kappa_score(u, v)), 4)}
                      for g, x, y, u, v in baris])
    simpan(t, OUT / "llm_vs_pelabel.csv")
    print(t.to_string(index=False))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("perintah", choices=["jalankan", "validasi", "semua", "rekap-semua"])
    p.add_argument("--model", choices=MODEL, default="opus")
    p.add_argument("--maks", type=int, help="jumlah batch maksimal yang dikirim")
    p.add_argument("--izinkan-kirim", action="store_true", help="wajib untuk jalankan dan semua: teks post dikirim ke Anthropic")
    a = p.parse_args()
    if a.perintah in ("jalankan", "semua") and not a.izinkan_kirim:
        p.error(f"{a.perintah} mengirim teks post ke Anthropic. Tambahkan --izinkan-kirim kalau sudah disetujui tim.")
    if a.perintah == "validasi":
        validasi()
    else:
        {"jalankan": jalankan, "semua": semua, "rekap-semua": rekap_semua}[a.perintah](a.model, a.maks)
