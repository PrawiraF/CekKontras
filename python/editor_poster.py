#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Editor Poster CekKontras - membuat poster dengan warna teks yang sudah dikoreksi otomatis.

Memakai fungsi dari cekkontras.py (rasio WCAG, saran warna berbasis HSV).

Dua cara kerja:
  A. Mode LAYOUT (teks ditambahkan di atas gambar poster, masknya dibuat otomatis)
       python editor_poster.py contoh                  -> buat layout_contoh.json
       python editor_poster.py koreksi layout_contoh.json
  B. Mode GAMBAR (teks sudah menyatu di gambar; Anda tunjuk area teksnya)
       python editor_poster.py koreksi-gambar poster.png --area 40,40,560,100 --area 40,160,560,280
"""

import argparse
import json
import glob
import os
import sys

try:
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont
    from scipy import ndimage as ndi
    from scipy.cluster.vq import kmeans2, vq
except ImportError:
    print("Ada pustaka yang belum terpasang. Jalankan dulu:  pip install -r requirements.txt")
    sys.exit(1)

from cekkontras import (AMBANG, baca_hex, buka_gambar, cari_saran, dari_hsv, ke_hex,
                        ke_hsv, rasio_kontras)

FONT_TEBAL = ["arialbd.ttf", "DejaVuSans-Bold.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
              "/System/Library/Fonts/Helvetica.ttc"]
HITAM, PUTIH = (0, 0, 0), (255, 255, 255)


# ----------------------------------------------------------------------
# Utilitas
# ----------------------------------------------------------------------
EKSTENSI = (".png", ".jpg", ".jpeg", ".webp", ".bmp")
AKHIRAN_HASIL = ("_koreksi", "_mask", "_deteksi", "_peta", "_asli")


def daftar_gambar():
    """Gambar di folder kerja, tanpa berkas hasil buatan program ini."""
    ada = [f for f in sorted(glob.glob("*")) if f.lower().endswith(EKSTENSI)]
    return [f for f in ada if not os.path.splitext(f)[0].endswith(AKHIRAN_HASIL)]


def cari_berkas(nama):
    """Ramah untuk pemula: nama boleh tanpa/salah ekstensi (poster.png padahal poster.jpg),
    dan nama boleh dikosongkan bila di folder hanya ada satu gambar."""
    if not nama:
        kandidat = daftar_gambar()
        if len(kandidat) == 1:
            print(f"Nama gambar tidak diketik; memakai satu-satunya gambar di folder: {kandidat[0]}")
            return kandidat[0]
        raise FileNotFoundError("Sebutkan nama gambarnya. Gambar di folder ini: "
                                + (", ".join(kandidat) if kandidat else "(tidak ada)"))
    if os.path.isfile(nama):
        return nama
    akar = os.path.splitext(nama)[0]
    for ext in EKSTENSI:
        for cobaan in (akar + ext, akar + ext.upper()):
            if os.path.isfile(cobaan):
                print(f"'{nama}' tidak ada, tetapi '{cobaan}' ditemukan; memakai '{cobaan}'.")
                return cobaan
    kandidat = daftar_gambar()
    raise FileNotFoundError(f"Berkas '{nama}' tidak ditemukan. Gambar di folder ini: "
                            + (", ".join(kandidat) if kandidat else "(tidak ada)"))


def muat_font(ukuran):
    for nama in FONT_TEBAL:
        try:
            return ImageFont.truetype(nama, ukuran)
        except OSError:
            continue
    return ImageFont.load_default(ukuran)


def warna_latar(gambar, kotak):
    """Warna latar = warna yang paling banyak muncul di dalam kotak (mode)."""
    potong = gambar.crop(tuple(kotak))
    banyak, warna = max(potong.getcolors(maxcolors=potong.width * potong.height))
    return warna


# ----------------------------------------------------------------------
# Mode A - layout: teks sebagai lapisan dengan mask sendiri
# ----------------------------------------------------------------------
def buat_mask_teks(ukuran_gambar, lap):
    """Mask 'L' (putih = piksel teks) untuk satu lapisan. Ukuran font menyusut otomatis
    sampai teks muat di dalam kotak."""
    x1, y1, x2, y2 = lap["kotak"]
    lebar, tinggi = x2 - x1, y2 - y1
    ukuran = lap.get("ukuran", 40)
    mask = Image.new("L", ukuran_gambar, 0)
    gar = ImageDraw.Draw(mask)
    while True:
        font = muat_font(ukuran)
        kotak_teks = gar.multiline_textbbox((0, 0), lap["teks"], font=font, align="center")
        w, h = kotak_teks[2] - kotak_teks[0], kotak_teks[3] - kotak_teks[1]
        if (w <= lebar and h <= tinggi) or ukuran <= 8:
            break
        ukuran -= 2
    rata = lap.get("rata", "tengah")
    px = x1 if rata == "kiri" else (x2 - w if rata == "kanan" else x1 + (lebar - w) // 2)
    py = y1 + (tinggi - h) // 2
    gar.multiline_text((px - kotak_teks[0], py - kotak_teks[1]), lap["teks"], fill=255,
                       font=font, align={"kiri": "left", "kanan": "right"}.get(rata, "center"))
    return mask


def gambar_poster(layout, warna_teks):
    """Render poster: gambar dasar + semua lapisan teks dengan warna yang diberikan."""
    dasar = buka_gambar(layout["gambar"])
    hasil = dasar.copy()
    gabungan = Image.new("L", dasar.size, 0)
    for lap, warna in zip(layout["lapisan"], warna_teks):
        mask = buat_mask_teks(dasar.size, lap)
        hasil.paste(Image.new("RGB", dasar.size, warna), mask=mask)
        gabungan.paste(255, mask=mask)
    return dasar, hasil, gabungan


def jalankan_koreksi(args):
    with open(args.layout, encoding="utf-8") as f:
        layout = json.load(f)
    target = AMBANG["AAA teks biasa"] if args.aaa else AMBANG["AA teks biasa"]
    dasar = buka_gambar(layout["gambar"])

    asli, baru, laporan = [], [], []
    for lap in layout["lapisan"]:
        teks = baca_hex(lap["warna"])
        latar = warna_latar(dasar, lap["kotak"])
        sebelum = rasio_kontras(teks, latar)
        if lap.get("besar") and not args.aaa:
            ambang = AMBANG["AA teks besar"]
        else:
            ambang = target
        if sebelum >= ambang:
            pilihan, cara = teks, "sudah lolos"
        else:
            pilihan, cara = pilih_warna_baru(teks, latar, ambang)
        sesudah = rasio_kontras(pilihan, latar)
        asli.append(teks)
        baru.append(pilihan)
        laporan.append((lap["teks"].replace("\n", " / "), ke_hex(teks), ke_hex(latar),
                        sebelum, ke_hex(pilihan), sesudah, ambang, cara))
        lap["warna"] = ke_hex(pilihan)

    awal, hasil, mask = gambar_poster({**layout, "lapisan": [dict(l) for l in layout["lapisan"]]}, baru)
    _, sebelum_img, _ = gambar_poster(layout, asli)
    dasar_nama = os.path.splitext(args.layout)[0]
    keluar = args.output or dasar_nama + "_koreksi.png"
    sebelum_img.save(dasar_nama + "_asli.png")
    hasil.save(keluar)
    mask.save(dasar_nama + "_mask.png")
    with open(dasar_nama + "_koreksi.json", "w", encoding="utf-8") as f:
        json.dump(layout, f, indent=2, ensure_ascii=False)
    cetak_laporan(laporan)
    print(f" Poster asli       : {dasar_nama}_asli.png")
    print(f" Poster dikoreksi  : {keluar}")
    print(f" Mask teks         : {dasar_nama}_mask.png")
    print(f" Layout dikoreksi  : {dasar_nama}_koreksi.json")


def cetak_laporan(baris):
    print("=" * 66)
    print(" LAPORAN KOREKSI WARNA TEKS")
    print("=" * 66)
    for teks, w0, latar, r0, w1, r1, ambang, cara in baris:
        print(f" \"{teks[:36]}\"")
        print(f"   latar {latar} | teks {w0} ({r0:.2f}:1) -> {w1} ({r1:.2f}:1)  "
              f"[butuh {ambang:g}] {cara}")
    print("=" * 66)


# ----------------------------------------------------------------------
# Mode B - gambar: teks sudah menyatu di gambar. Teks dicari lewat pengelompokan warna
# (k-means), bukan dengan menebak warna latar dari satu kotak. Tahan terhadap latar bertekstur.
# ----------------------------------------------------------------------
def _gabung_pusat(pusat, batas=14):
    """Gabungkan pusat klaster yang warnanya hampir sama (union-find). Mengembalikan id grup."""
    n = len(pusat)
    induk = list(range(n))

    def cari(i):
        while induk[i] != i:
            induk[i] = induk[induk[i]]
            i = induk[i]
        return i
    for i in range(n):
        for j in range(i + 1, n):
            if np.linalg.norm(pusat[i] - pusat[j]) < batas:
                induk[cari(j)] = cari(i)
    return np.array([cari(i) for i in range(n)])


def _median_berbobot(nilai, bobot):
    """Median yang dibobot luas: huruf besar menentukan tinggi acuan, bukan bintik kecil."""
    urut = np.argsort(nilai)
    kum = np.cumsum(np.asarray(bobot, float)[urut])
    return np.asarray(nilai, float)[urut][np.searchsorted(kum, kum[-1] / 2)]


def _baris_huruf(komp):
    """komp: list (x1,y1,x2,y2,luas). Kelompokkan jadi baris menurut tumpang-tindih vertikal.
    Mengembalikan list baris (masing-masing list indeks komponen)."""
    urut = sorted(range(len(komp)), key=lambda i: (komp[i][1] + komp[i][3]) / 2)
    baris = []
    for i in urut:
        _, y1, _, y2, _ = komp[i]
        for br in baris:
            by1, by2 = br["y"]
            tumpang = min(y2, by2) - max(y1, by1)
            if tumpang > 0.5 * min(y2 - y1, by2 - by1):
                br["idx"].append(i)
                br["y"] = (min(y1, by1), max(y2, by2))
                break
        else:
            baris.append({"idx": [i], "y": (y1, y2)})
    return baris


def cari_teks(potongan, tinggi_min=14, k=10, ketat=False):
    """Cari teks di dalam potongan gambar (array HxWx3 uint8).
    Mengembalikan dict {mask (bool HxW), fg (warna teks), bg (warna latar), jumlah_huruf, baris}
    atau None bila tidak ada teks.
    ketat=True (dipakai untuk pemindaian pita) menuntut baris yang lebih meyakinkan: minimal
    12 huruf dan dasar huruf sejajar 75%, supaya motif dekorasi dan siluet tidak dikira teks."""
    min_huruf, min_sejajar = (12, 0.75) if ketat else (3, 0.6)
    tinggi, lebar, _ = potongan.shape
    data = potongan.reshape(-1, 3).astype(float)
    rng = np.random.default_rng(0)
    contoh = data[rng.choice(len(data), size=min(20000, len(data)), replace=False)]
    pusat, _ = kmeans2(contoh, k, minit="++", seed=rng)
    label = vq(data, pusat)[0].reshape(tinggi, lebar)
    grup = _gabung_pusat(pusat)
    ukuran = {g: int((np.isin(label, np.where(grup == g)[0])).sum()) for g in set(grup)}
    g_bg = max(ukuran, key=lambda g: ukuran[g])
    bg = np.median(data[np.isin(label.ravel(), np.where(grup == g_bg)[0])], axis=0)

    terbaik = None
    for g in ukuran:
        if g == g_bg:
            continue
        anggota = np.where(grup == g)[0]
        if np.linalg.norm(pusat[anggota].mean(axis=0) - bg) < 18:
            continue                                   # terlalu mirip latar
        mask = np.isin(label, anggota)
        lab, n = ndi.label(mask, structure=np.ones((3, 3)))
        if n == 0:
            continue
        indeks = range(1, n + 1)
        luas = ndi.sum(mask, lab, indeks)
        tebal = ndi.maximum(ndi.distance_transform_edt(mask), lab, indeks)
        kotak = ndi.find_objects(lab)
        komp, nomor = [], []
        for i, sl in enumerate(kotak):
            h, w = sl[0].stop - sl[0].start, sl[1].stop - sl[1].start
            # huruf: cukup tinggi, tidak terlalu lebar, padat, dan goresannya tebal
            # (garis tepi ikon yang tipis dan bintik halftone yang kecil tersaring di sini)
            if (tinggi_min <= h <= 0.9 * tinggi and w <= 4 * h and luas[i] >= 40
                    and luas[i] / (w * h) >= 0.12 and 2 * tebal[i] / h >= 0.08):
                komp.append((sl[1].start, sl[0].start, sl[1].stop, sl[0].stop, luas[i]))
                nomor.append(i + 1)
        if len(komp) < 3:
            continue
        baris_ok, skor = [], 0
        for br in _baris_huruf(komp):
            tinggi_br = _median_berbobot([komp[i][3] - komp[i][1] for i in br["idx"]],
                                         [komp[i][4] for i in br["idx"]])
            sah = [i for i in br["idx"] if 0.5 * tinggi_br <= komp[i][3] - komp[i][1] <= 1.7 * tinggi_br]
            urut_x = sorted(sah, key=lambda i: komp[i][0])
            # Satu baris teks = rantai huruf yang rapat. Bila ada celah > 1,6x tinggi huruf, rantai
            # terputus; ambil rantai terpanjang (luas terbesar). Ini membuang konfeti, bintang, dan
            # bintik dekorasi yang kebetulan sebaris dengan teks tetapi berjauhan.
            rantai, kini = [], [urut_x[0]] if urut_x else []
            for a_, b_ in zip(urut_x, urut_x[1:]):
                if komp[b_][0] - komp[a_][2] > 1.6 * tinggi_br:
                    rantai.append(kini)
                    kini = []
                kini.append(b_)
            if kini:
                rantai.append(kini)
            urut_x = max(rantai, key=lambda r: sum(komp[i][4] for i in r)) if rantai else []
            # huruf paling kiri/kanan yang dasarnya jauh menyimpang (> 0,3 tinggi huruf; ekor g/p/y
            # hanya sekitar 0,2) juga bukan huruf, melainkan hiasan yang menempel di ujung baris
            if len(urut_x) >= 4:
                garis = np.median([komp[i][3] for i in urut_x])
                while len(urut_x) > 3 and abs(komp[urut_x[0]][3] - garis) > 0.3 * tinggi_br:
                    urut_x.pop(0)
                while len(urut_x) > 3 and abs(komp[urut_x[-1]][3] - garis) > 0.3 * tinggi_br:
                    urut_x.pop()
            sah = urut_x
            # baris teks punya lebar huruf yang bervariasi; kisi titik/pola dekorasi seragam
            lebar_huruf = np.array([komp[i][2] - komp[i][0] for i in sah], float)
            # huruf dalam satu baris rapat; bintang/ikon yang tersebar punya celah besar
            celah = [komp[b][0] - komp[a][2] for a, b in zip(urut_x, urut_x[1:])]
            rapat = len(celah) > 0 and np.mean([c <= 1.2 * tinggi_br for c in celah]) >= 0.7
            # huruf dalam satu baris berdiri di garis dasar yang sama; kepala penonton atau motif
            # dekorasi tidak (huruf ber-ekor seperti g/p/y/j boleh menyimpang, makanya tidak perlu 100%)
            dasar = np.array([komp[i][3] for i in sah], float)
            sejajar = len(sah) > 0 and np.mean(np.abs(dasar - np.median(dasar)) <= 0.08 * tinggi_br) >= min_sejajar
            if len(sah) >= min_huruf and rapat and sejajar and lebar_huruf.std() / lebar_huruf.mean() >= 0.12:
                baris_ok.append((sah, br["y"], tinggi_br))
                skor += sum(komp[i][4] for i in sah)
        # satu-dua "huruf" saja (mis. kepala penonton) bukan teks: butuh minimal 8 huruf seluruhnya
        if sum(len(b[0]) for b in baris_ok) < 8:
            continue
        if skor > 0 and (terbaik is None or skor > terbaik[0]):
            terbaik = (skor, mask, lab, nomor, komp, baris_ok)
    if terbaik is None:
        return None

    skor, mask, lab, nomor, komp, baris_ok = terbaik
    simpan = np.zeros(mask.shape, bool)
    pita = []
    for sah, (y1, y2), th in baris_ok:
        x_min = min(komp[i][0] for i in sah)
        x_max = max(komp[i][2] for i in sah)
        pita.append((x_min, y1, x_max, y2))
        for i in sah:
            simpan |= lab == nomor[i]
    # komponen kecil (titik huruf i/j, tanda baca) yang berada di dalam pita baris
    semua = ndi.find_objects(lab)
    for i, sl in enumerate(semua, start=1):
        cx, cy = (sl[1].start + sl[1].stop) / 2, (sl[0].start + sl[0].stop) / 2
        if any(x1 <= cx <= x2 and y1 - 0.1 * (y2 - y1) <= cy <= y2 + 0.1 * (y2 - y1)
               for x1, y1, x2, y2 in pita):
            h, w = sl[0].stop - sl[0].start, sl[1].stop - sl[1].start
            if h <= 1.7 * max(th for _, _, th in baris_ok) and w <= 4 * max(h, 4):
                simpan |= lab == i
    inti = ndi.binary_erosion(simpan, structure=np.ones((3, 3)))
    fg = np.median(data[(inti if inti.sum() > 30 else simpan).ravel()], axis=0)
    return {"mask": simpan, "fg": fg, "bg": bg, "tinggi_huruf": float(np.median([b[2] for b in baris_ok])),
            "skor": skor, "jumlah_huruf": sum(len(b[0]) for b in baris_ok), "baris": len(baris_ok),
            "pita": pita}


def _geser_kecerahan(h, s, acuan, latar, minimal):
    """Coba semua kecerahan (V) untuk corak h dan kejenuhan s. Dari yang lolos (rasio >= minimal),
    ambil yang warnanya paling dekat dengan 'acuan'. Mengembalikan warna atau None."""
    terbaik = None
    for w in np.arange(0, 1.0001, 0.01):
        c = dari_hsv(h, s, round(float(w), 2))
        if rasio_kontras(c, latar) >= minimal:
            jarak = sum((a - b) ** 2 for a, b in zip(c, acuan))
            if terbaik is None or jarak < terbaik[0]:
                terbaik = (jarak, c)
    return None if terbaik is None else terbaik[1]


def ambil_palet(arr, jumlah=8):
    """Warna-warna pokok poster: 'gelap' dan 'terang' (di antara warna yang cukup luas).
    Dipakai agar warna teks baru terasa satu keluarga dengan poster, bukan abu-abu polos."""
    kecil = arr[::8, ::8].reshape(-1, 3).astype(float)
    rng = np.random.default_rng(0)
    pusat, label = kmeans2(kecil, jumlah, minit="++", seed=rng)
    banyak = np.bincount(label, minlength=jumlah)
    ada = banyak > 0
    pusat, banyak = pusat[ada], banyak[ada]
    luas = banyak >= 0.03 * banyak.sum()              # abaikan warna yang hanya bintik
    pusat, lum = pusat[luas], luminansi_array(pusat[luas])
    gelap = tuple(int(round(x)) for x in pusat[np.argmin(lum)])
    terang = tuple(int(round(x)) for x in pusat[np.argmax(lum)])
    return {"gelap": gelap, "terang": terang}


def pilih_warna_baru(teks, latar, target, palet=None):
    """Cari warna teks baru yang lolos kontras DAN enak dipandang.
    1) Teks berwarna (kejenuhan >= 0,15): corak dipertahankan, hanya kecerahan diubah.
       Dicoba dengan bantalan 15% di atas target dulu (agar tidak 'mepet' dan aman terhadap
       latar yang tidak rata), lalu persis target.
    2) Teks netral (putih/abu-abu): jangan jadi abu-abu kusam. Pakai warna GELAP atau TERANG dari
       palet poster itu sendiri (mis. navy poster), dengan bantalan 50% bila bisa.
    3) Bila semua gagal: hitam atau putih yang terbaik."""
    h, s, v = ke_hsv(teks)
    if s >= 0.15 or palet is None:
        for pengali in (1.15, 1.0):
            c = _geser_kecerahan(h, s, teks, latar, target * pengali)
            if c:
                return c, "corak dipertahankan"
    if palet is not None:
        hasil = []
        for nama in ("gelap", "terang"):
            jangkar = palet[nama]
            hh, ss, _ = ke_hsv(jangkar)
            for pengali in (1.5, 1.15, 1.0):
                c = _geser_kecerahan(hh, ss, jangkar, latar, target * pengali)
                if c:
                    # urutan prioritas: bantalan terbesar dulu, lalu yang paling sedikit menyimpang
                    # dari warna palet aslinya
                    hasil.append((pengali, -sum((a - b) ** 2 for a, b in zip(c, jangkar)), c, nama))
                    break
        if hasil:
            _, _, c, nama = max(hasil)
            return c, f"warna {nama} dari palet poster"
    terbaik = max((HITAM, PUTIH), key=lambda c: rasio_kontras(c, latar))
    return terbaik, "pakai hitam/putih"


def luminansi_array(rgb):
    """Luminansi relatif WCAG untuk array (..., 3) uint8/float 0-255."""
    c = np.asarray(rgb, float) / 255
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * c[..., 0] + 0.7152 * c[..., 1] + 0.0722 * c[..., 2]


BATAS_OUTLINE = 0.03      # bila >3% latar di sekitar huruf berkontras < 3:1, beri outline


def rencana_outline(px, alpha, warna_teks, tinggi_huruf, mode, batas=BATAS_OUTLINE):
    """Tentukan perlu/tidaknya outline. Outline berwarna hitam atau putih (yang paling kontras
    dengan warna teks), tebalnya sebanding dengan tinggi huruf.
    Mengembalikan (d, warna, tebal, persen_rendah) atau None."""
    if mode == "tidak":
        return None
    tebal = int(np.clip(round(0.045 * tinggi_huruf), 2, 14))
    jarak = ndi.distance_transform_edt(alpha <= 0.5)        # jarak ke piksel teks terdekat
    cincin = (jarak > 1.5) & (jarak <= tebal + 6)
    if cincin.sum() < 50:
        return None
    lt = luminansi_array(warna_teks)
    lp = luminansi_array(px[cincin])
    rasio = (np.maximum(lp, lt) + 0.05) / (np.minimum(lp, lt) + 0.05)
    rendah = float((rasio < 3.0).mean())
    if mode == "auto" and rendah < batas:
        return None
    warna = max((HITAM, PUTIH), key=lambda c: rasio_kontras(c, tuple(warna_teks)))
    d = np.clip(tebal + 0.5 - jarak, 0, 1)
    d[jarak == 0] = 1.0
    return d, warna, tebal, rendah


def analisis_area(arr, kotak, target, tinggi_min=14, outline="auto", paksa=False, palet=None, ketat=False):
    """Cari teks di dalam kotak TANPA mengubah gambar. Mengembalikan dict laporan
    (termasuk alpha dan warna baru), atau None bila tidak ada teks."""
    x1, y1, x2, y2 = kotak
    potongan = arr[y1:y2, x1:x2]
    hasil = cari_teks(potongan, tinggi_min, ketat=ketat)
    if hasil is None:
        return None
    fg = tuple(int(round(c)) for c in hasil["fg"])
    px = potongan.astype(float)
    # tutup celah sempit di dalam huruf (mis. coretan kuas yang menimpa huruf) agar warna merata
    padat = ndi.binary_closing(np.pad(hasil["mask"], 6), structure=np.ones((3, 3)), iterations=4)[6:-6, 6:-6]
    # Latar yang dibandingkan = warna di SEKITAR huruf (cincin tipis di luar huruf), bukan warna
    # dominan seluruh kotak. Teks putih di dalam kotak biru tua harus dibandingkan dengan biru tua,
    # walau kotak itu berada di poster berlatar biru muda.
    jarak = ndi.distance_transform_edt(~padat)
    cincin = (jarak > 2) & (jarak <= 12)
    pusat_bg = np.median(px[cincin], axis=0) if cincin.sum() >= 200 else hasil["bg"]
    bg = tuple(int(round(c)) for c in pusat_bg)
    sebelum = rasio_kontras(fg, bg)
    if ketat and sebelum < 1.5:
        return None          # di luar panel, "teks" yang nyaris tak terlihat hampir pasti motif/coretan
    lap = {"kotak": kotak, "fg": fg, "bg": bg, "sebelum": sebelum, "target": target,
           "skor": hasil["skor"], "huruf": hasil["jumlah_huruf"], "baris": len(hasil["pita"]),
           "pita": [(a + x1, b + y1, c + x1, d + y1) for a, b, c, d in hasil["pita"]]}
    vektor = np.array(fg, float) - np.array(bg, float)
    alpha = np.clip(((px - np.array(bg, float)) @ vektor) / max(float(vektor @ vektor), 1.0), 0, 1)
    wilayah = ndi.binary_dilation(padat, structure=np.ones((3, 3)), iterations=2)
    alpha = np.where(wilayah, alpha, 0.0)
    alpha[ndi.binary_erosion(padat, structure=np.ones((3, 3)))] = 1.0
    lap["alpha"] = alpha
    # Keputusan: teks yang sudah terbaca TIDAK diubah, kecuali pengguna memilih --paksa.
    if sebelum >= target and not paksa:
        lap.update(baru=fg, sesudah=sebelum, cara="sudah lolos")
    elif sebelum >= target:
        baru = max((HITAM, PUTIH), key=lambda c: rasio_kontras(c, bg))
        if np.linalg.norm(np.array(baru, float) - np.array(fg, float)) < 12:
            lap.update(baru=fg, sesudah=sebelum, cara="sudah lolos")
        else:
            lap.update(baru=baru, sesudah=rasio_kontras(baru, bg), cara="dipaksa ke hitam/putih")
    else:
        baru, cara = pilih_warna_baru(fg, bg, target, palet)
        lap.update(baru=baru, sesudah=rasio_kontras(baru, bg), cara=cara)
    # Teks yang tidak diubah baru diberi outline bila latar sekitarnya sangat ramai (>=15%)
    batas = BATAS_OUTLINE if lap["cara"] != "sudah lolos" else 0.15
    rencana = rencana_outline(px, alpha, lap["baru"], hasil["tinggi_huruf"], outline, batas)
    lap["outline"] = rencana
    return lap


def terapkan_koreksi(arr, lap):
    """Ganti warna teks pada arr (di tempat) sambil mempertahankan tekstur dan tepi halus,
    lalu (bila direncanakan) gambar outline di bawah huruf."""
    x1, y1, x2, y2 = lap["kotak"]
    wilayah = arr[y1:y2, x1:x2].astype(float)
    alpha = lap["alpha"]
    if lap["cara"] != "sudah lolos":
        geser = np.array(lap["baru"], float) - np.array(lap["fg"], float)
        wilayah = wilayah + alpha[..., None] * geser
    if lap.get("outline"):
        d, warna, _, _ = lap["outline"]
        w = (d * (1 - alpha))[..., None]
        wilayah = wilayah * (1 - w) + np.array(warna, float) * w
    arr[y1:y2, x1:x2] = np.clip(wilayah, 0, 255).round().astype(np.uint8)


def _tumpang(a, b):
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    return ix * iy / max(1, min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1])))


def baca_area(teks, lebar, tinggi):
    """'x1,y1,x2,y2' dalam piksel, atau dengan akhiran % (mis. '5%,6%,95%,45%')."""
    bagian = [b.strip() for b in teks.split(",")]
    if len(bagian) != 4:
        raise ValueError(f"Format --area salah: '{teks}'. Contoh: 130,150,1670,1080 atau 7%,6%,93%,45%")
    nilai = []
    for i, b in enumerate(bagian):
        total = lebar if i % 2 == 0 else tinggi
        try:
            nilai.append(round(float(b[:-1]) / 100 * total) if b.endswith("%") else int(float(b)))
        except ValueError:
            raise ValueError(f"Angka --area salah: '{b}'")
    x1, y1, x2, y2 = nilai
    x1, y1, x2, y2 = max(0, x1), max(0, y1), min(lebar, x2), min(tinggi, y2)
    if x2 - x1 < 20 or y2 - y1 < 20:
        raise ValueError(f"Area '{teks}' di luar gambar atau terlalu kecil "
                         f"(ukuran gambar {lebar} x {tinggi} piksel).")
    return [x1, y1, x2, y2]


def cari_panel(gambar):
    """Cari kandidat panel teks otomatis: bidang besar berwarna hampir seragam yang bentuknya
    mendekati persegi panjang. Hanya kandidat; kebenarannya diuji oleh cari_teks()."""
    lebar, tinggi = gambar.size
    s = 4
    kecil = np.asarray(gambar.resize((lebar // s, tinggi // s), Image.Resampling.BOX)).astype(int)
    q = kecil // 24
    kunci = q[..., 0] * 10000 + q[..., 1] * 100 + q[..., 2]
    nilai, banyak = np.unique(kunci, return_counts=True)
    hasil = []
    for k in nilai[np.argsort(-banyak)][:60]:
        m = ndi.binary_closing(kunci == k, structure=np.ones((5, 5)))
        m = ndi.binary_opening(m, structure=np.ones((9, 9)))
        lab, _ = ndi.label(m)
        for i, sl in enumerate(ndi.find_objects(lab), start=1):
            h, w = (sl[0].stop - sl[0].start) * s, (sl[1].stop - sl[1].start) * s
            if w >= 0.3 * lebar and h >= 0.04 * tinggi:
                isi = (lab[sl] == i).sum() * s * s / (w * h)
                if isi >= 0.35:
                    hasil.append([sl[1].start * s, sl[0].start * s,
                                  min(lebar, sl[1].stop * s), min(tinggi, sl[0].stop * s)])
    hasil.sort(key=lambda b: -(b[2] - b[0]) * (b[3] - b[1]))
    return hasil


def pita_pindai(lebar, tinggi):
    """Kotak berupa pita horizontal selebar gambar yang saling bertumpuk setengah. Dipakai untuk
    mencari teks yang tidak berada di dalam panel seragam (mis. teks langsung di atas latar cat air).
    Tinggi pita kira-kira satu baris teks, sehingga tiap pita biasanya hanya berisi satu warna teks."""
    t = max(120, int(0.055 * tinggi))
    return [[0, y, lebar, min(tinggi, y + t)] for y in range(0, tinggi - t // 2, t // 2)]


def _tertutup(kecil, besar, minimal=0.7):
    ix = max(0, min(kecil[2], besar[2]) - max(kecil[0], besar[0]))
    iy = max(0, min(kecil[3], besar[3]) - max(kecil[1], besar[1]))
    return ix * iy >= minimal * (kecil[2] - kecil[0]) * (kecil[3] - kecil[1])


def jalankan_koreksi_gambar(args):
    args.gambar = cari_berkas(args.gambar)
    gambar = buka_gambar(args.gambar)
    lebar, tinggi = gambar.size
    target = AMBANG["AAA teks biasa"] if args.aaa else AMBANG["AA teks biasa"]
    arr = np.asarray(gambar).copy()
    palet = ambil_palet(arr)
    print(f"Gambar: {args.gambar}  ({lebar} x {tinggi} piksel)")
    print(f"Palet poster: gelap {ke_hex(palet['gelap'])}, terang {ke_hex(palet['terang'])}")

    if args.area:
        kandidat = [(baca_area(a, lebar, tinggi), False) for a in args.area]
        print(f"Mode manual: {len(kandidat)} area.")
    else:
        kandidat = ([(k, False) for k in cari_panel(gambar)]
                    + [(k, True) for k in pita_pindai(lebar, tinggi)])
        print(f"Mode otomatis: {len(kandidat)} kandidat (panel + pita pindai) diperiksa.")

    # Tahap 1: deteksi di semua kandidat (gambar belum diubah)
    temuan = []
    for kotak, ketat in kandidat:
        lap = analisis_area(arr, kotak, target, max(14, int(0.008 * tinggi)), args.outline, args.paksa,
                            palet, ketat)
        if lap is None:
            if args.area:
                print(f" - kotak {kotak}: tidak ada teks (dilewati).")
        else:
            temuan.append(lap)
    if not temuan and not args.area:
        print(" Panel teks tidak ditemukan; mencoba memindai seluruh gambar...")
        lap = analisis_area(arr, [0, 0, lebar, tinggi], target, max(14, int(0.008 * tinggi)), args.outline, args.paksa, palet)
        if lap is not None:
            temuan.append(lap)
    # Tahap 2: bila dua kandidat menemukan baris teks yang sama, pakai yang buktinya lebih kuat
    hasil = []
    for lap in sorted(temuan, key=lambda l: -l["skor"]):
        if any(_tumpang(p, q) > 0.5 for p in lap["pita"] for r in hasil for q in r["pita"]):
            continue
        hasil.append(lap)
    hasil.sort(key=lambda l: (l["pita"][0][1], l["pita"][0][0]))
    for lap in hasil:
        terapkan_koreksi(arr, lap)

    nama = os.path.splitext(args.gambar)[0]
    keluar = args.output or nama + "_koreksi.png"
    Image.fromarray(arr).save(keluar)

    mask = np.zeros((tinggi, lebar), np.uint8)
    deteksi = gambar.copy()
    gar = ImageDraw.Draw(deteksi)
    for lap in hasil:
        x1, y1, x2, y2 = lap["kotak"]
        gabung = lap["alpha"]
        if lap["outline"]:
            gabung = np.maximum(gabung, lap["outline"][0])
        mask[y1:y2, x1:x2] = np.maximum(mask[y1:y2, x1:x2], (gabung * 255).astype(np.uint8))
        gar.rectangle(lap["kotak"], outline=(255, 0, 0), width=5)
        for pita in lap["pita"]:
            gar.rectangle(pita, outline=(0, 255, 0), width=4)
    Image.fromarray(mask).save(nama + "_mask.png")
    deteksi.save(nama + "_deteksi.png")

    cetak_laporan_gambar(hasil)
    if hasil and not any(l["cara"] != "sudah lolos" or l["outline"] for l in hasil):
        print(" Semua teks sudah terbaca dengan baik. Tidak ada yang diubah.")
        print(" Ingin tetap dikoreksi? tambahkan  --paksa")
    if not hasil:
        print(" Tidak ada teks yang ditemukan. Jalankan 'peta' untuk melihat koordinat gambar,")
        print(" lalu beri --area yang melingkupi panel teks (boleh dalam persen).")
        return
    print(f" Poster dikoreksi  : {keluar}")
    print(f" Mask teks         : {nama}_mask.png")
    print(f" Pratinjau deteksi : {nama}_deteksi.png (merah = panel, hijau = baris teks)")
    if any(l["outline"] for l in hasil):
        print(" Ingin hasil tanpa outline? tambahkan  --outline tidak")


def cetak_laporan_gambar(hasil):
    print("=" * 66)
    print(" LAPORAN KOREKSI WARNA TEKS")
    print("=" * 66)
    for n, lap in enumerate(hasil, start=1):
        print(f" Teks {n}  area {lap['kotak']}  ({lap['baris']} baris, ~{lap['huruf']} huruf)")
        print(f"   latar {ke_hex(lap['bg'])} | teks {ke_hex(lap['fg'])} ({lap['sebelum']:.2f}:1) -> "
              f"{ke_hex(lap['baru'])} ({lap['sesudah']:.2f}:1)  [butuh {lap['target']:g}] "
              f"{'sudah terbaca, tidak diubah' if lap['cara'] == 'sudah lolos' else lap['cara']}")
        if lap["outline"]:
            _, warna, tebal, rendah = lap["outline"]
            nama_w = "putih" if warna == PUTIH else "hitam"
            print(f"   outline {nama_w} {tebal} px  ({rendah * 100:.0f}% latar di sekitar huruf berkontras rendah)")
        else:
            print("   tanpa outline (latar di sekitar huruf sudah bersih)")
    print("=" * 66)


def jalankan_peta(args):
    """Gambar garis kisi berlabel koordinat piksel agar mudah menentukan --area."""
    args.gambar = cari_berkas(args.gambar)
    gambar = buka_gambar(args.gambar)
    lebar, tinggi = gambar.size
    gar = ImageDraw.Draw(gambar)
    font = muat_font(max(14, lebar // 60))
    for x in range(0, lebar, args.langkah):
        gar.line([x, 0, x, tinggi], fill=(255, 0, 0), width=2)
        gar.text((x + 4, 4), str(x), fill=(255, 255, 0), font=font, stroke_width=2, stroke_fill=(0, 0, 0))
    for y in range(0, tinggi, args.langkah):
        gar.line([0, y, lebar, y], fill=(0, 200, 255), width=2)
        gar.text((4, y + 4), str(y), fill=(255, 255, 0), font=font, stroke_width=2, stroke_fill=(0, 0, 0))
    keluar = os.path.splitext(args.gambar)[0] + "_peta.png"
    gambar.save(keluar)
    print(f"Gambar {lebar} x {tinggi} piksel. Peta koordinat: {keluar}")


# ----------------------------------------------------------------------
# Contoh layout
# ----------------------------------------------------------------------
def jalankan_contoh(args):
    layout = {
        "gambar": args.gambar,
        "lapisan": [
            {"teks": "SEMINAR DESAIN DIGITAL", "kotak": [40, 40, 560, 100],
             "warna": "#C8C8C8", "ukuran": 44},
            {"teks": "Sabtu, 14 November 2026\nAula Gedung B, Pukul 09.00", "kotak": [40, 165, 560, 275],
             "warna": "#FFFFFF", "ukuran": 34},
            {"teks": "Daftar: bit.ly/seminar-desain", "kotak": [40, 325, 560, 375],
             "warna": "#0F2A47", "ukuran": 30},
        ],
    }
    with open(args.keluar, "w", encoding="utf-8") as f:
        json.dump(layout, f, indent=2, ensure_ascii=False)
    print(f"Layout contoh dibuat: {args.keluar} (edit teks, kotak, warna sesuka Anda)")


def main():
    p = argparse.ArgumentParser(prog="editor_poster", description="Editor poster dengan koreksi kontras otomatis.")
    sub = p.add_subparsers(dest="perintah", required=True)

    k = sub.add_parser("koreksi", help="render poster dari layout JSON dan koreksi warna teksnya")
    k.add_argument("layout")
    k.add_argument("-o", "--output")
    k.add_argument("--aaa", action="store_true", help="target 7:1 (lebih ketat)")
    k.set_defaults(fungsi=jalankan_koreksi)

    g = sub.add_parser("koreksi-gambar", help="koreksi teks yang sudah menyatu di gambar")
    g.add_argument("gambar", nargs="?", help="nama gambar (boleh dikosongkan bila hanya ada satu gambar di folder)")
    g.add_argument("--outline", choices=["auto", "ya", "tidak"], default="auto",
                   help="outline hitam/putih di sekeliling huruf: auto (default), ya, atau tidak")
    g.add_argument("--area", action="append",
                   help="x1,y1,x2,y2 dalam piksel atau persen (boleh diulang). Kosongkan = otomatis")
    g.add_argument("-o", "--output")
    g.add_argument("--aaa", action="store_true")
    g.add_argument("--paksa", action="store_true",
                   help="tetap koreksi semua teks, walau sudah terbaca (jadi hitam/putih paling kontras)")
    g.set_defaults(fungsi=jalankan_koreksi_gambar)

    m = sub.add_parser("peta", help="buat gambar kisi koordinat untuk menentukan --area")
    m.add_argument("gambar", nargs="?")
    m.add_argument("--langkah", type=int, default=200, help="jarak garis kisi (piksel)")
    m.set_defaults(fungsi=jalankan_peta)

    c = sub.add_parser("contoh", help="buat layout_contoh.json")
    c.add_argument("--gambar", default="poster_contoh.png")
    c.add_argument("--keluar", default="layout_contoh.json")
    c.set_defaults(fungsi=jalankan_contoh)

    args = p.parse_args()
    try:
        args.fungsi(args)
    except (FileNotFoundError, ValueError, KeyError, json.JSONDecodeError) as galat:
        print(f"Galat: {galat}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()