# Karakter, latar dan suasana yang sama di setiap video

Gemini tidak ingat video sebelumnya. Konsistensi datang dari tiga lapis, dan ketiganya dipakai bersamaan:

1. **Teks yang tidak pernah berubah.** `templates/world.json` berisi deskripsi karakter, latar, gaya, cahaya, palet dan
   larangan. Salin `style` dan `continuity` apa adanya ke setiap shot sheet baru. Jangan pernah menulis ulang
   deskripsi karakter dengan kata lain ("cowok berkacamata" ≠ "young man with black rectangular glasses").
2. **Gambar referensi yang dibuat sekali.** Lembar karakter dan dua gambar latar, disimpan di folder aset Anda
   (`<ASSETS_DIR>/refs/`), lalu dilampirkan oleh `scripts/refs_prompts.py` ke setiap prompt yang menyebut karakter
   atau latar itu.
3. **Style anchor per video.** Gambar pertama (`01a`) dibuat dulu, dicek, lalu dilampirkan ke semua prompt video itu.

Gambar referensi adalah milik Anda: simpan di folder aset sendiri, jangan di repo ini.

## Langkah 1: lembar karakter (wajib, sekali saja)

**Sudah punya lembar karakter?** Pakai itu. Bersihkan dulu: potong judul, nama, label pose dan tulisan tangan
(Gemini suka menyalin teks dari gambar lampiran ke gambar baru). Simpan sebagai `refs/character.png`.

**Belum punya?** Chat Gemini baru; lampirkan gambar karakter terbaik dari video lama sebagai acuan wajah. Prompt:

```
Create a character reference sheet on a plain warm cream background, hand-painted anime watercolor style, thin clean ink line art, warm saturated colors, soft golden light.
Character: young Southeast Asian man with a short black buzz cut, black rectangular glasses, a thin mustache and light stubble, warm tan skin, olive green hooded technical jacket with zip chest pockets over a dark charcoal t-shirt, navy blue backpack, dark navy trousers, brown hiking shoes.
Show the same man several times in one image, identical in face, hair, glasses and clothes: front view full body, three-quarter view, side view, sitting at a table eating noodles with his eyes closed happily, mid-bite winking one eye, and a close-up of his two hands with olive green jacket sleeves holding a knife.
Even spacing, no background scenery.
Avoid: text, letters, labels, names, logo, watermark, extra fingers, deformed hands, 3D render, photo.
```

Ulangi sampai wajahnya benar-benar karakter Anda. Deskripsi `character` di `world.json` harus cocok dengan lembar
ini kata per kata; bila desain karakter berubah, ubah keduanya bersamaan.

### Daftar cek karakter (setiap gambar yang memuat karakter atau tangannya)
Tolak dan buat ulang gambar bila satu saja tidak cocok dengan lembar karakter:
- rambut hitam cepak (buzz cut), bukan rambut tebal atau berponi
- kacamata hitam persegi
- kumis tipis dan janggut tipis
- kulit sawo matang
- jaket bertudung hijau zaitun dengan saku ritsleting (bukan hoodie polos), kaos abu arang di dalam
- ransel biru navy bila badan atas terlihat
- di shot tangan saja: lengan jaket hijau zaitun dan kulit sawo matang

## Langkah 2: buat dua gambar latar kosong (sekali saja)

Lampirkan `refs/character.png` sebagai acuan gaya saja (orangnya tidak digambar).

Meja dan jendela:
```
Create a vertical 9:16 portrait image in the same hand-painted anime watercolor style as the attached image, with no people.
Scene: an old wooden table painted faded chili red with peeling paint, beside a rustic wooden window with an open shutter and a sunny green garden outside. A thick round end-grain wooden cutting board with a few cracks on the table, nothing on it.
Light: soft golden morning sunlight from the window.
Avoid: people, hands, text, letters, logo, watermark, 3D render, photo.
```
Simpan sebagai `refs/table.png`.

Dapur:
```
Create a vertical 9:16 portrait image in the same hand-painted anime watercolor style as the attached image, with no people.
Scene: a rustic wooden village kitchen with hanging pans, shelves of jars and a beaten earth floor. A small round terracotta clay charcoal stove with a square opening at the front stands on the floor, glowing charcoal inside, a woven bamboo hand fan beside it.
Light: soft golden morning sunlight from a wooden window, warm orange glow from the charcoal.
Avoid: people, hands, text, letters, logo, watermark, 3D render, photo.
```
Simpan sebagai `refs/kitchen.png`.

## Langkah 3: setiap video baru

1. Tulis shot sheet (salin `style` dan `continuity` dari `world.json`).
2. `build_prompts.py` (video-maker) membuat `PROMPTS.md`.
3. `refs_prompts.py PROMPTS.md --world world.json` menambah lampiran `refs/...` dan satu kalimat "harus sama
   persis" ke prompt yang menyebut karakter, meja atau dapur.
4. Di Gemini: **satu chat per video**. Lampirkan semua yang tertulis di baris "attach" setiap prompt.

## Tips Gemini

- **Gem (bila tersedia di akun Anda):** buat satu Gem bernama misalnya "Dapur Anime", tempel isi `style` dan
  deskripsi karakter di instruksinya, dan unggah ketiga gambar referensi bila Gem Anda bisa menerima file. Setiap
  video cukup dibuat di Gem itu.
- **Gaya mulai bergeser** (garis menebal, warna jadi foto): mulai chat baru, lampirkan lagi `01a` dan referensinya.
- **Wajah berubah di shot makan:** lampirkan juga gambar shot makan dari video sebelumnya yang wajahnya sudah benar.
- **Gambar "b"** harus memakai gambar "a" sebagai dasar: lampirkan "a" dan minta hanya bagian yang bergerak berubah.
  Bila Gemini mengubah seluruh adegan (atau memasak makanan yang seharusnya masih mentah), buang "b" dan pakai "a"
  saja dengan efek.
- **Unduh ukuran asli.** Gambar 540×960 membuat video akhir kurang tajam; Gemini biasanya memberi lebih besar.
