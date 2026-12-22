// Default content banks (dipakai kalau room ga bawa konten AI). Diambil dari Sigmagenk Arena.
export const AVATARS = ['🦁', '🐯', '🐼', '🐨', '🦊', '🐸', '🐵', '🦉', '🐧', '🐢', '🐙', '🦄', '🐝', '🐳', '🦅', '🐪', '🌙', '⭐', '🔥', '⚡', '🍉', '🥑', '☕', '🎯'];

export const GM_LINES = {
  welcome: [
    'Halo semuanya! Scan QR atau ketik kode room di HP, pilih avatar, terus kita gas!',
    'Yang udah masuk, ramein pake tombol reaksi di bawah ya 🔥',
  ],
  menu: [
    'Oke, lanjut apa nih? Host lagi milih game, kalian siap-siap aja 😎',
    'Napas dulu, minum dulu. Bentar lagi ronde berikutnya!',
    'Skor kubu masih panas nih. Yang kalah jangan baper, yang menang jangan sombong 😌',
  ],
};

// ---------------- ⚡ Kuis Kilat ----------------
export const QUIZ = [
  { q: 'Surat pertama dalam susunan mushaf Al-Qur\'an?', o: ['Al-Baqarah', 'Al-Fatihah', 'An-Nas', 'Al-Alaq'], a: 1 },
  { q: 'Ayat Kursi ada di surat apa?', o: ['Ali Imran', 'Yasin', 'Al-Baqarah', 'Al-Kahfi'], a: 2 },
  { q: 'Surat yang TIDAK diawali basmalah?', o: ['At-Taubah', 'Al-Ikhlas', 'Al-Anfal', 'Al-Mulk'], a: 0 },
  { q: 'Masjid pertama yang dibangun Rasulullah ﷺ?', o: ['Masjid Nabawi', 'Masjid Quba', 'Masjidil Haram', 'Masjid Qiblatain'], a: 1 },
  { q: 'Perang besar pertama umat Islam?', o: ['Uhud', 'Khandaq', 'Badar', 'Tabuk'], a: 2 },
  { q: 'Sahabat yang dijuluki "Al-Faruq"?', o: ['Abu Bakar', 'Utsman bin Affan', 'Ali bin Abi Thalib', 'Umar bin Khattab'], a: 3 },
  { q: 'Nabi yang ditelan ikan besar?', o: ['Nabi Yunus', 'Nabi Nuh', 'Nabi Musa', 'Nabi Ayyub'], a: 0 },
  { q: 'Nabi yang bisa memahami bahasa semut?', o: ['Nabi Daud', 'Nabi Sulaiman', 'Nabi Isa', 'Nabi Ibrahim'], a: 1 },
  { q: 'Istri pertama Rasulullah ﷺ?', o: ['Aisyah', 'Hafshah', 'Khadijah', 'Saudah'], a: 2 },
  { q: 'Kiblat pertama umat Islam?', o: ['Ka\'bah', 'Masjidil Aqsa', 'Masjid Nabawi', 'Jabal Rahmah'], a: 1 },
  { q: 'Rukun Islam yang ke-4?', o: ['Zakat', 'Haji', 'Salat', 'Puasa Ramadan'], a: 3 },
  { q: 'Salat wajib yang jumlah rakaatnya 3?', o: ['Isya', 'Subuh', 'Maghrib', 'Ashar'], a: 2 },
  { q: 'Al-Qur\'an terdiri dari berapa juz?', o: ['30', '114', '40', '60'], a: 0 },
  { q: 'Tahun Hijriah dihitung mulai dari peristiwa apa?', o: ['Kelahiran Nabi', 'Hijrah ke Madinah', 'Fathu Makkah', 'Turunnya wahyu'], a: 1 },
  { q: 'Universitas tertua yang masih beroperasi (didirikan Fatimah al-Fihri) ada di negara?', o: ['Mesir', 'Turki', 'Maroko', 'Irak'], a: 2 },
  { q: 'Ilmuwan muslim yang dijuluki "Bapak Aljabar"?', o: ['Ibnu Sina', 'Al-Khawarizmi', 'Al-Biruni', 'Ibnu Khaldun'], a: 1 },
  { q: 'Di Barat, Ibnu Sina dikenal dengan nama?', o: ['Averroes', 'Avicenna', 'Alhazen', 'Rhazes'], a: 1 },
  { q: 'Negara dengan penduduk muslim terbanyak di dunia?', o: ['Pakistan', 'Arab Saudi', 'Indonesia', 'Mesir'], a: 2 },
  { q: 'Hewan yang punya 3 jantung?', o: ['Gurita', 'Paus biru', 'Unta', 'Bunglon'], a: 0 },
  { q: 'Ibu kota Australia?', o: ['Sydney', 'Melbourne', 'Canberra', 'Perth'], a: 2 },
  { q: 'Planet terbesar di tata surya?', o: ['Saturnus', 'Jupiter', 'Neptunus', 'Bumi'], a: 1 },
  { q: 'Simbol kimia Fe itu unsur apa?', o: ['Fosfor', 'Fluor', 'Besi', 'Timah'], a: 2 },
  { q: 'IPK itu singkatan dari?', o: ['Indeks Prestasi Kumulatif', 'Indeks Penilaian Kuliah', 'Ijazah Prestasi Kampus', 'Indeks Poin Kelulusan'], a: 0 },
  { q: 'Penulis novel "Laskar Pelangi"?', o: ['Tere Liye', 'Habiburrahman El Shirazy', 'Andrea Hirata', 'Pramoedya A. Toer'], a: 2 },
  { q: 'Proklamasi 17 Agustus 1945 dibacakan di jalan?', o: ['Pegangsaan Timur 56', 'Merdeka Utara 1', 'Menteng Raya 31', 'Imam Bonjol 1'], a: 0 },
  { q: 'Gunung tertinggi di Indonesia?', o: ['Semeru', 'Kerinci', 'Rinjani', 'Puncak Jaya'], a: 3 },
  { q: 'Malam yang lebih baik dari seribu bulan dibahas di surat?', o: ['Al-Qadr', 'Al-Lail', 'Al-Fajr', 'Ad-Duha'], a: 0 },
  { q: 'Satu-satunya perempuan yang namanya disebut langsung di Al-Qur\'an?', o: ['Hawa', 'Asiyah', 'Maryam', 'Khadijah'], a: 2 },
  { q: 'Ayat terpanjang di Al-Qur\'an ada di Al-Baqarah ayat?', o: ['255', '282', '286', '183'], a: 1 },
  { q: 'Penemu World Wide Web (WWW)?', o: ['Bill Gates', 'Tim Berners-Lee', 'Steve Jobs', 'Alan Turing'], a: 1 },
  { q: 'Nama asli Abu Bakar Ash-Shiddiq?', o: ['Abdullah bin Utsman', 'Abdurrahman bin Auf', 'Abdul Muthalib', 'Abdullah bin Mas\'ud'], a: 0 },
  { q: 'Nabi yang namanya paling sering disebut di Al-Qur\'an?', o: ['Nabi Ibrahim', 'Nabi Muhammad', 'Nabi Isa', 'Nabi Musa'], a: 3 },
];

