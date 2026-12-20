<?php
// poster.php - unggah poster -> PHP menjalankan editor_poster.py -> tampilkan sebelum/sesudah
require 'koneksi.php';
$judul = 'Koreksi Poster';
$galat = '';
$laporan = '';
$asli = '';
$koreksi = '';

// Pilihan dari form. Hanya nilai yang diizinkan yang dipakai (supaya aman).
$outline = $_POST['outline'] ?? 'auto';
if (!in_array($outline, ['auto', 'ya', 'tidak'])) { $outline = 'auto'; }
$paksa = isset($_POST['paksa']);

if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    $baru_unggah = false;
    if (($_POST['ulang'] ?? '') !== '') {
        // Proses ulang poster yang sudah diunggah. Nama berkas dicek ketat agar aman.
        $nama = $_POST['ulang'];
        if (preg_match('/^poster_\d+\.(jpg|jpeg|png)$/', $nama) && file_exists('uploads/' . $nama)) {
            $asli = $nama;
        } else {
            $galat = 'Berkas tidak ditemukan. Unggah ulang posternya.';
        }
    } else {
        // Poster baru: periksa dulu berkas yang diunggah
        $berkas = $_FILES['gambar'];
        $ekstensi = strtolower(pathinfo($berkas['name'], PATHINFO_EXTENSION));
        if ($berkas['error'] !== UPLOAD_ERR_OK) {
            $galat = 'Unggah gagal. Coba lagi.';
        } elseif (!in_array($ekstensi, ['jpg', 'jpeg', 'png'])) {
            $galat = 'Hanya berkas JPG atau PNG.';
        } elseif ($berkas['size'] > 8 * 1024 * 1024) {
            $galat = 'Ukuran maksimal 8 MB.';
        } else {
            if (!is_dir('uploads')) { mkdir('uploads'); }
            $asli = 'poster_' . time() . '.' . $ekstensi;       // nama baru yang aman
            move_uploaded_file($berkas['tmp_name'], 'uploads/' . $asli);
            $baru_unggah = true;
        }
    }

    if ($asli !== '') {
        // Jalankan Python. escapeshellarg() mengamankan nama berkas di dalam perintah.
        $skrip = __DIR__ . '/python/editor_poster.py';
        $perintah = PYTHON . ' ' . escapeshellarg($skrip) . ' koreksi-gambar '
                  . escapeshellarg(__DIR__ . '/uploads/' . $asli)
                  . ' --outline ' . $outline . ($paksa ? ' --paksa' : '') . ' 2>&1';
        $laporan = shell_exec($perintah);

        // Python menyimpan hasilnya sebagai <nama>_koreksi.png di folder yang sama
        $koreksi = pathinfo($asli, PATHINFO_FILENAME) . '_koreksi.png';
        if (file_exists('uploads/' . $koreksi)) {
            if ($baru_unggah) {
                $st = $db->prepare('INSERT INTO poster (file_asli, file_koreksi) VALUES (?, ?)');
                $st->bind_param('ss', $asli, $koreksi);
                $st->execute();
            }
        } else {
            $galat = 'Poster belum berhasil dikoreksi. Lihat laporan di bawah.';
            $koreksi = '';
        }
    }
}
$tidak_diubah = ($koreksi && strpos($laporan, 'Tidak ada yang diubah') !== false);
$terakhir = $db->query('SELECT * FROM poster ORDER BY id DESC LIMIT 3');

// Kotak pilihan (dipakai di form unggah)
function pilihan($outline, $paksa) { ?>
  <div class="row g-2 mt-1">
    <div class="col-md-6">
      <label class="small fw-semibold">Outline huruf</label>
      <select name="outline" class="form-select">
        <option value="auto" <?= $outline == 'auto' ? 'selected' : '' ?>>Otomatis (hanya bila perlu)</option>
        <option value="ya" <?= $outline == 'ya' ? 'selected' : '' ?>>Selalu pakai outline</option>
        <option value="tidak" <?= $outline == 'tidak' ? 'selected' : '' ?>>Tanpa outline</option>
      </select>
    </div>
    <div class="col-md-6 d-flex align-items-end">
      <div class="form-check">
        <input class="form-check-input" type="checkbox" name="paksa" id="paksa" value="1" <?= $paksa ? 'checked' : '' ?>>
        <label class="form-check-label" for="paksa">Tetap koreksi semua teks walau sudah terbaca</label>
      </div>
    </div>
  </div>
<?php }

