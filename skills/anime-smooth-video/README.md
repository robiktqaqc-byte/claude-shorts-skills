# Anime smooth video

*English summary:* turns a folder of images (for example 30 Gemini images) into one cinematic vertical video in a
locked painted-anime look: a camera move per shot, auto focus with depth of field, motivated transitions, sound
effects per image, an original score, your account name, and an After Effects script that rebuilds the comp.
Everything is generated on your own PC; nothing to license. The docs below are in Indonesian.

Skill ini menggabungkan gambar buatanmu (Gemini, Flow, dll.) menjadi satu video vertikal 1080x1920 yang **sinematik**
dan **selalu sama tampilannya** dari video ke video. Bukan AI video generator: gerakan, transisi, suara dan musik
semuanya dihitung dan disintesis di komputermu (Python, OpenCV, numpy, ffmpeg).

Sudah dicoba pada paket 30 gambar resep mi goreng instan: 30 gambar menjadi 22 shot, 16 detik, render sekitar
1 menit, suara -14,5 LUFS.

## Konsep

1. **Gambar dari user, video dari skill.** Skill tidak membuat gambar. Gambar yang berurutan (satu langkah per
   gambar) memberi hasil paling halus.
2. **Sinematografi wajib, bukan slideshow.** Setiap shot punya satu gerakan kamera yang bermotif, kamera menuju titik
   fokus, ada depth of field dan handheld, dan transisi dipilih karena alasan (aksi, arah, momen), bukan acak.
3. **Claude adalah sutradara.** Skill membuat draf rencana per gambar dan storyboard; Claude wajib memeriksa dan
   memperbaikinya (fokus, pembagian shot, gerakan, transisi, durasi, cue suara) sebelum render, lalu memeriksa hasil
   render sebelum mengirim.
4. **Satu tampilan rumah.** Semua aturan (ritme, gerakan, transisi, depth of field, grade, loudness, nama akun)
   dikunci di [`preset.json`](preset.json), jadi setiap video konsisten. Diubah hanya kalau gaya rumahnya ingin diubah.
5. **Suara orisinal.** Efek suara dan musik disintesis di sini: tidak ada sampel, tidak ada lagu orang lain, aman
   dari klaim hak cipta.
6. **Bisa diedit lanjut.** Selain MP4, skill menulis script After Effects yang membangun comp yang sama, plus stem
   audio terpisah.

## Cara kerja

```
folder gambar ──► cek + draf plan + storyboard ──► Claude menyutradarai plan ──► render video ──► suara + kompres ──► QA ──► kirim
                  (smooth_video.py --check-only)    (<slug>_plan_director.json)   (smooth_video.py) (sound.py)              MP4 kecil + paket AE
```

1. **Analisis gambar** (`smooth_video.py --check-only`)
   - Setiap pasangan gambar dibandingkan dengan optical flow (OpenCV DIS). Kalau mirip (sudut kamera sama), keduanya
     masuk **satu shot**.
   - **Titik fokus** setiap gambar dicari dari detail (Laplacian) + gerakan antar gambar, dijauhkan dari area UI Reels.
   - Hasil: `<slug>_plan.json` (per gambar: shot, gerakan, fokus, transisi, durasi, cue suara) dan
     `<slug>_storyboard.jpg` (lingkaran merah = fokus).
2. **Penyutradaraan** (Claude): memperbaiki fokus yang salah, menggabung/memisah shot, memilih gerakan yang cocok
   dengan isi (menuang → tilt turun, detail kecil → push-in, momen puncak → crash zoom), membatasi whip/zoom, menulis
   cue suara per gambar.
3. **Render** (`smooth_video.py --plan ...`)
   - Kamera dihitung per frame: zoom, posisi, roll mengikuti gerakan shot + handheld mikro + punch-in setelah cut.
   - Di dalam shot gambar **morph** (keduanya di-warp searah gerakan lalu dibaur), jadi bentuknya bergerak, bukan
     berbayang.
   - Antar shot: cut, whip pan (geser + motion blur), zoom-through (masuk ke fokus + radial blur), dissolve hangat,
     flash.
   - Depth of field: area jauh dari fokus dikaburkan, makin kuat saat kamera mendorong masuk.
   - Grade di ffmpeg: hangat, saturasi, shadow terangkat, glow, vignette, grain. Nama akun digambar di zona aman.
   - Hasil: MP4, `<slug>_timeline.json` (waktu + kamera setiap gambar, 10 keyframe per detik), opsional `.jsx`.
4. **Suara** (`sound.py`): efek per cue, suara transisi, musik, mixing -14 LUFS, stem.
5. **Kompres untuk upload** (`compress.py`, otomatis di akhir `sound.py`): resolusi dan fps tetap, H.264 CRF 23
   dengan batas 4,5 Mb/s (setara yang dipakai Reels/Shorts/TikTok setelah upload), x264 `slow` + adaptive
   quantization, AAC 160 kb/s, faststart. Video 16 dtk turun dari ±45 MB ke ±10 MB (H.265: ±6,6 MB), SSIM 0,96
   terhadap master. File besar terutama karena film grain (bintik acak tiap frame), bukan karena resolusi.
