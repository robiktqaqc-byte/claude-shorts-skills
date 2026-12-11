---
name: anime-smooth-video
description: Gabungkan gambar (mis. 30 gambar dari Gemini) jadi satu video vertikal SINEMATIK dengan gaya anime lukis tangan (painted-anime, cat air, hangat, cozy) yang selalu sama di setiap video. Wajib sinematografi - satu gerakan kamera per shot (push-in ke subjek, pull-out reveal, pan, tilt, dolly diagonal, orbit, crash zoom di payoff), titik fokus otomatis, depth of field, handheld halus, punch-in di cut, transisi bermotif (cut keras di hook, whip pan, zoom-through, morph optical flow dalam satu adegan, dissolve hangat, flash ke payoff), ritme hook-cepat payoff-lama, efek suara per gambar dari cue (sfxCue) + musik orisinal hangat, nama akun di setiap video. Claude jadi sutradara - storyboard + plan per gambar yang bisa diedit. Hasil MP4 + script After Effects yang membangun comp yang sama. Pakai saat user minta "gabung gambar jadi video", "foto jadi video smooth/sinematik", "transisi halus", "video anime dari gambar", "gaya anime lukis", "anime cat air", "export After Effects", atau mengirim folder/zip gambar untuk dijadikan video.
---

# Anime smooth video: gambar → video sinematik, tampilan selalu sama

User membuat gambarnya sendiri (Gemini, Flow, dll.). Skill ini menggabungkannya jadi video. **Sinematografi wajib**:
video tidak boleh terasa seperti slideshow datar. Kamu adalah **sutradara**: rencana otomatis adalah draf, kamu yang
memeriksa dan memperbaikinya sebelum render.

**Konsistensi:** semua tampilan dikunci di `preset.json` (`painted-anime`): ritme, aturan transisi, daftar gerakan
kamera, zoom maksimum, depth of field, handheld, grade, loudness. Ubah **hanya** kalau user ingin tampilan rumahnya
berubah untuk semua video, dan sebutkan nilai lama → baru. Untuk satu video, edit plan-nya.

Setup (sekali): ffmpeg di PATH, lalu `pip install opencv-python-headless numpy pillow`.
Script ada di `~/.claude/skills/anime-smooth-video/scripts/` (`<S>` di bawah).

## Bahasa kamera (otomatis, dari preset)
- **Shot** = gambar berurutan dari adegan yang sama (sudut kamera sama). Satu shot = **satu gerakan kamera
  berkelanjutan**; gambar di dalamnya **morph** (optical flow), jadi aksinya hidup sementara kamera terus bergerak.
- **Gerakan:** `push_in` (masuk ke fokus), `pull_out` (reveal), `pan_left/right`, `tilt_up/down`, `push_pan` (dolly
  diagonal ke fokus), `orbit` (pan + sedikit roll), `crash_in` (zoom cepat lalu melambat), `drift`.
  Hook = `pull_out` (reveal bahan), payoff = `crash_in`, shot panjang (3+ gambar) = `push_in`/`push_pan`, sisanya
  bergiliran supaya arah tidak sama dua kali berturut-turut.
- **Fokus** `[x, y]` (0-1): titik yang dituju kamera dan tetap tajam; sekitarnya kabur (depth of field), makin kabur
  saat push-in. Dicari otomatis dari detail + gerakan, dijauhkan dari area UI Reels.
- **Transisi antar shot:** `cut` keras (dengan punch-in) selama 3 detik pertama; `whip` setelah pan (searah pan);
  `flash` masuk ke payoff; sisanya bergiliran `cut` → `dissolve` → `zoom` (zoom-through ke fokus).
- **Ritme:** hook 0,65 dtk, gambar biasa 0,5 dtk, sebelum payoff 0,75 dtk, payoff 1,4 dtk (30 gambar ≈ 16 dtk).
- **Hidup:** handheld mikro di setiap frame, grade hangat + glow + vignette + grain.

## Alur

1. **Gambar** dalam satu folder, urut nama (`01.png` ... atau `frame_01.webp` ...). Zip dari user: ekstrak ke folder
   kerja sendiri. Ukuran bebas (di-crop 9:16 dari tengah).