// ---------------- 🚫 Kata Terlarang ----------------
export const TABU = [
  { w: 'Skripsi', ban: ['Tugas akhir', 'Dosen', 'Revisi', 'Lulus'] },
  { w: 'Sahur', ban: ['Makan', 'Puasa', 'Subuh', 'Pagi'] },
  { w: 'Kosan', ban: ['Kamar', 'Sewa', 'Ibu kos', 'Tinggal'] },
  { w: 'Wisuda', ban: ['Toga', 'Lulus', 'Foto', 'Sarjana'] },
  { w: 'Kurma', ban: ['Buah', 'Manis', 'Buka puasa', 'Arab'] },
  { w: 'Adzan', ban: ['Salat', 'Masjid', 'Muadzin', 'Panggilan'] },
  { w: 'Dosen Pembimbing', ban: ['Skripsi', 'Bimbingan', 'Revisi', 'Guru'] },
  { w: 'Takjil', ban: ['Buka', 'Puasa', 'Gratis', 'Masjid'] },
  { w: 'Mabar', ban: ['Game', 'Main', 'Bareng', 'HP'] },
  { w: 'Kajian', ban: ['Ustadz', 'Ilmu', 'Masjid', 'Ngaji'] },
  { w: 'Sidang', ban: ['Penguji', 'Skripsi', 'Tegang', 'Presentasi'] },
  { w: 'Itikaf', ban: ['Masjid', 'Ramadan', 'Malam', 'Diam'] },
  { w: 'Overthinking', ban: ['Mikir', 'Galau', 'Tidur', 'Cemas'] },
  { w: 'Magang', ban: ['Kerja', 'Kantor', 'Praktik', 'Perusahaan'] },
  { w: 'Unta', ban: ['Hewan', 'Gurun', 'Arab', 'Punuk'] },
  { w: 'Tasbih', ban: ['Zikir', 'Butir', 'Hitung', 'Subhanallah'] },
  { w: 'Seblak', ban: ['Pedas', 'Kerupuk', 'Kencur', 'Makanan'] },
  { w: 'Absen', ban: ['Hadir', 'Tanda tangan', 'Kelas', 'Bolos'] },
  { w: 'Deadline', ban: ['Waktu', 'Tugas', 'Kumpul', 'Batas'] },
  { w: 'Wudhu', ban: ['Air', 'Salat', 'Cuci', 'Bersih'] },
  { w: 'Proposal', ban: ['Skripsi', 'Penelitian', 'Ajukan', 'Bab'] },
  { w: 'Ghibah', ban: ['Gosip', 'Ngomongin', 'Orang', 'Dosa'] },
  { w: 'Burnout', ban: ['Capek', 'Lelah', 'Stres', 'Kerja'] },
  { w: 'Sajadah', ban: ['Salat', 'Karpet', 'Alas', 'Sujud'] },
  { w: 'Ojol', ban: ['Ojek', 'Online', 'Motor', 'Aplikasi'] },
  { w: 'Kopi Susu', ban: ['Kafe', 'Gula aren', 'Minum', 'Es'] },
  { w: 'Zakat', ban: ['Fitrah', 'Harta', 'Bayar', 'Ramadan'] },
  { w: 'Revisi', ban: ['Ubah', 'Perbaiki', 'Dosen', 'Coret'] },
  { w: 'Lebaran', ban: ['Idul Fitri', 'Mudik', 'Ketupat', 'Maaf'] },
  { w: 'Kurban', ban: ['Sapi', 'Kambing', 'Idul Adha', 'Sembelih'] },
  { w: 'Ghosting', ban: ['Hilang', 'Chat', 'Balas', 'Menghilang'] },
  { w: 'Begadang', ban: ['Malam', 'Tidur', 'Melek', 'Kopi'] },
  { w: 'Grup Chat', ban: ['Pesan', 'Admin', 'Anggota', 'Rame'] },
  { w: 'Hafalan', ban: ['Juz', 'Ingat', 'Murojaah', 'Quran'] },
  { w: 'Fresh Graduate', ban: ['Lulus', 'Kerja', 'Baru', 'Lamaran'] },
  { w: 'Nasi Padang', ban: ['Rendang', 'Minang', 'Bungkus', 'Rumah makan'] },
  { w: 'Tarawih', ban: ['Salat', 'Ramadan', 'Malam', 'Rakaat'] },
  { w: 'Presentasi', ban: ['PPT', 'Slide', 'Depan', 'Kelas'] },
  { w: 'Muhasabah', ban: ['Introspeksi', 'Diri', 'Renung', 'Evaluasi'] },
  { w: 'Kuota', ban: ['Internet', 'Data', 'Pulsa', 'Habis'] },
];

