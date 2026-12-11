---
name: flow-image-to-video
description: Satu gambar jadi klip video AI pendek (3-8 detik) lewat Google Flow (Veo / Omni) dengan kredit sesedikit mungkin. Claude membaca gambarnya, memotongnya ke rasio video (9:16 Reels/Shorts atau 16:9) di sekitar subjek, menulis satu prompt siap salin-tempel (gaya dikunci, satu aksi, satu gerakan kamera, audio, daftar larangan), memberi pengaturan Flow yang paling hemat, dan memperbaiki hasil gagal dengan mengubah satu hal saja. Pakai saat user mengirim SATU gambar dan minta "jadikan video", "gambar ke video", "image to video", "prompt Veo", "prompt Flow", "animasikan gambar ini", "versi 9:16", atau mengeluh kredit/kuota Flow atau Gemini boros. Bukan untuk: menggabungkan banyak gambar jadi satu video (anime-smooth-video), atau membedah video referensi (video-maker).
---

# Flow image to video: satu gambar → satu klip, sekali generate

Claude tidak punya model video. Pembagian kerjanya:
- **Flow (berbayar kredit):** hanya gerakan AI.
- **Claude (gratis):** baca gambar, potong frame, tulis prompt, atur Flow, lalu potong, gabung, beri teks dan suara.

Tujuan: hasil yang bisa dipakai di **percobaan pertama**. Setiap generate ulang adalah kredit yang terbuang.

Script: `scripts/prep_frame.py` di folder skill ini (`<S>` di bawah). Butuh `pip install pillow`; ffmpeg untuk langkah 6.

## 1. Baca gambar dulu
Catat sebelum menulis apa pun:
- subjek dan **titik fokus** (sebagai pecahan x,y gambar, mis. `0.48,0.5`);
- gaya gambar (cat air, anime, foto, 3D) yang harus dikunci;
- **satu** hal yang paling wajar bergerak (uap, mi terangkat, rambut, air, daun) dan elemen kecil sekitarnya;
- rasio gambar vs rasio yang diminta.

Tanyakan hanya bila tujuannya tidak jelas (Reels 9:16 atau YouTube 16:9, durasi). Default: 9:16, 3 detik.

## 2. Siapkan frame (bila rasio berbeda)
Jangan pernah mengunggah gambar 16:9 untuk video 9:16 (atau sebaliknya): Flow akan mengarang bagian yang hilang,
dan di situlah hasil aneh paling sering muncul. Potong dulu di sekitar subjek:

```
python <S>/prep_frame.py gambar.jpg --aspect 9:16 --focus 0.48,0.5
```

Lihat hasilnya: subjek utuh, tidak terpotong di bagian penting. Geser `--focus` bila perlu. Kirim file itu ke user
dan bilang: unggah **ini** ke Flow sebagai Frame, bukan gambar aslinya.

## 3. Tulis satu prompt (bahasa Inggris, satu blok untuk disalin)
Veo paling akurat dengan bahasa Inggris. Penjelasan ke user tetap bahasa Indonesia. Urutan tetap:

```
Animate this [vertical] [style] illustration, keeping the [style details] exactly as in the image.

Action (starts immediately): [SATU aksi utama, pelan dan kecil, dari elemen yang memang ada di gambar].

Ambient motion: [2-3 gerakan kecil: uap, partikel cahaya, daun, kain].

Camera: [SATU gerakan: very slow push-in / tilt up / pan], steady, no cuts. [Subjek] always stays inside the frame.

Lighting: [cahaya yang sudah ada di gambar].

Audio: [suasana yang cocok]. No music, no voices.

Keep [objek penting] unchanged. No hands appearing, no new objects, no text, no morphing of [subjek], no [gaya lain].
```

Aturan:
- **Aksi mulai di detik 0** ("starts immediately"). Klip 3 detik tidak punya waktu untuk pembukaan.
- **Satu aksi + satu gerakan kamera.** Banyak perintah sekaligus adalah penyebab gagal nomor satu.
- Gerakan **kecil dan pelan** ("a little", "gently", "slowly"). Gerakan besar merusak bentuk objek.
- Hanya gerakkan yang **sudah ada** di gambar. Jangan minta tangan, orang atau objek baru.
- 9:16: utamakan **tilt up/down** atau push-in yang mengikuti subjek vertikal; sebut "vertical framing".
- Gaya cat air/anime: selalu tulis "no realistic or 3D style" agar tidak berubah jadi foto.
- Musik ditambahkan belakangan (gratis), jadi di prompt: "No music, no voices".

