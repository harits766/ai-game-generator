# Katalog Game

5 game. Sumber kebenaran: `games_catalog.json` (file ini di-generate, jangan diedit manual).

| game_id | Nama | Kategori | Mekanik utama | Pemain (ideal) | Durasi | Setup | Pakai HP | Skor realtime | Kubu | Partisipasi |
|---|---|---|---|---|---|---|---|---|---|---|
| `kuis_kilat` | Kuis Kilat | kompetisi_kubu | trivia | 2–60 (6–40) | 10 mnt | 1 mnt | ✅ | ✅ | ✅ | 1.00 |
| `tabu_kilat` | Kata Terlarang | kompetisi_kubu | word | 4–40 (8–30) | 12 mnt | 1 mnt | ✅ | ✅ | ✅ | 0.85 |
| `satu_frekuensi` | Satu Frekuensi | kompetisi_kubu | majority | 3–60 (6–40) | 10 mnt | 1 mnt | ✅ | ✅ | ✅ | 1.00 |
| `undercover` | Penyusup | aksi_heboh | social_deduction | 4–20 (6–14) | 15 mnt | 1 mnt | ✅ | ✅ | — | 0.95 |
| `gelombang_pikiran` | Gelombang Pikiran | aksi_heboh | spectrum_guess | 4–30 (6–20) | 12 mnt | 1 mnt | ✅ | ✅ | ✅ | 0.90 |

## Detail per game

### Kuis Kilat (`kuis_kilat`)

Kuis pilihan ganda di HP. Makin cepat jawab, makin besar poin; jawaban benar beruntun dapat bonus streak.

- Mekanik: trivia, speed, streak, team_score
- Properti: tidak ada
- Indoor/outdoor: ✅ / ✅ · Intensitas fisik: 0 · Kedalaman obrolan: 0
- Sumber konten: bank+ai · Bisa diisi dari materi acara: ✅ · Dibantu AI: ✅
- Timer default (detik): jawab_per_soal 15

Cara main:
1. Soal muncul di HP semua pemain.
2. Pilih jawaban secepat mungkin, poin turun tiap detik.
3. Benar beruntun = bonus streak. Poin individu masuk ke skor kubu.

### Kata Terlarang (`tabu_kilat`)

Satu penjelas mendeskripsikan kata rahasia tanpa menyebut kata terlarang; kubu lawan memegang tombol BUZZ di HP.

- Mekanik: word, describe, buzzer, team_score
- Properti: tidak ada
- Indoor/outdoor: ✅ / ✅ · Intensitas fisik: 0 · Kedalaman obrolan: 0
- Sumber konten: bank · Bisa diisi dari materi acara: ✅ · Dibantu AI: —
- Timer default (detik): giliran 60

Cara main:
1. Penjelas dari kubu yang main melihat kata rahasia di HP-nya.
2. Kubunya menebak; benar = tap centang, susah = skip.
3. Satu orang kubu lawan memegang tombol BUZZ jika penjelas keceplosan kata terlarang.
4. 60 detik per giliran, bergantian kubu.

### Satu Frekuensi (`satu_frekuensi`)

Semua menjawab pertanyaan terbuka; jawaban yang sama dengan mayoritas mendapat poin.

- Mekanik: majority, open_answer, social_read
- Properti: tidak ada
- Indoor/outdoor: ✅ / ✅ · Intensitas fisik: 0 · Kedalaman obrolan: 0
- Sumber konten: bank · Bisa diisi dari materi acara: ✅ · Dibantu AI: —
- Timer default (detik): jawab 25

Cara main:
1. Pertanyaan muncul, semua mengetik satu jawaban singkat.
2. Host menggabungkan jawaban yang maksudnya sama.
3. Kelompok jawaban terbanyak = mayoritas, semua anggotanya dapat poin.

### Penyusup (`undercover`)

Mayoritas mendapat kata yang sama, beberapa penyusup mendapat kata mirip, satu pemain tanpa kata. Cari penyusupnya lewat petunjuk dan voting.

- Mekanik: social_deduction, hidden_role, word, voting
- Properti: tidak ada
- Indoor/outdoor: ✅ / ✅ · Intensitas fisik: 0 · Kedalaman obrolan: 1
- Sumber konten: bank · Bisa diisi dari materi acara: ✅ · Dibantu AI: —
- Timer default (detik): voting 60

Cara main:
1. Mayoritas dapat kata Warga, 1-3 orang dapat kata mirip, 1 orang layarnya kosong.
2. Bergantian menyebut satu kata petunjuk.
3. Diskusi, lalu vote di HP siapa yang dicurigai.
4. Pemain tanpa kata yang tertangkap boleh menebak kata Warga untuk menang.

### Gelombang Pikiran (`gelombang_pikiran`)

Satu pemain memberi clue untuk posisi rahasia di sebuah spektrum; kubunya menggeser slider di HP untuk menebak.

- Mekanik: spectrum_guess, clue, team_discussion, slider
- Properti: tidak ada
- Indoor/outdoor: ✅ / ✅ · Intensitas fisik: 0 · Kedalaman obrolan: 1
- Sumber konten: bank · Bisa diisi dari materi acara: — · Dibantu AI: —
- Timer default (detik): clue 60, tebak 45, curi 15

Cara main:
1. Muncul dua kutub spektrum.
2. Pemberi clue melihat target rahasia 0-100 dan memberi satu clue.
3. Kubunya menggeser slider; rata-ratanya jadi tebakan.
4. Kubu lawan menebak target lebih kiri atau kanan untuk curi poin.
