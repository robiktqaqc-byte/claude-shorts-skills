---
name: reels-asmr-15
description: Reels/Shorts masak ASMR 15 detik bergaya cat air anime dengan karakter, latar dan suasana yang sama di setiap video. Dua mode. (A) Video baru - Claude menulis shot sheet 14 shot dengan hook di detik 0 (irisan atau momen paling menggiurkan), prompt Gemini per gambar yang melampirkan lembar karakter dan gambar latar yang sama, prompt Veo untuk hook 3 detik, lalu menggerakkan gambar tanpa AI video (api, asap, sizzle, uap, tetesan) dan menyelesaikannya jadi ASMR murni (tanpa musik, whoosh, denting) dengan nama akun dan ukuran file sekitar 11 MB. (B) Potong ulang - video lama 30 detik jadi 15 detik yang lebih cepat dengan hook baru dan suara ASMR. Termasuk caption dan hashtag untuk penonton seluruh dunia. Pakai saat user minta "video Reels 15 detik", "video masak ASMR", "seperti video picanha/mie ayam", "template konten", "prompt Gemini dengan karakter yang sama", "potong jadi 15 detik", atau menyebut menu baru untuk akun masak animenya. Bukan untuk: membedah video orang lain (video-maker mode A), satu gambar jadi klip saja (flow-image-to-video).
---

# Reels ASMR 15 detik (cat air anime, satu dunia)

Satu format yang terbukti, diulang dengan menu berbeda: **hook paling menggiurkan di detik 0, langkah cepat di
tengah, api di detik 4-5, payoff bergerak di akhir, hanya suara masak.** Karakter, meja merah, jendela kebun, dapur
kayu dan anglo selalu sama, sehingga akun dikenali dari satu frame.

Skill ini merangkai skill lain di repo ini: `video-maker` (shot sheet, prompt, assemble), `anime-cel-motion`
(gerak tanpa AI video) dan `flow-image-to-video` (hook Veo). Script di `scripts/` (`<R>` di bawah); video-maker di
`<S>`, anime-cel-motion di `<C>`.

Setup: ffmpeg di PATH; `pip install pillow numpy "opencv-python-headless<5"` (cel_render.py gagal di OpenCV 5.x:
`putText` assertion).

## Aturan
- **Nama akun pengguna tidak pernah ditulis di repo ini**, di commit, atau di file publik mana pun. Nama hanya
  diberikan saat menjalankan (`--handle`). Bila pengguna minta dirahasiakan, jangan sebut di luar percakapan.
- Gambar, video dan gambar referensi pengguna tetap di folder proyek atau aset pengguna, tidak di repo ini.
- Gaya disebut dengan deskripsi (`hand-painted anime watercolor`), bukan nama studio atau judul.
- Tanyakan dulu: gambar dibuat pengguna di Gemini (prompt saja) atau sudah ada. Jangan membuat gambar sendiri.
- **Karakter wajib sama di setiap konten.** Setiap prompt yang memuat karakter atau tangannya melampirkan lembar
  karakter (`refs_prompts.py` melakukannya), dan setiap gambar yang masuk dicek dengan daftar cek di
  `references/character-consistency.md` sebelum dianimasikan. Gambar dengan karakter yang beda dibuat ulang, tidak
  dipakai. Nama karakter, seperti nama akun, tidak ditulis di repo ini.

## Dunia yang terkunci (wajib)
Karakter dan latar tidak cukup dijaga dengan teks. Dunia setiap kreator disimpan sebagai **template terkunci di
repo privat miliknya** (`<WORLD_DIR>`): `world.json` (gaya, karakter, latar, `handle` nama akun, daftar gambar
referensi dengan sha256) dan `refs/character.png` (karakter) serta `refs/kitchen.png` (satu dapur rumah dengan meja merah dan es teh).
- `refs_prompts.py --world <WORLD_DIR>` **berhenti** bila gambar referensi wajib (`"required": true`) hilang atau
  bukan file yang dikunci (sha256 beda). Tanpa dunia yang lolos, tidak ada prompt.
- Cek di awal setiap video: `python <R>/refs_prompts.py --world <WORLD_DIR> --check`.
- Gambar referensi baru (mis. latar pertama kali dibuat): cek dengan pengguna, salin ke `<WORLD_DIR>/refs/`, lalu
  `--lock` dan commit di repo privat itu. Jangan mengunci ulang tanpa permintaan pengguna.
- Bila repo privat belum ada di sesi, minta pengguna menambahkannya (atau tambahkan dengan izinnya). Jangan membuat
  prompt dengan `templates/world.json` publik untuk akun yang punya dunia terkunci; file publik itu hanya contoh.
- Nama akun diambil dari dunia: `asmr_finish.py ... --world <WORLD_DIR>`.
- Benda wajib di setiap adegan meja atau makan (mis. es teh) ditulis sebagai aturan `always` di `world.json`;
  `refs_prompts.py` menambahkannya ke prompt yang cocok. Saat cek gambar, benda itu harus ada.

