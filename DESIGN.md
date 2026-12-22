# Arah desain Sigmagenk Arena

Dipakai buat semua halaman di `web/`. Disaring pakai aturan [Anti-Slop](https://github.com/miqdadbadjuber/anti-slop).

**Pembacaan:** arena game buat orang satu ruangan yang main dari HP masing-masing, gaya papan skor lomba kampung. ENERGY 2, RHYTHM 2, MOTION 1.

| Keputusan | Alasan |
|---|---|
| Teal gelap, satu tema | Pilihan Harits. Layar host sering jadi satu-satunya layar yang dilihat rame-rame, jadi teks krem di latar gelap tetap kebaca dari jauh. |
| Krem buat isi penting | Kode room, kata rahasia, kartu bingo, dan juara 1 pakai kartu krem. Yang krem berarti "ini yang harus dilihat". |
| Koral cuma buat aksi utama | Satu tombol koral per layar, jadi jelas harus pencet yang mana. Timer mau habis juga koral. |
| Hijau dan emas cuma buat kubu | Nama kubunya memang Hijau dan Emas. Jangan dipakai buat hiasan. Pengecualian: empat pilihan jawaban kuis, dibedain lagi pakai huruf A sampai D. |
| Barlow Condensed buat judul dan angka | Huruf papan skor. Rapat, jadi nama game dan kode room bisa besar di HP tanpa kepotong. |
| Plus Jakarta Sans buat teks | Enak dibaca di ukuran kecil dan dibuat buat kota Jakarta, cocok sama bahasanya. |
| Radius 12px dan 6px, tanpa pil | Panel 12, tombol dan input 6. |
| Tanpa bayangan dan gradasi | Bayangan cuma buat overlay dan toast karena cuma itu yang ngambang. Gradasi cuma di Gelombang Pikiran, karena di situ gradasi itu skalanya. |
| Menu berbentuk tangga lagu | Urutannya dari data tren, jadi nomor yang ditonjolin dan tiga teratas paling besar. |
| Biru buat grafik, abu-abu buat pembanding | Satu warna data (`--data` di `charts.css`) biar ga ketuker sama kubu atau tombol. Kotak krem di diagram berarti AI. Status drift ditulis pakai kata, bukan warna doang. |
| Harga satu baris per paket | Yang beda cuma kuota, lebih gampang dibandingin dari atas ke bawah. |

**Motif:** huruf dan angka di kartu papan skor (`codeTiles`, skor kubu). Huruf di kartu krem, angka di kartu teal, biar 0 ga ketuker O.

**Emoji** cuma buat avatar pemain dan tombol reaksi, karena di situ emoji itu isinya. Tombol, judul, dan teks pakai kata.

**Teks:** bahasa lu-gue, kalimat pendek, tombol nyebut aksinya ("Lanjut soal 2", bukan "Next"). Tanpa em dash dan kata promosi.

**Minimal:** kontras teks 4.5:1, tombol 44px, fokus keyboard kelihatan, animasi mati kalau `prefers-reduced-motion`.
