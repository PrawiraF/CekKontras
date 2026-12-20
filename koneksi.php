<?php
// koneksi.php - menyambung ke database MySQL milik XAMPP
// (user "root" tanpa password adalah bawaan XAMPP)
try {
    $db = new mysqli('localhost', 'root', '', 'cekkontras');
    $db->set_charset('utf8mb4');
} catch (Exception $e) {
    die('Database belum siap. Sudah import database.sql di phpMyAdmin? (' . $e->getMessage() . ')');
}

// Perintah untuk menjalankan Python. Kalau error "python tidak dikenali",
// ganti dengan alamat lengkap, contoh: 'C:\\Python312\\python.exe'
const PYTHON = 'python';
