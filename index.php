<?php
// index.php - halaman Cek Kontras: form -> hitung -> tampilkan hasil -> simpan ke MySQL
require 'koneksi.php';
require 'fungsi.php';
$judul = 'Cek Kontras';

// Ambil warna dari form (POST), dari tautan saran (GET), atau pakai nilai awal
$teks  = $_POST['teks']  ?? $_GET['teks']  ?? '#777777';
$latar = $_POST['latar'] ?? $_GET['latar'] ?? '#FFFFFF';
$sudah_kirim = ($_SERVER['REQUEST_METHOD'] === 'POST' || isset($_GET['teks']));

$galat = '';
$rasio = null;
if ($sudah_kirim) {
    $rgb_teks  = baca_hex($teks);
    $rgb_latar = baca_hex($latar);
    if ($rgb_teks === null || $rgb_latar === null) {
        $galat = 'Format warna salah. Contoh yang benar: #FF8800';
    } else {
        $teks  = ke_hex($rgb_teks);      // rapikan jadi #RRGGBB huruf besar
        $latar = ke_hex($rgb_latar);
        $rasio = rasio_kontras($rgb_teks, $rgb_latar);
        $saran = ($rasio < 4.5) ? cari_saran($rgb_teks, $rgb_latar, 4.5) : null;

        // Simpan ke database hanya saat form dikirim (bukan saat klik tautan saran)
        if ($_SERVER['REQUEST_METHOD'] === 'POST') {
            $lulus = ($rasio >= 4.5) ? 1 : 0;
            $r = round($rasio, 2);
            $st = $db->prepare('INSERT INTO riwayat (warna_teks, warna_latar, rasio, lulus_aa) VALUES (?, ?, ?, ?)');
            $st->bind_param('ssdi', $teks, $latar, $r, $lulus);   // s = teks, d = desimal, i = bilangan bulat
            $st->execute();
        }
    }
}

// Standar WCAG: nama => rasio minimal
$aturan = ['AA teks biasa' => 4.5, 'AA teks besar' => 3, 'AAA teks biasa' => 7, 'AAA teks besar' => 4.5];
$riwayat = $db->query('SELECT * FROM riwayat ORDER BY id DESC LIMIT 5');

require 'header.php';
?>
<h1 class="h3 fw-bold">Cek Kontras Warna</h1>
<p class="text-secondary">Ubah "kelihatannya cukup jelas" menjadi angka yang bisa diukur.</p>

<div class="row g-3">
  <!-- Kolom kiri: form -->
  <div class="col-lg-5">
    <div class="kartu">
      <?php if ($galat): ?><div class="alert alert-danger"><?= $galat ?></div><?php endif; ?>
      <form method="post">
        <label class="fw-semibold mb-1">Warna teks</label>
        <div class="input-group mb-3">
          <input type="color" id="pilihTeks" class="form-control form-control-color" value="<?= htmlspecialchars($teks) ?>">
          <input type="text" id="hexTeks" name="teks" class="form-control" value="<?= htmlspecialchars($teks) ?>">
        </div>
        <label class="fw-semibold mb-1">Warna latar</label>
        <div class="input-group mb-3">
          <input type="color" id="pilihLatar" class="form-control form-control-color" value="<?= htmlspecialchars($latar) ?>">
          <input type="text" id="hexLatar" name="latar" class="form-control" value="<?= htmlspecialchars($latar) ?>">
        </div>
        <button class="btn btn-aksen w-100">Periksa kontras</button>
      </form>
    </div>

    <div class="kartu mt-3">
      <div class="fw-semibold mb-2">Riwayat terakhir</div>
      <?php while ($r = $riwayat->fetch_assoc()): ?>
        <a class="d-flex align-items-center gap-2 mb-2 text-decoration-none text-dark"
           href="index.php?teks=<?= urlencode($r['warna_teks']) ?>&latar=<?= urlencode($r['warna_latar']) ?>">
          <span class="kotak-warna" style="background:<?= $r['warna_teks'] ?>; width:28px; height:28px"></span>
          <span class="kotak-warna" style="background:<?= $r['warna_latar'] ?>; width:28px; height:28px"></span>
          <span class="flex-grow-1 small"><?= $r['warna_teks'] ?> di atas <?= $r['warna_latar'] ?></span>
          <span class="badge rounded-pill <?= $r['lulus_aa'] ? 'text-bg-success' : 'text-bg-danger' ?>"><?= $r['rasio'] ?>:1</span>
        </a>
      <?php endwhile; ?>
    </div>
  </div>

  <!-- Kolom kanan: hasil -->
  <div class="col-lg-7">
    <?php if ($rasio !== null): ?>
      <div class="kartu">
        <div class="contoh mb-3" style="background:<?= $latar ?>; color:<?= $teks ?>">
          <div class="fs-3 fw-bold">Seminar Desain Digital</div>
          <div>Sabtu, 14 November 2026 - Aula Gedung B</div>
        </div>
        <div class="text-secondary small">Rasio kontras</div>
        <div class="rasio mb-3"><?= number_format($rasio, 2) ?> : 1</div>

        <?php foreach ($aturan as $nama => $batas): ?>
          <div class="d-flex justify-content-between border-top py-2">
            <span><?= $nama ?> <span class="text-secondary small">(min <?= $batas ?>)</span></span>
            <span class="badge rounded-pill <?= $rasio >= $batas ? 'text-bg-success' : 'text-bg-danger' ?>">
              <?= $rasio >= $batas ? 'Lulus' : 'Gagal' ?>
            </span>
          </div>
        <?php endforeach; ?>

        <?php if ($rasio < 4.5): ?>
          <div class="border-top pt-3 mt-1">
            <div class="fw-semibold mb-2">Saran perbaikan</div>
            <?php if ($saran): ?>
              <div class="d-flex align-items-center gap-3">
                <span class="kotak-warna" style="background:<?= ke_hex($saran) ?>"></span>
                <div class="flex-grow-1">
                  Ganti warna teks menjadi <b><?= ke_hex($saran) ?></b><br>
                  <span class="small text-secondary">rasio <?= number_format(rasio_kontras($saran, $rgb_latar), 2) ?> : 1</span>
                </div>
                <a class="btn btn-aksen btn-sm" href="index.php?teks=<?= urlencode(ke_hex($saran)) ?>&latar=<?= urlencode($latar) ?>">Pakai</a>
              </div>
            <?php else: ?>
              <div class="text-secondary">Tidak ada nuansa warna ini yang lolos. Ubah warna latar.</div>
            <?php endif; ?>
          </div>
        <?php endif; ?>
      </div>
    <?php else: ?>
      <div class="kartu text-secondary">Isi dua warna di sebelah kiri, lalu tekan "Periksa kontras".</div>
    <?php endif; ?>
  </div>
</div>

<script>
// Samakan kotak pilih warna dengan kolom ketik hex
function sinkron(idPilih, idHex) {
  const pilih = document.getElementById(idPilih);
  const hex = document.getElementById(idHex);
  pilih.addEventListener('input', () => hex.value = pilih.value.toUpperCase());
  hex.addEventListener('input', () => { if (/^#[0-9a-f]{6}$/i.test(hex.value)) pilih.value = hex.value; });
}
sinkron('pilihTeks', 'hexTeks');
sinkron('pilihLatar', 'hexLatar');
</script>
<?php require 'footer.php'; ?>