## 4. Pengaturan Flow paling hemat
Flow di browser HP: flow.google.com → proyek → kotak prompt → panel pengaturan. Menu berubah-ubah; bila user
bingung, minta screenshot dan tunjuk tombolnya. Yang dikenal per 2026-12:

| Pengaturan | Pilih | Alasan |
|---|---|---|
| Gambar / Video | **Video** | |
| Frame / Bahan | **Frame** | gambar jadi frame pertama (gambar ke video) |
| Rasio | sama dengan frame dari langkah 2 | tidak ada bagian yang dikarang |
| Model | yang **termurah** (Lite / Flash / Fast); hindari Pro / Quality | kredit |
| Resolusi | **360p** untuk uji gerakan, **720p** untuk final | kredit |
| Durasi | tepat durasi yang dibutuhkan (mis. **3 Dtk**) | tidak perlu dipotong, kredit lebih kecil |
| Jumlah | **x1** | x2 = kredit dua kali lipat |

Suruh user membaca baris "Pembuatan akan menggunakan N kredit" sebelum menekan panah. Aplikasi Gemini tidak bisa
memilih model atau durasi, jadi untuk hemat selalu arahkan ke Flow.

## 5. Bila gagal: ubah SATU hal
| Masalah | Ubah |
|---|---|
| Subjek berubah bentuk / meleleh | hapus aksi utama, sisakan ambient motion saja (paling aman) |
| Gerakan terlalu sedikit | "very slow" → "slow", atau tambah satu kata kerja pada aksi |
| Gaya berubah jadi realistis | ulangi gaya di kalimat pertama dan larangan terakhir |
| Muncul tangan / objek baru | tambahkan nama objek itu di daftar "No ..." |
| Subjek keluar frame | ganti gerakan kamera jadi "static camera" |

Jangan pernah mengubah dua hal sekaligus: kalau berhasil, kita tidak tahu yang mana yang memperbaiki.

## 6. Bedah klip yang jadi sebelum dipakai (gratis, di sini)
Klip dari Flow sering bagus di awal lalu rusak di akhir. Lihat dulu, jangan langsung dipakai utuh:

```
ffprobe -v error -show_entries format=duration:stream=width,height,r_frame_rate -of compact in.mp4
ffmpeg -v error -y -i in.mp4 -vf "fps=2,scale=270:-2,tile=8x2" -frames:v 1 sheet.jpg
ffmpeg -hide_banner -i in.mp4 -af ebur128 -f null - 2>&1 | grep -E "^\s+I:" | tail -1
```

Periksa di `sheet.jpg`: gaya tetap, subjek tidak meleleh, objek tidak hilang atau melayang, aksi tidak berulang.
Laporkan ke user per detik (mis. "0-4 dtk bagus, 5 dtk sumpit keluar frame, 7 dtk mi melayang lalu hilang") dan
ambil potongan terbaik. Pelajaran dari klip nyata (cat air, 8 dtk, 9:16, 2026-12):
- **Detik 0-4 paling stabil**; setelah ~5 dtk model mulai mengarang (objek keluar frame, mi melayang tanpa
  sumpit lalu lenyap). Untuk klip 3 detik, ambil dari awal. Kalau Flow hanya memberi 8 dtk, tetap potong.
- Gerakan "lift" diulang model (angkat, turun, angkat). Untuk loop Reels itu justru berguna.
- **Suara Flow pelan** (klip ini -23 LUFS). Naikkan ke standar Reels -14 LUFS saat memotong:

```
ffmpeg -i in.mp4 -t 3 -af "loudnorm=I=-14:TP=-1.5:LRA=11,afade=t=out:st=2.7:d=0.3" -c:v libx264 -crf 18 -pix_fmt yuv420p -c:a aac -b:a 192k out.mp4
```

Kalau bagian rusaknya muncul sebelum durasi yang dibutuhkan, jangan generate ulang dengan prompt yang sama:
pakai tabel di langkah 5 (biasanya: kurangi aksi, "static camera").

## 7. Setelah klip bersih
- Gabung beberapa klip jadi satu Reels: skill `anime-smooth-video` (transisi sinematik) atau `video-maker`
  (`assemble.py`, `finish.py` untuk suara dan musik).
- Teks yang ikut suara: skill `captions`.

## Aturan
- Gambar dan video user tetap di folder proyek user, tidak pernah di-commit ke repo ini.
- Jangan menyebut harga atau kuota sebagai fakta tanpa melihat layar user; harga Flow sering berubah.
- Nama gaya dengan deskripsi (`watercolor`, `painted-anime`), bukan nama studio atau judul film.
