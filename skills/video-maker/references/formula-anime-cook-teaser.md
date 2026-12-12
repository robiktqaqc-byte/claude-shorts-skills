# Formula "Masak Anime: Teaser → Proses → Suapan" (15 detik, tanpa kata, ASMR)

Sumber: video milik maintainer sendiri (steak panggang gaya anime, 14,8 dtk, 1080x1920, tanpa narasi, tanpa musik;
analisis 2026-12-12). Template shot sheet: `templates/cook-teaser-15s.shotsheet.json`.

Bedanya dengan `formula-anime-process-montage.md`: frame 0 bukan bahan, tapi **teaser hasil jadi** (makanan matang
sedang dipotong/diangkat), lalu mundur ke proses dari mentah, dan **ditutup karakter yang makan**. Satu panggung
(meja kayu merah, talenan bundar, jendela kebun) dan satu karakter dari **1 gambar sampel**.

---

## 1. Struktur (dari video sumber)

| Detik | Beat | Isi shot | Gerak / suara |
|---|---|---|---|
| 0,0-2,0 | HOOK teaser | Hasil jadi sedang dipotong/diangkat, juice mengilap, mangkuk pendamping di belakang | Flipbook potong, suara potong renyah |
| 2,0-3,3 | PREP | Bahan mentah di talenan yang sama, disiapkan (dikerat, disobek, dikupas) | Pisau, gesekan |
| 3,3-4,0 | PREP | Bumbu ditabur dari atas, butiran terlihat | Klik-klik taburan |
| 4,0-5,0 | API | Shot lebar dapur: tungku/kompor, api dikipas, nyala membesar | Api, kipas |
| 5,0-6,2 | API | Bahan masuk ke api (panggangan, wajan, panci), api menyambar | Desis keras pertama |
| 6,2-8,1 | CORE | Shot terpanjang: bahan berubah dari mentah ke matang mengilap (morph "cook"), uap | Desis panjang (bagian paling keras) |
| 8,1-8,9 | DETAIL | Diangkat/dibalik dengan capit atau spatula | |
| 8,9-9,7 | DETAIL | Pisau mencincang pelengkap (cabai, bawang, daun) | Ketukan pisau cepat |
| 9,7-10,6 | DETAIL | Saus/minyak dituang ke mangkuk | Tuang |
| 10,6-11,4 | RESULT | Hasil jadi utuh diam di talenan, pisau di samping | Hening sesaat |
| 11,4-12,5 | REVEAL | Potongan pertama, bagian dalam terlihat (janji) | |
| 12,5-13,7 | PAYOFF 1 | Garpu mengangkat potongan, saus menetes pelan | Desis/tetes |
| 13,7-15,0 | PAYOFF 2 | Karakter dari gambar sampel menggigit, mengunyah, mengedip puas | Kunyah |

Angka sumber: ±13 langkah dalam 9 cut (banyak langkah disambung morph), rata-rata ±1,1 dtk per langkah, hanya
1 cut di 3 detik pertama (hook teaser 2 dtk sudah cukup kuat karena langsung memperlihatkan hasil), loudness
±-17 LUFS, LRA 4 LU.

## 2. Desain gambar (dikunci)

- **Gaya:** ilustrasi anime gambar tangan, garis tinta halus, cat air hangat, cahaya pagi dari jendela, uap dan kilap
  digambar jelas. Di repo publik disebut `anime-watercolor`.
- **Panggung tetap:** meja kayu merah yang catnya terkelupas, talenan kayu bundar, jendela kayu dengan kebun hijau.
  Sudut 45° dari atas, sama di hampir semua shot. Hanya shot API yang lebar (dapur kayu).
- **Tangan:** di hampir semua shot proses, lengan jaket hijau zaitun (milik karakter).
- **Karakter:** hanya di shot terakhir, wajah dan badan atas, sedang makan. Diambil dari gambar sampel.
- **Nama akun** kecil di kiri atas di setiap frame (ditambahkan saat edit, bukan oleh Gemini).
- **Tanpa teks lain.**

## 3. Suara (dikunci): ASMR murni

Tanpa musik, tanpa narasi. Foley mengikuti aksi: potong (0-2 dtk), gesekan pisau, klik taburan, api dan desis
panjang di CORE (paling keras), ketukan cincang, tuang, desis/tetes di PAYOFF 1, kunyah di akhir. Render dengan
`finish.py --no-music`. Target -14 sampai -17 LUFS.

## 4. Dari 1 gambar sampel ke semua gambar (Gemini)

Gambar sampel user (karakter + dapur + makanan, gaya yang diinginkan) adalah **jangkar gaya dan karakter**:
1. Simpan sampel sebagai gambar shot terakhir (`frames/13a.jpg`), karena isinya sudah karakter yang makan.
2. Lampirkan sampel ke **setiap** prompt, termasuk `01a`, dengan kalimat "Match the art style, the table, the
   kitchen and the character of the attached image exactly."
3. Setelah `01a` jadi dan cocok, lampirkan sampel + `01a` ke prompt berikutnya. Gambar huruf `b` juga melampirkan
   gambar `a`-nya (framing sama, hanya bagian yang bergerak berubah).
4. Benda di `continuity` ditulis dari isi gambar sampel (warna meja, piring, gelas, jaket), supaya semua shot
   menggambar benda yang sama.
5. Gaya mulai bergeser: chat baru, lampirkan sampel lagi.

## 5. Lembar shot

Salin `templates/cook-teaser-15s.shotsheet.json`, ganti makanan, bahan, alat masak dan `continuity` sesuai gambar
sampel, lalu jalankan `build_prompts.py`. `build_prompts.py` akan memberi WARN "1 cuts in the first 3 s"; itu
sengaja (hook teaser 2 dtk). Contoh lain dengan formula ini:

| Makanan | HOOK teaser | API | REVEAL / PAYOFF |
|---|---|---|---|
| Steak panggang | steak matang diiris | tungku tanah liat, kipas bambu | irisan merah muda, garpu angkat, gigitan |
| Mi goreng instan + telur | garpu mengangkat mi mengilap | kompor gas, panci mendidih, wajan | kuning telur dipecah, mi diangkat, seruput |
| Ayam bakar kecap | potongan ayam disobek | arang dikipas, olesan kecap | daging berserat, gigitan |
| Sate | tusuk sate ditarik dari bumbu kacang | panggangan sate, kipas | sate dicelup sambal, gigitan |