// ---------------- 🧠 Satu Frekuensi ----------------
export const HERD = [
  'Sebut 1 menu sahur paling aman',
  'Sebut 1 nama sahabat Nabi',
  'Aplikasi yang paling sering lu buka',
  'Alasan telat paling klasik',
  'Lauk warteg terbaik',
  'Surat pendek paling sering dibaca pas salat',
  'Minuman buat begadang',
  'Tempat nugas paling enak',
  'Kata yang paling sering diucapin dosen pembimbing',
  'Hewan yang paling lucu',
  'Hal pertama yang dicek pas bangun tidur',
  'Jajanan depan kampus terenak',
  'Kota impian buat kerja setelah lulus',
  'Takjil favorit',
  'Warna paling netral buat baju',
  'Emoji paling sering dipake',
  'Bumbu dapur yang wajib ada',
  'Nama nabi yang kisahnya paling lu inget',
  'Gaji pertama mau dipake buat apa (1 kata)',
  'Olahraga paling gampang dimulai',
  'Kalimat paling sering di grup chat kelas',
  'Buah paling enak',
  'Rasa mi instan favorit',
  'Mata kuliah paling bikin pusing (umum)',
  'Kegiatan Ahad pagi paling ideal',
  'Satu kata buat ngegambarin tahun ini',
  'Benda yang selalu ada di tas',
  'Hal yang paling dikangenin dari rumah',
];

