# Template "Masak anime 30 detik" (konsep, gaya dan cara buat, dikunci)

Dibangun dari: a viral anime-style outdoor cooking Reel (30 s, ~600K views, wordless, foley only; analysed
2026-12-11), diukur cut demi cut dengan `cut_map.py`. Contoh pertama: mie ayam di warung dengan karakter
pengguna. Dipakai untuk **setiap menu** tanpa mencari referensi lagi.

## Koki tetap (karakter pengguna)
Di setiap project, yang memasak selalu karakter pengguna. Deskripsinya (dipakai apa adanya di `continuity`):
> Pria Indonesia ramah, usia 30-an, rambut hitam pendek rapi, kacamata persegi hitam, kumis tipis dan janggut
> tipis, senyum hangat, jaket hoodie hijau zaitun di atas kaos hitam (tali ransel biru dongker kalau di luar).
> Tangannya cokelat muda, lengan jaket digulung sampai lengan bawah.

Gaya karakternya sama dengan template (anime lukis cat air yang hangat). Gerak khasnya: **mengedip ke kamera**
dengan senyum kecil, dipakai di shot 26. Gambar acuannya ikut tersimpan di skill:
[`character.jpg`](character.jpg) (wajah menghadap kamera, mata terbuka). Claude menyalinnya ke
`<project>/ref/character.jpg`, dan pengguna melampirkannya di Gemini. Tidak perlu meminta klip lagi.

## Project baru: alurnya
1. Pengguna memberi **1 gambar**: hidangan jadi (menu + gaya + tempat). Kokinya selalu karakter di atas.
2. Claude membaca gambar itu: nama menu, bahan yang terlihat, wadah, meja/tempat, cahaya, palet.
   Gambar itu masuk sebagai `frames/24a` (hero shot) dan jadi patokan gaya.
3. Claude menyalin `templates/masak-anime-30s.shotsheet.json` ke folder project, lalu menulis ulang isi tiap
   shot sesuai **peran** di tabel bawah (langkah masak menu itu). Durasi, sudut, gerak dan transisi tidak diubah.
4. `batch_prompt.py` → satu pesan Gemini. Pengguna mengunggah gambarnya; Claude memberi nama, mengecek,
   menempatkan efek di gambar asli, menggerakkan (60 fps, `on: 1`), lalu `render.py`: foley masak, edit
   Remotion 60 fps dan script After Effects. Keempatnya wajib di setiap video.

## Aturan edit (jangan diubah)
1. **Hanya hard cut.** Tanpa flash, zoom, whip buatan atau dissolve, kecuali 2 tempat yang ditulis di tabel.
2. **Jump cut**: sudut kamera sama persis, waktunya meloncat (bahan masuk satu per satu).
3. **Tangga ukuran shot per fase:** wide (tempat/api) → medium (aksi) → macro (tekstur).
4. **Kamera diam**, dorongan pelan. Gerak kamera sungguhan hanya: geser pelan di macro (shot 17) dan naik ke
   sudut atas di akhir (23→24).
5. **Satu transisi lewat gerakan benda:** hasil masakan diangkat keluar frame (22), mendarat di meja (23).
6. **Ritme:** persiapan cepat 0,35-1,6 dtk per gambar; masak 1-3,3 dtk; satu shot wide panjang 3,3 dtk saat
   bahan pertama kena api.
7. **Suara:** tanpa narasi dan tanpa musik; suara masak saja. Bunyi paling keras: korek/api menyala (±11,5 dtk)
   dan desis/tuang (18-20 dtk).
8. **Hook Reels:** 0,5 detik pertama = kilasan hidangan jadi (shot 24, gambar pengguna), lalu langsung shot 1.
   Diambil dari shot 1, jadi durasi dan waktu cut lain tetap.
9. **Watermark:** nama akun `FDANmfryu` di setiap video, kiri atas (di luar tombol Reels dan area caption),
   putih 82 % dengan bayangan halus.
