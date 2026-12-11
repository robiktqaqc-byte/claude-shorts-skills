---
name: anime-smooth-video
description: Gabungkan gambar (mis. 30 gambar dari Gemini) jadi satu video vertikal yang mengalir halus dengan gaya anime lukis tangan (painted-anime, cat air, hangat, cozy) yang SELALU sama di setiap video - morph optical flow antar gambar yang satu adegan, dissolve hangat antar adegan berbeda, kamera push-in pelan, grade hangat + glow + vignette + grain, musik opsional, plus script After Effects yang membangun comp yang sama untuk diedit. Pakai saat user minta "gabung gambar jadi video", "foto jadi video smooth", "transisi halus", "video anime dari gambar", "gaya anime lukis", "anime cat air", "slideshow anime", "export After Effects", atau mengirim folder gambar untuk dijadikan video.
---

# Anime smooth video: gambar → video halus, tampilan selalu sama

User membuat gambarnya sendiri (Gemini, Flow, dll.). Skill ini **hanya menggabungkan** gambar itu jadi video. Tidak
menulis prompt gambar kecuali diminta.

**Konsistensi:** semua tampilan dikunci di `preset.json` (`painted-anime`): durasi per gambar, transisi, kamera,
grade, glow, vignette, grain, loudness. Untuk satu video, pakai flag di command line. Ubah `preset.json` **hanya**
kalau user ingin tampilan rumahnya berubah untuk semua video berikutnya, dan sebutkan nilai lama → baru.

Setup (sekali): ffmpeg di PATH, lalu `pip install opencv-python-headless numpy pillow`.
Script ada di `~/.claude/skills/anime-smooth-video/scripts/` (`<S>` di bawah).

## Alur

1. **Kumpulkan gambar** dalam satu folder, `<project>/frames/`. Urutan = urutan nama (`01.png`, `02.png` ... `30.png`;
   `2` sebelum `10`). Kalau user mengirim gambar tanpa nama urut, beri nama sesuai urutan yang dia sebut. Ukuran
   bebas (di-crop ke 9:16 dari tengah), jadi subjek penting sebaiknya di tengah dan di atas 25 % bawah (UI Shorts).
2. **Cek dulu** (beberapa detik, tanpa render):
   ```
   python <S>/smooth_video.py <project>/frames --check-only
   ```
   Hasilnya: durasi, jumlah morph vs dissolve, dan WARN untuk pasangan yang loncatannya terlalu besar untuk morph.
   Laporkan ke user: "gambar X → Y loncat; tambah satu gambar di antaranya atau biarkan".
3. **Render:**
   ```
   python <S>/smooth_video.py <project>/frames --out <project>/out/<slug>.mp4 --ae
   ```
   - Durasi default = 0,5 dtk × jumlah gambar (30 gambar ≈ 15 dtk). `--duration 20` untuk panjang tertentu.
   - `--music <file>`: musik user, dipotong, fade in/out, -14 LUFS. Tanpa itu, video tanpa suara.
   - `--loop`: gambar terakhir mengalir kembali ke gambar pertama (loop mulus untuk Reels/Shorts).
   - `--transition morph|dissolve`: paksa satu jenis; default `auto` (morph untuk adegan sama, dissolve untuk beda).
   - `--no-grade`: tanpa grade, kalau user mau grading sendiri di After Effects.
   Kira-kira 4-5 dtk render per detik video.
4. **Hasil** di `<project>/out/`:
   - `<slug>.mp4`: video final 1080x1920, 30 fps.
   - `<slug>_timeline.json`: waktu setiap gambar dan jenis transisinya.
   - `<slug>_ae.jsx` (dengan `--ae`): di After Effects, *File > Scripts > Run Script File*. Membangun comp yang sama:
     satu layer per gambar dengan cross-fade ber-easing, null **CAMERA** (push-in + sway), adjustment layer
     **GRADE** (photo filter hangat, saturasi, glow, noise), layer **VIGNETTE**, marker per transisi, musik, dan
     MP4 hasil render sebagai layer **REFERENCE** yang dimatikan (berisi morph optical flow asli; nyalakan kalau
     mau pakai morph-nya). Script mencari gambar di path aslinya, lalu di sebelah `.jsx` dan di folder `frames/`
     di sebelahnya. Untuk dikirim ke PC lain: satu folder berisi `.jsx`, `frames/`, MP4 (dan musik), lalu zip.
5. **Cek sebelum lapor:** ambil 2-3 frame (`ffmpeg -ss <detik> -i <mp4> -frames:v 1 f.png`), satu di tengah transisi,
   dan lihat: tidak ada bayangan ganda yang aneh, subjek tidak terpotong. Kirim MP4 ke user, sebutkan jumlah
   gambar, durasi, transisi yang di-dissolve, dan WARN yang tersisa.

## Aturan tampilan (painted-anime)
- Satu tampilan untuk semua video: jangan ganti grade, kecepatan, atau jenis kamera per video tanpa diminta.
- Morph hanya bagus kalau dua gambar satu adegan dengan sudut kamera sama. Untuk gambar dari adegan berbeda, skill
  otomatis memakai dissolve hangat; jangan paksa `morph`.
- Gambar yang terlalu beda gaya (foto realistis di antara gambar lukis) merusak konsistensi: beri tahu user.
- Sebut gayanya sebagai `painted-anime`/anime lukis tangan, bukan nama studio, di file yang masuk repo publik.

## File
- `preset.json`: tampilan rumah yang dikunci (ubah hanya atas permintaan user).
- `scripts/smooth_video.py`: gambar → cek + MP4 + timeline (+ `.jsx` dengan `--ae`).
- `scripts/ae_export.py`: timeline → script After Effects (bisa dijalankan terpisah).