// ---------------- 🕵️ Penyusup ----------------
export const UNDERCOVER = [
  ['Masjid', 'Musala'], ['Sahur', 'Sarapan'], ['Skripsi', 'Tesis'], ['Umrah', 'Haji'], ['Dosen Pembimbing', 'Dosen Penguji'],
  ['Kosan', 'Asrama'], ['Sedekah', 'Zakat'], ['Kurma', 'Kismis'], ['Tarawih', 'Tahajud'], ['Sarung', 'Celana'],
  ['Kopi', 'Teh'], ['Seblak', 'Bakso'], ['Wisuda', 'Yudisium'], ['Ojol', 'Angkot'], ['Foto', 'Video'],
  ['Hafalan', 'Murojaah'], ['Lebaran', 'Halal Bihalal'], ['Proposal', 'Laporan'], ['Kajian', 'Seminar'], ['Peci', 'Topi'],
  ['Magang', 'Kerja Part-time'], ['Takjil', 'Gorengan'], ['Mudik', 'Liburan'], ['Siwak', 'Sikat Gigi'], ['Nasi Uduk', 'Nasi Kuning'],
];

// ---------------- 🎚️ Gelombang Pikiran ----------------
export const SPECTRUM = [
  ['Hal Sepele', 'Bikin Overthinking Seminggu'], ['Dosa Kecil', 'Pahala Jariyah'], ['Makanan Sahur Buruk', 'Makanan Sahur Ideal'],
  ['Gampang Banget', 'Susah Banget'], ['Bukan Skill Penting', 'Skill Wajib Fresh Grad'], ['Kebanyakan Dipuji', 'Kurang Dihargai'],
  ['Alasan Telat Lemah', 'Alasan Telat Kuat'], ['Nggak Islami', 'Islami Banget'], ['Membosankan', 'Seru Banget'],
  ['Murah', 'Mahal'], ['Bikin Ngantuk', 'Bikin Melek'], ['Gak Berguna', 'Berguna Banget'], ['Red Flag', 'Green Flag'],
  ['Kebiasaan Buruk', 'Kebiasaan Baik'], ['Cocok Buat Introvert', 'Cocok Buat Ekstrovert'], ['Santai', 'Bikin Panik'],
  ['Hidup Kosan Pemula', 'Hidup Kosan Sepuh'], ['Gak Pantes Dipamerin', 'Pantes Dipamerin'], ['Makanan Jelek', 'Makanan Enak'],
  ['Kurang Penting Buat Nikah', 'Penting Banget Buat Nikah'],
];

