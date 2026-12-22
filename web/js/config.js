// Config Firebase web app (Firebase Console > Project settings > General > Your apps > Web).
// Ini BUKAN rahasia: apiKey web Firebase memang dikirim ke browser. Yang ngamanin data itu
// Anonymous Auth + rules di database.rules.json (wajib di-publish ke Realtime Database > Rules).
// databaseURL HARUS sama dengan secret FIREBASE_DB_URL di Streamlit (studio yang nulis room ke sini).
export const FIREBASE_CONFIG = {
  apiKey: 'AIzaSyB_KpS5VAqxzPAQsgFSpIqnR_6X6pogvFI',
  authDomain: 'ai-game-arena-capstone.firebaseapp.com',
  databaseURL: 'https://ai-game-arena-capstone-default-rtdb.asia-southeast1.firebasedatabase.app',
  projectId: 'ai-game-arena-capstone',
  appId: '1:1000708564634:web:994eef4083fde521a22123',
};
export const FIREBASE_DB_URL = FIREBASE_CONFIG.databaseURL;

// Alamat API (Railway). Kosong = studio web belum dibuka.
export const API_URL = 'https://ai-game-generator-production.up.railway.app';
// Tombol login di studio web. Tiap provider harus di-Enable dulu di Firebase > Authentication > Sign-in method.
// Pilihan: 'google', 'microsoft', 'facebook', 'github'.
export const LOGIN_PROVIDERS = ['google'];
// Kontak yang tampil di halaman syarat (wajib ada sebelum buka pembayaran).
export const SUPPORT_CONTACT = '';

// Studio buat bikin game pakai AI: studio web kalau API udah jalan, kalau belum masih studio Streamlit.
export const STUDIO_URL = API_URL ? 'studio/' : 'https://ai-game-generator-noqnuu3udncfaceoksugxa.streamlit.app';
