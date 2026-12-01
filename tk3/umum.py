"""Fungsi bersama untuk skrip Orang 2 (topik, sentimen, gabungan).

Dua mode:
- sementara (bawaan): 4.162 post sebelum dataset dikunci. Keluaran ke tk3/lokal/sementara/.
- final (--final)   : memakai tk3/output/dataset_final.csv. Keluaran ke tk3/output/ dan tk3/gambar/.
"""
import hashlib
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
TK3 = ROOT / "tk3"
LOKAL = TK3 / "lokal"
BASIS = ROOT / "data/processed/preprocess_20261026_3067bfd95e/model_ready_x_tanpa_resmi_media.csv"
PERIODE = {
    "fase1_pengumuman": "Periode 1",
    "fase2_seleksi": "Periode 2",
    "fase3_penempatan": "Periode 3",
}


def baca(path):
    """Baca CSV dengan ID sebagai string dan sel kosong tetap kosong."""
    return pd.read_csv(path, dtype={"post_id": str, "conversation_id": str},
                       keep_default_na=False, encoding="utf-8-sig")


def simpan(df, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, encoding="utf-8")
    print(f"tersimpan: {path.relative_to(ROOT)} ({len(df)} baris)")


def folder(final):
    """Kembalikan (folder tabel, folder gambar) sesuai mode."""
    if final:
        out, gambar = TK3 / "output", TK3 / "gambar"
    else:
        out, gambar = LOKAL / "sementara", LOKAL / "sementara/gambar"
    out.mkdir(parents=True, exist_ok=True)
    gambar.mkdir(parents=True, exist_ok=True)
    return out, gambar


def muat(final):
    """Muat post beserta periode dan minggu. Mode final mengikuti dataset_final.csv."""
    basis = baca(BASIS)
    assert len(basis) == 4162 and basis["post_id"].is_unique, "basis berubah dari acuan TK2"
    if not final:
        # Kandidat pengecualian (mis. akun layanan bank) untuk uji coba saja. Keputusan ada di Orang 1.
        kandidat = LOKAL / "pengecualian_sementara.csv"
        if kandidat.exists():
            buang = baca(kandidat)["post_id"]
            assert buang.isin(basis["post_id"]).all()
            basis = basis[~basis["post_id"].isin(buang)].reset_index(drop=True)
            print(f"dikeluarkan sementara: {len(buang)} post")
        tanggal = pd.to_datetime(basis["tanggal_wib"])
        basis["periode"] = basis["fase"].map(PERIODE)
        basis["minggu"] = (tanggal - pd.to_timedelta(tanggal.dt.weekday, unit="D")).dt.strftime("%Y-%m-%d")
        assert basis["periode"].notna().all()
        print(f"MODE SEMENTARA: {len(basis)} post, belum boleh dipakai di laporan")
        return basis

    path = TK3 / "output/dataset_final.csv"
    if not path.exists():
        raise SystemExit("tk3/output/dataset_final.csv belum ada. Tunggu Orang 1, atau jalankan tanpa --final.")
    kunci = baca(path)
    kurang = {"post_id", "fase", "periode", "minggu"} - set(kunci.columns)
    assert not kurang, f"kolom dataset_final.csv kurang: {sorted(kurang)}"
    assert kunci["post_id"].is_unique, "post_id ganda di dataset_final.csv"
    assert kunci["post_id"].isin(basis["post_id"]).all(), "ada post_id di luar basis"
    df = kunci[["post_id", "fase", "periode", "minggu"]].merge(
        basis.drop(columns="fase"), on="post_id", how="left", validate="one_to_one")
    assert df["fase"].map(PERIODE).eq(df["periode"]).all(), "fase dan periode tidak cocok"
    assert pd.to_datetime(df["minggu"], format="%Y-%m-%d").dt.weekday.eq(0).all(), "minggu harus tanggal Senin"
    print(f"MODE FINAL: {len(df)} post")
    return df


def sidik(teks):
    """Sidik isi teks, supaya cache tidak dipakai bila teksnya berubah."""
    return [hashlib.sha256(t.encode("utf-8")).hexdigest()[:16] for t in teks]