// ---------------- 🤥 Kibul (fakta asli vs karangan) ----------------
export const KIBUL = [
  { q: 'Jantung udang letaknya di bagian ___ .', a: 'kepala' },
  { q: 'Hewan nasional Skotlandia adalah ___ .', a: 'unicorn' },
  { q: 'Gurita punya ___ jantung.', a: '3', alt: ['tiga'] },
  { q: 'Negara dengan jumlah pulau terbanyak di dunia adalah ___ .', a: 'swedia', alt: ['sweden'] },
  { q: 'Hewan yang sidik jarinya mirip banget sama manusia adalah ___ .', a: 'koala' },
  { q: 'Secara botani, pisang termasuk kategori buah ___ .', a: 'beri', alt: ['berry', 'buah beri'] },
  { q: 'Bayi baru lahir punya sekitar ___ tulang, lebih banyak dari orang dewasa.', a: '300', alt: ['tiga ratus'] },
  { q: 'Menara Eiffel bisa bertambah tinggi sekitar ___ cm pas musim panas.', a: '15', alt: ['lima belas', '15 cm'] },
  { q: 'Lumba-lumba tidur dengan mengistirahatkan ___ .', a: 'setengah otaknya', alt: ['setengah otak', 'separuh otak'] },
  { q: 'Wortel zaman dulu banyak yang warnanya ___ sebelum dibudidaya jadi oranye.', a: 'ungu' },
  { q: 'Kotoran wombat bentuknya ___ .', a: 'kubus', alt: ['kotak', 'dadu'] },
  { q: 'Darah gurita warnanya ___ .', a: 'biru' },
  { q: 'Satu hari di planet Venus lebih lama daripada satu ___ di sana.', a: 'tahun' },
  { q: 'Kelompok burung flamingo dalam bahasa Inggris disebut "a ___ of flamingos".', a: 'flamboyance' },
  { q: 'Bagian tubuh kupu-kupu yang dipakai buat ngerasain makanan adalah ___ .', a: 'kaki' },
  { q: 'Plastik gelembung buat bungkus paket awalnya dibuat buat jadi ___ .', a: 'wallpaper', alt: ['kertas dinding', 'pelapis dinding'] },
];

// ---------------- 😂 Adu Receh ----------------
export const RECEH = [
  'Alasan paling ga masuk akal buat telat dateng:', 'Nama grup chat kita 10 tahun lagi:', 'Fitur baru yang harusnya ada di aplikasi ojol:',
  'Kalau kulkas bisa ngomong, kalimat pertamanya:', 'Menu paling aneh yang pernah ada di kafe:', 'Kata-kata motivasi paling ga memotivasi:',
  'Ide bisnis paling ga berguna:', 'Nama warung kopi yang pasti rame:', 'Jawaban paling aman kalau ditanya "kapan nikah?":',
  'Slogan kampanye ketua RT paling jujur:', 'Isi notifikasi yang paling bikin deg-degan:', 'Barang paling ga guna yang dibeli pas diskon tanggal kembar:',
  'Caption foto liburan paling jujur:', 'Judul film tentang hidup lu minggu ini:', 'Hal yang jangan diucapin pas wawancara kerja:',
  'Alasan kucing lu ga mau dipanggil:', 'Lomba 17-an baru yang harus ada:', 'Isi pikiran orang pas lagi rapat online:',
  'Profesi baru yang bakal ada tahun 2050:', 'Pesan terakhir sebelum HP mati 1%:', 'Oleh-oleh paling ngecewain:',
  'Nama jurus andalan lu pas dikejar deadline:', 'Alasan diet gagal di hari pertama:', 'Tulisan di belakang truk versi anak kantoran:',
];

// ---------------- 🔎 Siapa Nih? ----------------
export const SIAPA = [
  'Tulis 1 fakta tentang lu yang belum pernah diceritain ke kita', 'Cita-cita paling random waktu kecil', 'Kebiasaan aneh yang cuma lu yang tau',
  'Hal paling nekat yang pernah lu lakuin', 'Makanan yang orang lain suka tapi lu ga suka', 'Pengalaman paling lucu pas sekolah',
];

// ---------------- 👉 Si Paling ----------------
export const SIPALING = [
  'Si paling sering bilang "otw" padahal baru bangun?', 'Si paling cocok jadi ketua RT?', 'Si paling sering ngilang dari grup tapi muncul pas ada makanan?',
  'Si paling bisa diandelin pas panik?', 'Si paling sering minjem charger?', 'Si paling lama kalau bales chat?', 'Si paling banyak foto di galeri HP?',
  'Si paling receh ketawanya?', 'Si paling dewasa di sini?', 'Si paling sering ngajak makan tapi ga pernah jadi?', 'Si paling tahan begadang?',
  'Si paling jago nawar harga?', 'Si paling sering salah kirim chat?', 'Si paling cepet akrab sama orang baru?', 'Si paling bisa jadi seleb dadakan?',
  'Si paling rapi barangnya?', 'Si paling gampang ketiduran?', 'Si paling sukses 10 tahun lagi?', 'Si paling cocok jadi pembawa acara?',
  'Si paling bakal selamat kalau kesasar di hutan?',
];

