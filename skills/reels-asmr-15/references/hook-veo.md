# Hook 3 detik dengan Veo (Gemini atau Flow)

Satu-satunya shot yang memakai AI video. Gambarnya adalah gambar hook (`01a`, momen paling menggiurkan: irisan
pertama yang memperlihatkan bagian dalam, mi diangkat sumpit, kuah dituang). Gambar harus sudah 9:16; bila tidak,
potong dulu dengan `flow-image-to-video/scripts/prep_frame.py`.

## Template prompt (bahasa Inggris, satu blok)

```
Create a video from this image. Animate this vertical hand-painted anime watercolor illustration, keeping the thin ink line art, warm watercolor colors and soft golden window light exactly as in the image. Vertical 9:16 framing.

Action (starts immediately): [SATU aksi pelan dari benda yang sudah ada di gambar, mis. the knife slowly slices down through the grilled meat and the cut slice gently falls open, revealing the juicy pink inside].

Ambient motion: thin wisps of steam rise from the food, the sauce and juices glisten, soft dust particles float in the sunlight.

Camera: very slow push-in toward [titik fokus], steady, no cuts. [Subjek] always stays inside the frame.

Audio: [suara aksi itu, mis. a soft knife cutting sound, a gentle juicy sizzle], quiet morning birds outside. No music, no voices.

Keep the hands, [benda-benda di gambar] unchanged. No new hands, no new objects, no text, no morphing of the food or the fingers, no realistic or 3D style.
```

"Create a video from this image." hanya untuk aplikasi Gemini; di Flow boleh dihapus.

## Gemini vs Flow

- **Gemini (aplikasi):** unggah gambar, pilih alat Video, tempel prompt. Hasil biasanya 8-10 detik, durasi dan model
  tidak bisa dipilih, jatah harian terbatas. Ambil 2 detik terbaik di shot sheet: `"clip_start"` dan `"clip_speed"`
  (mis. 2.5 dan 1.6 = detik 2,5-5,7 dimainkan dalam 2 detik).
- **Flow:** Video → Frame → 9:16 → model termurah → 360p untuk uji, 720p final → durasi 3 detik → x1.

## Setelah klip jadi

1. Simpan sebagai `frames/01.mp4`. Bedah: `ffmpeg -i frames/01.mp4 -vf "fps=4,scale=180:-2,tile=8x3" -frames:v 1 sheet.jpg`.
2. **Tanda bintang Gemini** di pojok kanan bawah: hapus dengan `delogo` (cari posisinya dulu, mis. pada 720×1280
   `delogo=x=580:y=1140:w=44:h=44`). Tanda ini juga sering hilang sendiri saat kamera assemble.py push-in, tapi cek.
3. Suara klip pelan (sekitar -35 LUFS): `asmr_finish.py` menaikkannya sendiri dan mencampurnya dengan foley.
4. Hapus `"cel"` dari shot 01 di shot sheet, karena klip cel lebih diutamakan oleh assemble.py.