6. **QA**: timeline gambar per 0,5 detik, frame di tengah transisi, spektrogram dan level audio.

## Bahasa kamera

| Gerakan | Untuk apa |
|---|---|
| `pull_out` | Hook: reveal semua bahan |
| `push_in` | Detail atau aksi kecil; shot panjang (3+ gambar) |
| `push_pan` | Dolly diagonal menuju fokus; shot panjang |
| `pan_left` / `pan_right` | Meja atau ruangan yang lebar; diikuti whip searah |
| `tilt_up` / `tilt_down` | Mengangkat / menuang, menjatuhkan |
| `orbit` | Pan dengan sedikit roll, untuk variasi |
| `crash_in` | Payoff: zoom cepat lalu melambat ke fokus |
| `drift` | Gerak sangat pelan, untuk jeda |

| Transisi | Kapan |
|---|---|
| `cut` + punch-in | 3 detik pertama (hook), dan bergiliran sesudahnya |
| `morph` | Di dalam satu shot (gambar dengan sudut sama) |
| `whip` | Setelah shot pan, searah pan-nya |
| `zoom` | Zoom-through ke fokus, bergiliran |
| `dissolve` | Lompatan waktu, bergiliran; sedikit cahaya hangat di tengahnya |
| `flash` | Sekali, masuk ke payoff |

Ritme: hook 0,65 dtk, gambar biasa 0,5 dtk, sebelum payoff 0,75 dtk, payoff 1,4 dtk (30 gambar ≈ 16 dtk).

## Desain suara

- **Efek per gambar** dari satu cue berupa kata-kata, mis. `egg_crack_shell_drop` atau `intense_crispy_egg_sizzle`
  (dari plan, atau dari manifest paket gambar lewat `--cues`). Kata yang dikenal: birds, ambience, tear/foil,
  chop/knife, settle, place, pour, drip, click, simmer/boil, splash, plop/drop, stir/toss/gather, whoosh/lift,
  steam/hiss, drain, sizzle/oil, shimmer/glisten, crack, crunch, sprinkle, slide/landing, clink/ice, chime/bell, tap,
  ooze/burst. Setiap suara dibangun dari noise yang difilter, sapuan sinus dan envelope (mis. pisau = klik tinggi +
  dentum kayu; telur = patahan kering + plop; desis = ratusan kresek kecil).
- Suara jatuh tepat saat gambarnya mengambil alih layar (tengah transisi).
- **Transisi:** whoosh di whip, whoosh naik di zoom-through, kilau di flash, riser menjelang payoff.
- **Musik orisinal:** piano lembut (arpeggio), string hangat dan lonceng, progresi F-G-Em-Am di 80 bpm, melodi masuk
  setelah hook, membesar dan berbunyi lonceng saat payoff, gema ruang kecil. Bisa diganti lagu sendiri (`--music`).
- Mixing: musik sedikit di bawah efek (`--music-db`, default -7), loudness -14 LUFS, true peak -1,5 dB. Stem
  `sfx.wav`, `music.wav`, `mix.wav`.

## Pasang dan pakai

1. Salin folder ini ke `~/.claude/skills/anime-smooth-video/`.
2. Butuh Python 3, ffmpeg, dan `pip install opencv-python-headless numpy pillow`.
3. Isi `handle.text` di `preset.json` dengan nama akunmu (mis. `@namaakun`), atau kosongkan.
   Isi `drive.folder` dengan nama folder Google Drive kalau Claude harus menyimpan setiap video final di sana
   (butuh konektor Google Drive).
4. Di Claude, kirim folder/zip gambarnya dan bilang: *"jadikan video anime yang smooth"*.

Perintah manual:
```
python scripts/smooth_video.py frames/ --check-only --out out/video.mp4
python scripts/smooth_video.py frames/ --plan out/video_plan.json --out out/video.mp4 --ae
python scripts/sound.py out/video.mp4 out/video_timeline.json --out out/video_final.mp4
python scripts/compress.py out/video_final.mp4 --target-mb 8        (hanya kalau perlu ukuran pasti)
python scripts/ae_export.py out/video_timeline.json --rendered out/video_final.mp4 --music out/video_final_stems/mix.wav
```

## Batasan

- Claude tidak bisa mendengar: audio dicek lewat spektrogram dan level, jadi dengarkan sendiri sebelum upload.
- Di After Effects, morph, whip dan zoom-through tampil sebagai fade biasa; versi aslinya ada di layer REFERENCE.
- Benda yang hanya ada di salah satu dari dua gambar (mis. tangan) tampak setengah transparan sekitar 0,1 detik saat
  morph.
- Zoom maksimum 1,32x; gambar di bawah 1080x1920 akan sedikit lembut saat crash zoom.