// ---------------- 🌙 Life Update ----------------
export const LIFE = [
  'Kalau minggu lu dirangkum jadi satu judul film, apa judulnya dan kenapa?', 'Satu hal kecil yang bikin lu senyum minggu ini?',
  'Apa satu hal tentang diri lu yang sering disalahpahami orang pas baru kenal?', 'Apa satu zona nyaman yang pengen lu dobrak tahun ini?',
  'Nasihat siapa yang dulu lu anggap remeh tapi sekarang terbukti bener?', 'Akhir-akhir ini, hal apa yang paling sering kepikiran sebelum tidur?',
  'Apa pencapaian kecil tahun ini yang jarang orang tau tapi lu syukuri banget?', 'Kebiasaan apa yang lagi lu usahain buat ditinggalin?',
  'Pernah ngerasa jalan di tempat dibanding temen seangkatan? Gimana lu ngadepinnya?', 'Hal sederhana apa dari orang di sini yang diem-diem ngebantu lu?',
  'Keputusan apa yang paling lu syukuri setahun terakhir?', 'Kalau bisa ngobrol sama diri lu 5 tahun lalu, lu mau bilang apa?',
  'Apa yang lagi bikin lu semangat belakangan ini?', 'Siapa yang pengen lu ucapin makasih tapi belum sempet?',
];

// ---------------- 🎨 Gambar Kilat ----------------
export const GAMBAR = [
  'Payung', 'Sepeda', 'Kucing', 'Gunung', 'Rumah', 'Pohon kelapa', 'Kipas angin', 'Kacamata', 'Es krim', 'Balon', 'Ikan', 'Jam dinding', 'Gajah', 'Pesawat',
  'Matahari', 'Kereta api', 'Topi', 'Kunci', 'Pisang', 'Gitar', 'Lampu', 'Kura-kura', 'Sendok', 'Sepatu', 'Layangan', 'Mobil', 'Bakso', 'Jerapah', 'Semangka',
  'Tangga', 'Kupu-kupu', 'Bola', 'Sapu', 'Perahu', 'Televisi', 'Hujan', 'Bintang', 'Laba-laba', 'Ayam', 'Kue ulang tahun', 'Robot', 'Jembatan', 'Kaktus',
  'Nanas', 'Gurita', 'Tenda', 'Pelangi', 'Ular', 'Traktor', 'Hantu', 'Sate', 'Ambulans', 'Burger', 'Dinosaurus', 'Kapal selam', 'Roket', 'Buku', 'Koper',
  'Sikat gigi', 'Lilin', 'Penguin', 'Celana', 'Wortel', 'Mahkota',
];