2. **Draf plan + storyboard** (beberapa detik, tanpa render):
   ```
   python <S>/smooth_video.py <frames> --check-only --out <project>/out/<slug>.mp4
   ```
   Menulis `<slug>_plan.json` dan `<slug>_storyboard.jpg` (tiap gambar: nomor, shot, gerakan, durasi, transisi,
   lingkaran merah = fokus). Kalau paket user berisi manifest dengan data kamera per frame (`scaleFrom`,
   `translateX`, `crossfadeFrames`), boleh dipakai: `--plan manifest.json`.
3. **Sutradarai (wajib).** Lihat storyboard-nya, lalu perbaiki `<slug>_plan.json` (simpan sebagai
   `<slug>_plan_director.json`):
   - **Fokus** yang salah (di latar, bukan di subjek/aksi): pindahkan ke telur, sendok, tangan, mi.
   - **Shot**: gambar dengan sudut sama tapi terpisah → beri nomor shot yang sama (jadi morph + satu gerakan).
     Gambar beda sudut dalam satu shot → pisahkan.
   - **Gerakan** yang tidak cocok dengan isi: menuang/jatuh → `tilt_down`; mengangkat → `tilt_up`; detail kecil →
     `push_in`; ruangan/meja penuh → `pull_out` atau `pan`; momen paling memuaskan → `crash_in`.
   - **Transisi**: maksimal sekitar 4 `whip` dan 3 `zoom` per 15 dtk; `flash` hanya sekali (ke payoff).
   - **Durasi**: momen kunci boleh 0,7-1,0 dtk, langkah kecil 0,4 dtk. Total untuk Reels 12-20 dtk.
   Tulis singkat ke user apa yang kamu ubah dan kenapa.
4. **Render:**
   ```
   python <S>/smooth_video.py <frames> --plan <project>/out/<slug>_plan_director.json --out <project>/out/<slug>.mp4 --ae
   ```
   `--music <file>` (fade, -14 LUFS), `--loop` (gambar terakhir kembali ke pertama), `--no-grade`,
   `--duration <dtk>` (hanya untuk plan otomatis), `--handle @nama` (nama akun; defaultnya `handle.text` di preset).
   Sekitar 3-4 dtk render per detik video.
5. **Suara (wajib untuk hasil final):**
   ```
   python <S>/sound.py <project>/out/<slug>.mp4 <project>/out/<slug>_timeline.json --out <project>/out/<slug>_final.mp4
   ```
   - **Efek suara per gambar** dari field `sfx` di plan (satu cue berupa kata-kata, mis. `egg_crack_shell_drop`,
     `intense_crispy_egg_sizzle`), atau dari manifest paket: `--cues manifest.json` (field `sfxCue`). Tanpa cue,
     tulis sendiri `sfx` untuk setiap gambar di plan sutradara (apa yang terdengar di gambar itu). Kata yang dikenal:
     birds, ambience, tear/foil, chop/knife, settle, place, pour, drip, click, simmer/boil, splash, plop/drop, stir/
     toss/gather, whoosh/lift, steam/hiss, drain, sizzle/oil, shimmer/glisten, crack, crunch, sprinkle, slide/landing,
     clink/ice, chime/bell, tap, ooze/burst.
   - **Transisi** otomatis: whoosh di whip, whoosh naik di zoom-through, shimmer di flash, riser ke payoff.
   - **Musik** orisinal (dibuat di sini, bebas lisensi): piano lembut, string hangat, lonceng saat payoff,
     progresi F-G-Em-Am. `--music <file>` untuk lagu user, `--music-db` untuk keras-pelan musik.
   - -14 LUFS. Stem `sfx.wav`, `music.wav`, `mix.wav` di `<slug>_final_stems/`.
   Claude tidak bisa mendengar: cek dengan spektrogram (`showspectrumpic`) dan level per stem, dan minta user
   mendengarkan.
6. **QA sebelum lapor (wajib):**
   ```
   ffmpeg -i <slug>.mp4 -vf "fps=2,scale=180:-1,tile=11x3" -frames:v 1 qa_timeline.jpg
   ```
   Lihat juga 2-3 frame tepat di tengah transisi (waktunya di `<slug>_timeline.json`: `end - x/2`). Cek: framing
   berubah dari shot ke shot (tidak datar), fokus tajam di subjek, tidak ada bayangan ganda yang aneh, payoff
   mendapat zoom. Perbaiki plan dan render ulang kalau perlu.