10. **Gambar:** anime lukis tangan, cat air dan gouache, hangat, kilap di makanan, uap terlihat. Tangan si koki
   (lengan sesuai baju karakter), wajah hanya di shot 10, 11, 26. 9:16, tanpa teks.

**Catatan isi mangkuk:** tampilan hidangan di gambar pengguna (shot 24) boleh berbeda dari langkah masak
(shot 17-22). Perubahannya selalu disembunyikan di whip 22→23 (mangkuk diangkat keluar frame), jangan di cut
dengan framing sama. Supaya sama persis, tulis topping dan saus di shot 17-22 dari gambar pengguna.

## Peran setiap shot
| Shot | Detik | Peran (isi dengan menu baru) | Sudut | Gerak / transisi |
|---|---|---|---|---|
| 01 | 0,00-1,10 | HOOK: bahan utama mentah di tangan (dicuci/dipegang) | POV ke bawah | push_in / cut |
| 02 | 1,10-2,00 | jump cut: bahan utama dibersihkan atau dibumbui garam/jeruk | sama dengan 01 | still / cut |
| 03 | 2,00-2,60 | insert: dikeringkan, ditepuk, dipegang dekat | close-up | still / cut |
| 04 | 2,60-4,20 | dipotong di talenan (2 gambar bergantian) | samping rendah | push_in / cut |
| 05-07 | 4,20-5,25 | 3 jump cut: bumbu masuk mangkuk satu per satu | top-down | still / cut |
| 08 | 5,25-6,50 | bumbu diaduk (2 gambar bergantian) | top-down | still / cut |
| 09 | 6,50-8,00 | JANJI: bahan pucat dilumuri bumbu sampai berubah warna | macro | push_in / cut |
| 10-11 | 8,00-10,30 | KARAKTER wide: menyiapkan api/kompor, lalu jump cut | wide | still / cut |
| 12 | 10,30-11,50 | korek dinyalakan (bunyi paling keras) | MCU | still / cut |
| 13 | 11,50-12,20 | api menyala | close-up | push_in / cut |
| 14 | 12,20-15,50 | wide panjang: bahan pertama kena api, uap meledak (3 gambar) | wide | still / cut |
| 15 | 15,50-16,90 | diaduk/dibalik (2 gambar bergantian) | medium | still / cut |
| 16 | 16,90-18,00 | jump cut: bahan kedua masuk (mi, nasi, sayur) | sama dengan 15 | still / cut |
| 17 | 18,00-19,70 | MACRO: tekstur berubah jadi matang mengilap (janji ditepati) | macro | pan_right / cut |
| 18 | 19,70-20,70 | tuang dari atas (minyak, kuah, saus) | top-down macro | still / cut |
| 19 | 20,70-21,70 | disusun di wadah saji (2 gambar) | MCU | still / cut |
| 20 | 21,70-22,60 | jump cut: topping utama di atasnya | sama dengan 19 | still / cut |
| 21 | 22,60-23,80 | garnish jatuh | sama dengan 19 | still / cut |
| 22 | 23,80-24,50 | wadah diangkat keluar frame ke atas | sama dengan 19 | tilt_up / **whip** |
| 23 | 24,50-26,50 | wadah mendarat di meja, minuman/pelengkap masuk | sudut rendah | still / **morph** |
| 24 | 26,50-27,70 | **gambar pengguna** (hero shot) | 45° tinggi | pull_out / cut |
| 25 | 27,70-29,20 | sama dengan 24: tangan mengambil sendok/sumpit | sama dengan 24 | push_in / cut |
| 26 | 29,20-30,80 | KARAKTER: suapan pertama, lalu mengedip ke kamera | eye level MCU | push_in / cut |

Tanpa karakter: 10-11 jadi tangan menyusun arang/kayu (wide tetap), 26 jadi close-up suapan (setengah wajah
bawah, tanpa mata). Menu tanpa api (minuman, salad): 10-14 jadi langkah paling "ramai" menu itu (blender, kocok,
tuang es), aturannya sama: wide, korek → bunyi keras, wide panjang 3,3 dtk.