Membuat dunia baru (sekali per kreator): salin `templates/world.json` ke repo privat, isi `handle`, buat lembar
karakter dan latar (`references/character-consistency.md`), set `"required": true` pada karakter, jalankan
`--lock`. Ringkasnya, konsistensi datang dari tiga lapis: teks karakter yang tidak pernah ditulis ulang, gambar
referensi terkunci yang dilampirkan otomatis, dan `01a` sebagai style anchor setiap video.

## Mode A: video baru dari menu
1. **Menu, hook, payoff.** Hook = momen yang membuat orang berhenti (irisan memperlihatkan bagian dalam, mi
   diangkat, keju ditarik). Payoff = gigitan karakter yang berhenti saat masih mengunyah. Promise di tengah = satu
   perubahan masak yang terlihat (lemak menguning, kecap mengkilap).
2. **Shot sheet.** Salin `templates/picanha.shotsheet.json` ke `<project>/shotsheet.json` lalu ganti menunya.
   Pola 14 shot, sekitar 15 detik:
   | Shot | Detik | Isi |
   |---|---|---|
   | 01 | 0-2 | HOOK, klip Veo dari gambar hook (atau cel dengan uap dan kilau) |
   | 02-04 | 2-4 | bahan dibanting atau dibuka, dipotong atau disayat, dibumbui (0,6-0,7 dtk, 4 cut di 3 dtk pertama) |
   | 05 | 4-5 | anglo menyala (api, bara, heat haze) |
   | 06-07 | 5-8 | bahan masuk api (flare-up, sizzle), lalu perubahan warna (`tween: cook`) |
   | 08-10 | 8-10 | dibalik atau diaduk, saus dicincang, dituang |
   | 11-12 | 10-12 | istirahat atau disajikan, lalu `flash` ke irisan atau momen buka |
   | 13 | 12-13,5 | PAYOFF saus disiram, diangkat garpu atau sumpit |
   | 14 | 13,5-15 | PAYOFF karakter menggigit, mata terpejam lalu berkedip, video berhenti di sini |
   Setiap shot punya blok `cel` (lihat anime-cel-motion). Salin `style` dan `continuity` dari `world.json`.
   Gambar kedua ("b") hanya bila perubahannya terlihat (matang, dibalik, irisan terbuka, gigitan): pasangan yang
   nyaris sama tidak menambah gerak, gerak datang dari efek. Template: 18 gambar. Region efek di template sudah pas
   untuk komposisi dapur terkunci; pertahankan bila komposisinya mirip. Isi `caption` (lihat `references/caption.md`).
3. **Prompt.**
   ```
   python <S>/build_prompts.py <project>/shotsheet.json --frames <project>/frames
   python <R>/refs_prompts.py <project>/PROMPTS.md --world <WORLD_DIR>
   python <R>/gemini_pack.py <project>/PROMPTS.md --world <WORLD_DIR> --out <project>/gemini_pack.zip
   ```
   Perbaiki setiap WARN atau jelaskan (hook 2 dtk dari klip Veo boleh). **Kirim zip-nya, bukan hanya teks.** Zip itu
   diunggah utuh ke Gemini: `GEMINI_INSTRUCTIONS.txt` berisi gambar referensi (`lampiran/`), aturan gaya dan
   karakter, lalu semua gambar berurutan; pengguna cukup mengetik "next" (atau "redo ..."). `00_BACA.txt` memuat
   kalimat yang diketik. Chat baru sekali di tengah (zip plus 01a) supaya gaya tidak melenceng. Bila Gemini tidak
   bisa membuka gambar di zip: unggah instruksi dan gambar referensinya sebagai file biasa, atau pakai `CHAT.txt`
   (pesan untuk ditempel satu per satu). Ini bagian paling lama bagi pengguna, jadi jangan
   kembali ke satu chat per gambar kecuali diminta (`--mode folders`). Jangan menunggu cek 01a kecuali pengguna
   minta; daftar cek ada di `CHAT.txt`.
4. **Hook Veo (opsional, disarankan).** `references/hook-veo.md`: satu prompt, simpan sebagai `frames/01.mp4`,
   atur `clip_start`/`clip_speed` (`reel_build.py` melewati `cel` shot yang punya klip), hapus tanda bintang Gemini dengan `delogo`.
5. **Cek gambar** dari pengguna (zip, Drive atau satu per satu) dalam satu lembar kontak, berdampingan dengan lembar
   karakter: gaya sama, karakter lolos daftar cek (rambut cepak, kacamata persegi, kumis tipis, jaket hijau zaitun),
   gambar "b" berbingkai sama dengan "a". Gambar "b" yang salah: pakai "a" saja dan tambah efek. Pasangan dengan
   gerakan besar (garpu terangkat): `"tween": "hold"`, dipotong seperti anime.