7. **Kirim:** `<slug>_final.mp4` dari `sound.py` **sudah dikompres** untuk upload: resolusi dan fps tetap
   (1080x1920, 30 fps), ukurannya sekitar 4x lebih kecil (16 dtk ≈ 10 MB), H.264 + AAC, kualitas praktis sama
   (cek: SSIM terhadap master ≥ 0,95, lihat crop 100 %). Jangan pernah menurunkan resolusi untuk mengecilkan file.
   - `--hevc` di `sound.py`: H.265, sekitar 30 % lebih kecil lagi (16 dtk ≈ 6,6 MB).
   - Batas ukuran pasti (mis. aplikasi chat): `python <S>/compress.py <slug>_final.mp4 --target-mb 8`.
   - `--keep-master` menyimpan juga versi kualitas penuh untuk diedit.
   Paket After Effects: satu folder berisi `<slug>_ae.jsx`, `frames/` (gambarnya), MP4 final dan stem audionya,
   di-zip. Buat `.jsx` dengan audionya:
   `python <S>/ae_export.py <slug>_timeline.json --rendered <slug>_final.mp4 --music <slug>_final_stems/mix.wav`.

## Simpan di Google Drive
Kalau `drive.folder` di `preset.json` terisi, setiap video final **wajib** disimpan ke folder Drive itu lewat
konektor Google Drive (user tidak perlu download dari chat):
1. Cari foldernya (`search_files`, `title contains '<nama>'`, `mimeType = 'application/vnd.google-apps.folder'`);
   kalau belum ada, buat di My Drive.
2. Upload dengan nama `<slug>_final_h264.mp4` / `<slug>_final_hevc.mp4`, `disableConversionToGoogleType: true`.
3. Konektor menerima sekitar 7,5 MB per file (`drive.max_upload_mb`). File yang lebih besar: upload versi HEVC
   (biasanya sudah di bawah batas); kalau versi H.264 juga diminta, buat salinan `compress.py --target-mb 7`
   (resolusi tetap) dan cek SSIM + crop 100 % dulu. Jangan diam-diam melewati file: sebutkan yang tidak terkirim.
4. Lapor dengan link file dan link foldernya.

## After Effects
`<slug>_ae.jsx` (*File > Scripts > Run Script File*) membangun comp yang sama: satu layer per gambar dengan gerakan
kamera shot-nya (keyframe position/scale/rotation, 10 per detik) + wiggle handheld, fade untuk morph/dissolve,
marker per transisi, adjustment layer GRADE, layer VIGNETTE, layer teks HANDLE (nama akun), audio, dan MP4 render sebagai layer REFERENCE yang
dimatikan (berisi morph, whip, zoom-through dan depth of field asli). Script mencari gambar di path aslinya, lalu di
sebelah `.jsx` dan di `frames/`. Buat ulang dari timeline: `python <S>/ae_export.py <slug>_timeline.json --rendered <slug>.mp4`.

## Nama akun
`handle.text` di `preset.json` (mis. `@namaakun`) muncul di setiap video, di kiri atas zona aman Reels (di bawah UI
atas), putih dengan bayangan lembut. Kosong = tanpa nama. Kalau kosong dan user punya akun, tanyakan sekali lalu
simpan di preset salinan pribadinya (bukan di repo publik).

## Aturan
- Jangan render tanpa melihat storyboard dulu. Jangan lapor tanpa QA timeline.
- Satu tampilan untuk semua video; jangan ubah preset tanpa diminta.
- Gambar yang beda gaya (foto realistis di antara gambar lukis) merusak konsistensi: beri tahu user.
- Di file yang masuk repo publik, sebut gayanya `painted-anime`/anime lukis tangan, bukan nama studio.

## File
- `README.md`: konsep dan cara kerja lengkap (untuk manusia).
- `preset.json`: tampilan dan bahasa kamera rumah (dikunci).
- `scripts/smooth_video.py`: gambar → plan + storyboard → MP4 + timeline (+ `.jsx` dengan `--ae`).
- `scripts/sound.py`: efek suara per cue + suara transisi + musik orisinal → MP4 final + stem.
- `scripts/compress.py`: kompres untuk upload tanpa mengubah resolusi (`--hevc`, `--target-mb`).
- `scripts/ae_export.py`: timeline → script After Effects.
