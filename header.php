<?php /* header.php - bagian atas semua halaman. Variabel $judul diisi oleh halaman yang memanggil. */ ?>
<!DOCTYPE html>
<html lang="id">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title><?= htmlspecialchars($judul) ?> - CekKontras</title>
  <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css" rel="stylesheet">
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;800&display=swap" rel="stylesheet">
  <style>
    body { font-family: 'Inter', sans-serif; background: #F7F8FC; color: #0F172A; }
    .kartu { background: #fff; border-radius: 20px; box-shadow: 0 4px 24px rgba(15,23,42,.06); padding: 1.25rem; }
    .btn-aksen { background: #2563EB; color: #fff; border: 0; border-radius: 999px; padding: .6rem 1.4rem; font-weight: 600; }
    .btn-aksen:hover { background: #1D4ED8; color: #fff; }
    .rasio { font-size: 3.2rem; font-weight: 800; color: #2563EB; line-height: 1; }
    .kotak-warna { width: 44px; height: 44px; border-radius: 12px; border: 1px solid #E2E8F0; flex-shrink: 0; }
    .contoh { border-radius: 16px; padding: 1.5rem; border: 1px solid #E2E8F0; }
    .form-control, .form-control-color { border-radius: 12px; }
  </style>
</head>
<body>
<nav class="navbar navbar-expand-md bg-white border-bottom mb-4">
  <div class="container">
    <a class="navbar-brand fw-bold text-primary" href="index.php">CekKontras</a>
    <button class="navbar-toggler" data-bs-toggle="collapse" data-bs-target="#menu"><span class="navbar-toggler-icon"></span></button>
    <div class="collapse navbar-collapse" id="menu">
      <ul class="navbar-nav ms-auto">
        <li class="nav-item"><a class="nav-link" href="index.php">Cek Kontras</a></li>
        <li class="nav-item"><a class="nav-link" href="poster.php">Koreksi Poster</a></li>
      </ul>
    </div>
  </div>
</nav>
<div class="container pb-5">