6. **Region, gerak, rakit, ASMR, QA: satu perintah** (sekitar 2,5 menit):
   ```
   python <R>/reel_build.py <project> --world <WORLD_DIR> --regions   # hanya review_regions.jpg
   python <R>/reel_build.py <project> --world <WORLD_DIR>             # semua langkah
   ```
   Lihat `out/review_regions.jpg` **satu kali** dan pindahkan hanya region yang meleset (api di bawah panggangan,
   bukan di badan anglo; jangan menutupi tangan). Lalu jalankan semua langkah dan lihat `out/review_motion.jpg`
   serta `qa/contact_sheet.jpg`: hook di frame pertama, api sebelum detik 5, frame terakhir adalah gigitan.
   Script mencetak WARN untuk durasi, volume (-14 LUFS), ukuran dan api yang terlambat. Setelah perubahan kecil,
   mulai dari langkah yang berubah (`--from assemble`, `--from finish`).
   Isinya sama dengan menjalankan `cel_render.py`, `assemble.py`, `asmr_finish.py` dan `reverse_short.py` satu per
   satu. Suara: tanpa musik, whoosh atau denting; foley dipilih dari kata di setiap shot (sizzle, fire, knife, pour,
   water, boil, salt, spoon, chopsticks, slurp, steam), dengan suara ruangan dan kretek arang di bawahnya, plus suara
   asli klip Veo. Jangan pakai `finish.py` video-maker untuk format ini.
7. **Caption dan hashtag**: `reel_build.py` menulis `CAPTION.txt` dari `caption` di shot sheet
   (`references/caption.md`).

## Mode B: potong ulang video lama jadi 15 detik
1. Bedah dulu (`<S>/reverse_short.py <video> --no-whisper`): cari momen paling menggiurkan yang bergerak untuk
   hook, dan bagian lambat yang dibuang (menyusun arang, cuci panjang, hasil jadi yang diam lama).
2. Tulis daftar potongan seperti `templates/recut.example.json`: hook dulu, langkah dipercepat sampai di bawah 1 dtk,
   akhir di gigitan. Video AI sering berubah bentuk di antara langkah: cari detik persis langkah dimulai
   (`ffmpeg -ss <t> -t 1 -i v.mp4 -vf "fps=10,scale=100:-2,tile=10x1" -frames:v 1 s.jpg`).
3. ```
   python <R>/recut.py <video> cuts.json --out <project>/recut.mp4 --strip
   python <R>/asmr_finish.py <project>/recut.mp4 <project>/recut.shots.json --target-mb 11 --out <project>/final.mp4
   ```
   Tambah `--handle` hanya bila video lama belum memuat nama akun. Label setiap potongan = kata pemicu suara.

## Pelajaran dari video yang sudah jadi
- Video 30 dtk dengan persiapan pelan di awal dan hasil jadi yang diam 5 dtk di akhir: penonton pergi. 15 dtk dengan
  hook di detik 0 dan akhir yang bergerak lebih baik.
- Mangkuk di hook harus sama dengan mangkuk di akhir.
- Gemini kadang membuat gambar "b" yang sudah matang padahal seharusnya masih mentah: periksa sebelum animasi.
- Satu video dulu makan lebih dari 1 jam, sebagian besar di Gemini (20 chat, unggah ulang setiap gambar), dan
  07b, 09b dan 13b hampir sama dengan "a"-nya. Satu chat, 18 gambar dan `reel_build.py` memangkas itu.
- Speedlines di gambar dapur yang lebar muncul sebagai garis putih di atas frame: jangan dipakai di shot meja.
- Veo di Gemini memberi klip 8-10 dtk dengan suara pelan dan tanda bintang di pojok. Bagian awal biasanya stabil;
  pilih 2 dtk dengan aksi paling jelas.
- Foley dengan desis di atas 13 kHz hilang saat dikompres AAC (video terdengar lebih pelan dari ukurannya):
  `asmr_finish.py` memotongnya di 13 kHz sebelum mengukur.
- 11 MB cukup untuk 1080×1920 15 dtk. Facebook tetap mengompres ulang, jadi 35 MB tidak lebih bagus di Reels.

## File
- `templates/world.json`: contoh dunia (gaya, karakter, latar, referensi); dunia asli kreator ada di repo privatnya.
- `templates/picanha.shotsheet.json`: shot sheet 14 shot, 18 gambar, yang sudah jadi video, dengan region dan caption.
- `templates/recut.example.json`: contoh daftar potongan 30 jadi 15 detik.
- `references/character-consistency.md`: prompt lembar karakter dan latar, tips Gemini.
- `references/hook-veo.md`: prompt Veo hook 3 detik, Gemini vs Flow, membersihkan klip.
- `references/caption.md`: teks layar, caption global, hashtag, jam posting.
- `scripts/gemini_pack.py`: satu zip untuk Gemini (instruksi, gambar referensi, semua prompt) atau satu folder per gambar.
- `scripts/reel_build.py`: dari gambar Gemini sampai video final, QA dan caption dalam satu perintah.
- `scripts/refs_prompts.py`: cek dan kunci dunia (`--check`, `--lock`), lampirkan gambar referensi ke `PROMPTS.md`.
- `scripts/recut.py`: video lama jadi 15 detik dari daftar potongan.
- `scripts/asmr_finish.py`: foley ASMR, nama akun, -14 LUFS, kompres ke target MB.
