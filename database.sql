-- Import lewat phpMyAdmin: tab "Import" -> pilih berkas ini -> Kirim
CREATE DATABASE IF NOT EXISTS cekkontras CHARACTER SET utf8mb4;
USE cekkontras;

-- Riwayat hasil cek kontras
CREATE TABLE IF NOT EXISTS riwayat (
  id INT AUTO_INCREMENT PRIMARY KEY,
  warna_teks CHAR(7) NOT NULL,
  warna_latar CHAR(7) NOT NULL,
  rasio DECIMAL(5,2) NOT NULL,
  lulus_aa TINYINT(1) NOT NULL,
  dibuat TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Riwayat poster yang sudah dikoreksi
CREATE TABLE IF NOT EXISTS poster (
  id INT AUTO_INCREMENT PRIMARY KEY,
  file_asli VARCHAR(100) NOT NULL,
  file_koreksi VARCHAR(100) NOT NULL,
  dibuat TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
