#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CekKontras - Pemeriksa Keterbacaan Warna
Mata Kuliah Sistem Multimedia (CBK2CAB3)

Masalah yang diselesaikan:
    Poster, slide, dan desain aplikasi sering memakai pasangan warna teks-latar
    yang tampak bagus bagi pembuatnya tetapi sulit dibaca oleh orang yang
    penglihatannya kurang tajam, melihat dari jauh, atau memakai layar redup.

Dua perintah:
    cek    : periksa satu pasang warna (teks dan latar) lalu beri saran perbaikan
    palet  : ambil warna dominan dari sebuah gambar desain dan tampilkan
             pasangan warna mana yang layak dipakai sebagai teks-latar

Contoh:
    python cekkontras.py cek "#777777" "#FFFFFF"
    python cekkontras.py cek "#FFD700" "#FFFFFF" --besar
    python cekkontras.py palet poster.png --jumlah 6
"""

import argparse
import colorsys
import os
import sys

from PIL import Image, ImageOps

# Ambang rasio kontras menurut WCAG 2.x (Web Content Accessibility Guidelines)
AMBANG = {
    "AA teks biasa": 4.5,
    "AA teks besar": 3.0,
    "AAA teks biasa": 7.0,
    "AAA teks besar": 4.5,
}


# ----------------------------------------------------------------------
# Modul 1 - Akuisisi & Pengolahan warna
# ----------------------------------------------------------------------
def baca_hex(teks):
    """Ubah '#RRGGBB' atau '#RGB' (tanda # boleh dihilangkan) menjadi (R, G, B) 0-255."""
    t = teks.strip().lstrip("#")
    if len(t) == 3:                      # '#F80' berarti '#FF8800'
        t = "".join(huruf * 2 for huruf in t)
    if len(t) != 6:
        raise ValueError(f"Format warna salah: '{teks}'. Contoh yang benar: #FF8800")
    try:
        return tuple(int(t[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        raise ValueError(f"Format warna salah: '{teks}'. Hanya boleh 0-9 dan A-F.")


def ke_hex(rgb):
    """Ubah (R, G, B) menjadi teks '#RRGGBB'."""
    return "#{:02X}{:02X}{:02X}".format(*rgb)


def hitung_luma(rgb):
    """Luma Y menurut materi Konsep Warna (YIQ/YUV): Y = 0,299 R + 0,587 G + 0,114 B.
    Dihitung langsung pada nilai gamma (tanpa linearisasi), skala 0-255."""
    r, g, b = rgb
    return 0.299 * r + 0.587 * g + 0.114 * b


def ke_linear(nilai_8bit):
    """Hilangkan koreksi gamma sRGB: dari nilai tersimpan menjadi cahaya linear 0-1."""
    c = nilai_8bit / 255
    if c <= 0.04045:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def luminansi_relatif(rgb):
    """Luminansi relatif WCAG: 0 (hitam) sampai 1 (putih).
    L = 0,2126 R + 0,7152 G + 0,0722 B, dengan R, G, B sudah linear."""
    r, g, b = (ke_linear(v) for v in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def ke_hsv(rgb):
    """RGB -> (H derajat 0-360, S 0-1, V 0-1) memakai modul bawaan colorsys."""
    h, s, v = colorsys.rgb_to_hsv(*(c / 255 for c in rgb))
    return h * 360, s, v


def dari_hsv(h, s, v):
    """(H derajat, S, V) -> (R, G, B) 0-255."""
    r, g, b = colorsys.hsv_to_rgb(h / 360, s, v)
    return (round(r * 255), round(g * 255), round(b * 255))


def buka_gambar(path):
    """Akuisisi: baca gambar, tegakkan orientasi, ubah ke RGB (alpha -> latar putih)."""
    if not os.path.isfile(path):
        raise FileNotFoundError(f"Berkas tidak ditemukan: {path}")
    try:
        gambar = Image.open(path)
        gambar.load()
    except Exception:
        raise ValueError("Berkas bukan gambar yang valid atau rusak.")
    gambar = ImageOps.exif_transpose(gambar)
    if gambar.mode in ("RGBA", "LA", "P"):
        gambar = gambar.convert("RGBA")
        latar = Image.new("RGB", gambar.size, (255, 255, 255))
        latar.paste(gambar, mask=gambar.split()[-1])
        return latar
    return gambar.convert("RGB")


# ----------------------------------------------------------------------
# Modul 2 - Analisis kontras
# ----------------------------------------------------------------------
def rasio_kontras(rgb_a, rgb_b):
    """Rasio kontras WCAG = (L terang + 0,05) / (L gelap + 0,05). Rentang 1 sampai 21."""
    la, lb = luminansi_relatif(rgb_a), luminansi_relatif(rgb_b)
    terang, gelap = max(la, lb), min(la, lb)
    return (terang + 0.05) / (gelap + 0.05)


def nilai_lulus(rasio):
    """Kembalikan dict {nama ambang: True/False}."""
    return {nama: rasio >= batas for nama, batas in AMBANG.items()}


def cari_saran(teks, latar, target):
    """Cari warna teks baru yang lolos target, dengan mengubah hanya kecerahan (V di HSV).

    Corak (H) dan kejenuhan (S) dipertahankan agar identitas warna tidak berubah.
    Arah perubahan: jika latar terang, teks digelapkan; jika latar gelap, teks diterangkan.
    Mengembalikan warna saran, atau None bila tidak ada yang lolos (mis. latar abu-abu menengah).
    """
    h, s, v = ke_hsv(teks)
    latar_terang = luminansi_relatif(latar) > 0.18   # titik ~ tengah persepsi antara hitam & putih
    langkah = -0.01 if latar_terang else 0.01
    for _ in range(100):
        v = round(v + langkah, 2)
        if v < 0 or v > 1:
            break
        kandidat = dari_hsv(h, s, v)
        if rasio_kontras(kandidat, latar) >= target:
            return kandidat
    return None


def ambil_warna_dominan(gambar, jumlah):
    """Kuantisasi warna: kurangi gambar menjadi `jumlah` warna lalu hitung porsi tiap warna.

    Gambar dikecilkan dulu (maks. 200 piksel) agar cepat; porsi tetap representatif.
    Mengembalikan daftar [(rgb, persen)] dari yang terbanyak.
    """
    kecil = gambar.copy()
    kecil.thumbnail((200, 200))
    hasil = kecil.quantize(colors=jumlah, method=Image.MEDIANCUT)
    palet = hasil.getpalette()
    total = kecil.width * kecil.height
    daftar = []
    for banyak, indeks in hasil.getcolors():
        rgb = tuple(palet[indeks * 3: indeks * 3 + 3])
        daftar.append((rgb, banyak * 100 / total))
    daftar.sort(key=lambda x: -x[1])
    return daftar


# ----------------------------------------------------------------------
# Tampilan
# ----------------------------------------------------------------------
def tanda(lulus):
    return "LULUS " if lulus else "GAGAL "


def blok_warna(rgb):
    """Blok warna di terminal yang mendukung warna 24-bit; aman bila tidak didukung."""
    if not sys.stdout.isatty():
        return ""
    return "\x1b[48;2;{};{};{}m    \x1b[0m ".format(*rgb)


def cetak_info_warna(nama, rgb):
    h, s, v = ke_hsv(rgb)
    print(f"  {blok_warna(rgb)}{nama:<6}: {ke_hex(rgb)}  RGB{rgb}")
    print(f"           HSV = ({h:.0f}°, {s*100:.0f}%, {v*100:.0f}%)   "
          f"Luma Y = {hitung_luma(rgb):.0f}/255   Luminansi relatif = {luminansi_relatif(rgb):.3f}")


# ----------------------------------------------------------------------
# Perintah: cek
# ----------------------------------------------------------------------
def jalankan_cek(args):
    teks, latar = baca_hex(args.teks), baca_hex(args.latar)
    rasio = rasio_kontras(teks, latar)
    lulus = nilai_lulus(rasio)
    jenis = "AA teks besar" if args.besar else "AA teks biasa"

    garis = "=" * 60
    print(garis)
    print(" LAPORAN KONTRAS WARNA")
    print(garis)
    cetak_info_warna("Teks", teks)
    cetak_info_warna("Latar", latar)
    print()
    print(f" Rasio kontras : {rasio:.2f} : 1   (skala 1 sampai 21)")
    print()
    for nama, batas in AMBANG.items():
        print(f"   {tanda(lulus[nama])} {nama:<15} butuh >= {batas:g}")
    print()
    if lulus[jenis]:
        print(f" Kesimpulan    : memenuhi syarat dasar ({jenis}).")
    else:
        print(f" Kesimpulan    : TIDAK memenuhi syarat dasar ({jenis}).")
        saran = cari_saran(teks, latar, AMBANG[jenis])
        if saran:
            print(f" Saran         : ganti teks menjadi {ke_hex(saran)} "
                  f"(rasio {rasio_kontras(saran, latar):.2f} : 1), corak tetap sama.")
        else:
            print(" Saran         : tidak ada nuansa warna ini yang lolos pada latar tersebut;")
            print("                 ubah warna latar atau pakai hitam/putih untuk teks.")
    print(garis)


# ----------------------------------------------------------------------
# Perintah: palet
# ----------------------------------------------------------------------
def jalankan_palet(args):
    gambar = buka_gambar(args.gambar)
    dominan = ambil_warna_dominan(gambar, args.jumlah)

    print("=" * 60)
    print(f" PALET WARNA: {args.gambar}  ({gambar.width} x {gambar.height} piksel)")
    print("=" * 60)
    for i, (rgb, persen) in enumerate(dominan, start=1):
        print(f"  {i}. {blok_warna(rgb)}{ke_hex(rgb)}  {persen:5.1f}%   Y={hitung_luma(rgb):3.0f}")

    pasangan = []
    for i in range(len(dominan)):
        for j in range(i + 1, len(dominan)):
            rasio = rasio_kontras(dominan[i][0], dominan[j][0])
            pasangan.append((rasio, i + 1, j + 1))
    pasangan.sort(reverse=True)

    print()
    print(" Pasangan teks-latar (dari kontras tertinggi):")
    layak = 0
    for rasio, a, b in pasangan[: args.tampil]:
        status = "LULUS AA" if rasio >= 4.5 else ("hanya teks besar" if rasio >= 3 else "GAGAL")
        print(f"   warna {a} - warna {b}   {rasio:5.2f} : 1   {status}")
    layak = sum(1 for r, _, _ in pasangan if r >= 4.5)
    print()
    print(f" {layak} dari {len(pasangan)} pasangan memenuhi syarat teks biasa (4,5 : 1).")
    if layak == 0:
        print(" Desain ini kekurangan pasangan yang cukup kontras untuk teks.")

    # Pratinjau abu-abu: apakah desain masih terbaca tanpa warna?
    nama, _ = os.path.splitext(args.gambar)
    path_abu = nama + "_abu.png"
    gambar.convert("L").save(path_abu)
    print(f" Pratinjau abu-abu disimpan: {path_abu}")
    print("   (jika teks hampir menyatu dengan latar di gambar abu-abu,")
    print("    keterbacaannya bergantung pada warna saja, dan itu berisiko)")
    print("=" * 60)


# ----------------------------------------------------------------------
# Antarmuka baris perintah
# ----------------------------------------------------------------------
def buat_parser():
    parser = argparse.ArgumentParser(prog="cekkontras",
                                     description="CekKontras - periksa keterbacaan pasangan warna.")
    sub = parser.add_subparsers(dest="perintah", required=True)

    c = sub.add_parser("cek", help="periksa satu pasang warna")
    c.add_argument("teks", help="warna teks, mis. \"#777777\" (pakai tanda kutip)")
    c.add_argument("latar", help="warna latar, mis. \"#FFFFFF\"")
    c.add_argument("--besar", action="store_true",
                   help="teks besar (>= 18 pt atau 14 pt tebal): syarat lebih longgar")
    c.set_defaults(fungsi=jalankan_cek)

    p = sub.add_parser("palet", help="ambil warna dominan dari gambar")
    p.add_argument("gambar", help="path gambar desain (PNG/JPG/dll)")
    p.add_argument("-n", "--jumlah", type=int, default=5, help="jumlah warna dominan 2-16 (default 5)")
    p.add_argument("--tampil", type=int, default=5, help="berapa pasangan ditampilkan (default 5)")
    p.set_defaults(fungsi=jalankan_palet)
    return parser


def periksa_argumen(args):
    if args.perintah == "palet":
        if not 2 <= args.jumlah <= 16:
            raise ValueError("--jumlah harus antara 2 dan 16.")
        if args.tampil < 1:
            raise ValueError("--tampil harus minimal 1.")


def main():
    args = buat_parser().parse_args()
    try:
        periksa_argumen(args)
        args.fungsi(args)
    except (FileNotFoundError, ValueError) as galat:
        print(f"Galat: {galat}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
