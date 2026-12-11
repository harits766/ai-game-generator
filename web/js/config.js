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

// Alamat studio Streamlit (buat tombol "Bikin game pakai AI" di halaman host). Kosongin kalau belum deploy.
export const STUDIO_URL = 'https://ai-game-generator-noqnuu3udncfaceoksugxa.streamlit.app';
