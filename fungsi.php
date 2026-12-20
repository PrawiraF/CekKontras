<?php
// fungsi.php - rumus kontras warna (sama seperti cekkontras.py, ditulis ulang dalam PHP)

// "#FF8800" atau "#F80" -> [255, 136, 0]. Mengembalikan null kalau formatnya salah.
function baca_hex($hex) {
    $hex = ltrim(trim($hex), '#');
    if (strlen($hex) == 3) {
        $hex = $hex[0] . $hex[0] . $hex[1] . $hex[1] . $hex[2] . $hex[2];
    }
    if (!preg_match('/^[0-9a-fA-F]{6}$/', $hex)) {
        return null;
    }
    return [hexdec(substr($hex, 0, 2)), hexdec(substr($hex, 2, 2)), hexdec(substr($hex, 4, 2))];
}

// [255, 136, 0] -> "#FF8800"
function ke_hex($rgb) {
    return sprintf('#%02X%02X%02X', $rgb[0], $rgb[1], $rgb[2]);
}

// Hilangkan koreksi gamma sRGB (nilai 0-255 menjadi cahaya 0-1)
function ke_linear($nilai) {
    $c = $nilai / 255;
    return $c <= 0.04045 ? $c / 12.92 : pow(($c + 0.055) / 1.055, 2.4);
}

// Luminansi relatif WCAG: 0 (hitam) sampai 1 (putih)
function luminansi($rgb) {
    return 0.2126 * ke_linear($rgb[0]) + 0.7152 * ke_linear($rgb[1]) + 0.0722 * ke_linear($rgb[2]);
}

// Rasio kontras WCAG: dari 1 (sama persis) sampai 21 (hitam di atas putih)
function rasio_kontras($a, $b) {
    $la = luminansi($a);
    $lb = luminansi($b);
    return (max($la, $lb) + 0.05) / (min($la, $lb) + 0.05);
}

// Campur warna dengan warna tujuan. $bagian 0 = tetap, 1 = jadi warna tujuan.
function campur($rgb, $tujuan, $bagian) {
    $hasil = [];
    for ($i = 0; $i < 3; $i++) {
        $hasil[] = (int) round($rgb[$i] + ($tujuan[$i] - $rgb[$i]) * $bagian);
    }
    return $hasil;
}

// Cari warna teks baru yang lolos $target dengan perubahan sekecil mungkin:
// coba digelapkan (campur hitam) dan diterangkan (campur putih), ambil yang paling sedikit berubah.
function cari_saran($teks, $latar, $target) {
    $terbaik = null;
    $terbaik_langkah = 101;
    foreach ([[0, 0, 0], [255, 255, 255]] as $tujuan) {
        for ($langkah = 1; $langkah <= 100; $langkah++) {
            $kandidat = campur($teks, $tujuan, $langkah / 100);
            if (rasio_kontras($kandidat, $latar) >= $target) {
                if ($langkah < $terbaik_langkah) {
                    $terbaik = $kandidat;
                    $terbaik_langkah = $langkah;
                }
                break;
            }
        }
    }
    return $terbaik;   // null kalau tidak ada yang lolos
}