// ---------------- 🔢 Bingo mode kata + ✏️ Teka-Teki Silang: w = jawaban, c = petunjuk ----------------
export const TTS = [
  { w: 'Merapi', c: 'Gunung api aktif di perbatasan Yogyakarta dan Jawa Tengah' }, { w: 'Rendang', c: 'Masakan daging khas Minangkabau' },
  { w: 'Komodo', c: 'Kadal terbesar di dunia' }, { w: 'Batik', c: 'Kain bermotif yang dibuat pakai canting dan malam' },
  { w: 'Angklung', c: 'Alat musik bambu yang digoyang' }, { w: 'Garuda', c: 'Burung di lambang negara Indonesia' },
  { w: 'Rupiah', c: 'Mata uang Indonesia' }, { w: 'Payung', c: 'Dibuka pas hujan' }, { w: 'Kompas', c: 'Penunjuk arah mata angin' },
  { w: 'Sepeda', c: 'Kendaraan roda dua yang dikayuh' }, { w: 'Bulan', c: 'Satelit alami Bumi' }, { w: 'Madu', c: 'Cairan manis buatan lebah' },
  { w: 'Kaktus', c: 'Tanaman gurun berduri' }, { w: 'Dokter', c: 'Profesi yang meriksa pasien' }, { w: 'Gajah', c: 'Hewan berbelalai' },
  { w: 'Tempe', c: 'Makanan dari kedelai yang difermentasi ragi' }, { w: 'Bandung', c: 'Ibu kota Jawa Barat' }, { w: 'Toba', c: 'Danau terbesar di Indonesia' },
  { w: 'Pelangi', c: 'Lengkungan warna-warni setelah hujan' }, { w: 'Jupiter', c: 'Planet terbesar di tata surya' }, { w: 'Kunci', c: 'Dipakai buat buka gembok' },
  { w: 'Wayang', c: 'Pertunjukan boneka yang dimainin dalang' }, { w: 'Sasando', c: 'Alat musik petik dari Pulau Rote' }, { w: 'Paus', c: 'Mamalia laut terbesar' },
  { w: 'Oksigen', c: 'Gas yang kita hirup buat bernapas' }, { w: 'Kamera', c: 'Alat buat motret' }, { w: 'Sagu', c: 'Bahan utama papeda' },
  { w: 'Unta', c: 'Hewan gurun berpunuk' }, { w: 'Peta', c: 'Gambar permukaan bumi di bidang datar' }, { w: 'Kereta', c: 'Kendaraan yang jalan di atas rel' },
  { w: 'Medan', c: 'Kota terbesar di Sumatera Utara' }, { w: 'Lampu', c: 'Nyala pas gelap' }, { w: 'Astronot', c: 'Orang yang kerja di luar angkasa' },
  { w: 'Pempek', c: 'Makanan ikan khas Palembang yang dimakan pakai cuko' }, { w: 'Raket', c: 'Alat pemukul di bulu tangkis' }, { w: 'Tsunami', c: 'Gelombang laut besar akibat gempa' },
];
export const BINGO = TTS.map((x) => ({ ...x }));

// ---------------- 🎯 Jujur atau Berani: k = T (jujur) / D (berani) ----------------
// Aman buat semua umur: ga ada kontak fisik, romansa, makanan aneh, atau yang bikin malu di luar ruangan ini.
export const TOD = [
  ...['Hal paling konyol yang pernah lu lakuin karena gengsi?', 'Bohong kecil yang paling sering lu ucapin?', 'Lagu apa yang diem-diem lu suka tapi malu ngakuin?',
    'Kesan pertama lu ke orang di sebelah kanan lu?', 'Barang paling ga penting yang pernah lu beli mahal?', 'Kapan terakhir lu nangis, dan karena apa?',
    'Kebiasaan jelek apa yang belum bisa lu tinggalin?', 'Siapa di sini yang paling pengen lu tuker hidupnya sehari?', 'Hal apa yang pura-pura lu ngerti padahal ngga?',
    'Julukan masa kecil lu apa, dan kenapa?', 'Berapa jam screen time lu kemarin? Buka dan sebutin.', 'Apa ketakutan lu yang paling ga masuk akal?',
    'Pesan apa yang nyesel banget pernah lu kirim?', 'Kalau dapet Rp100 juta besok, 3 hal pertama yang lu lakuin?'].map((q) => ({ k: 'T', q })),
  ...['Nyanyiin reff lagu yang terakhir lu denger.', 'Tiruin gaya ngomong salah satu orang di sini sampai ketebak.', 'Jualan benda di dekat lu selama 30 detik kayak host live shopping.',
    'Ceritain hari ini pakai gaya komentator bola.', 'Bikin pantun buat orang di sebelah kiri lu.', 'Jalan kayak robot keliling ruangan sekali.',
    'Ngomong tanpa huruf "a" selama 30 detik.', 'Tunjukin foto ke-10 di galeri lu, atau ceritain isinya.', 'Tahan muka datar 30 detik sementara yang lain ngelucu.',
    'Kasih pujian tulus ke 3 orang di sini.', 'Bikin pengumuman ala pramugari buat ruangan ini.', 'Peragain 3 hewan tanpa suara sampai ketebak semua.',
    'Bacain chat terakhir lu pakai nada pembaca berita. Pilih yang aman.', 'Gambar wajah host pakai tangan kiri dalam 30 detik.'].map((q) => ({ k: 'D', q })),
];