// Tombol kecil untuk memproses ulang poster yang sama dengan pilihan lain
function tombol_ulang($asli, $label, $outline, $paksa) {
    echo '<form method="post" class="d-inline">'
       . '<input type="hidden" name="ulang" value="' . $asli . '">'
       . '<input type="hidden" name="outline" value="' . $outline . '">'
       . ($paksa ? '<input type="hidden" name="paksa" value="1">' : '')
       . '<button class="btn btn-outline-primary btn-sm rounded-pill">' . $label . '</button></form> ';
}
require 'header.php';
?>
<h1 class="h3 fw-bold">Koreksi Poster Otomatis</h1>
<p class="text-secondary">Unggah poster. Program mencari teksnya sendiri dan hanya memperbaiki teks yang sulit dibaca.</p>

<div class="kartu mb-3">
  <?php if ($galat): ?><div class="alert alert-danger"><?= htmlspecialchars($galat) ?></div><?php endif; ?>
  <form method="post" enctype="multipart/form-data">
    <div class="row g-2">
      <div class="col-md-9"><input type="file" name="gambar" class="form-control" accept="image/png,image/jpeg" required></div>
      <div class="col-md-3"><button class="btn btn-aksen w-100">Koreksi poster</button></div>
    </div>
    <?php pilihan($outline, $paksa); ?>
  </form>
  <div class="small text-secondary mt-2">Proses bisa memakan waktu beberapa detik.</div>
</div>

<?php if ($tidak_diubah): ?>
  <div class="alert alert-success">Poster ini sudah terbaca dengan baik, jadi warnanya tidak diubah.
    Kalau tetap ingin dikoreksi, tekan tombol "Koreksi semua teks" di kartu Sesudah.</div>
<?php endif; ?>

<?php if ($koreksi): ?>
  <div class="row g-3 mb-3">
    <div class="col-md-6"><div class="kartu text-center">
      <h2 class="h5 fw-bold">Sebelum</h2>
      <img src="uploads/<?= $asli ?>" class="img-fluid rounded-3" alt="Poster asli">
    </div></div>
    <div class="col-md-6"><div class="kartu text-center">
      <h2 class="h5 fw-bold text-primary">Sesudah</h2>
      <img src="uploads/<?= $koreksi ?>?v=<?= time() ?>" class="img-fluid rounded-3" alt="Poster dikoreksi">
      <div class="mt-3">
        <a class="btn btn-aksen" href="uploads/<?= $koreksi ?>" download>Unduh poster</a>
      </div>
      <div class="mt-2">
        <?php
        if ($outline !== 'tidak') { tombol_ulang($asli, 'Tanpa outline', 'tidak', $paksa); }
        else                      { tombol_ulang($asli, 'Outline otomatis', 'auto', $paksa); }
        if ($paksa) { tombol_ulang($asli, 'Hanya teks yang perlu', $outline, false); }
        else        { tombol_ulang($asli, 'Koreksi semua teks', $outline, true); }
        ?>
      </div>
    </div></div>
  </div>
<?php endif; ?>

<?php if ($laporan): ?>
  <details class="kartu mb-3" <?= $galat ? 'open' : '' ?>>
    <summary class="fw-semibold">Laporan koreksi</summary>
    <pre class="small mt-2 mb-0"><?= htmlspecialchars($laporan) ?></pre>
  </details>
<?php endif; ?>

<div class="kartu">
  <div class="fw-semibold mb-2">Poster terakhir</div>
  <?php while ($p = $terakhir->fetch_assoc()): ?>
    <div class="small mb-1"><?= $p['dibuat'] ?> - <a href="uploads/<?= $p['file_koreksi'] ?>" target="_blank">lihat hasil</a></div>
  <?php endwhile; ?>
</div>
<?php require 'footer.php'; ?>