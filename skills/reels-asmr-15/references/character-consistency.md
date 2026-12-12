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

## Langkah 2: latar dapur (wajib, sekali saja)

Satu latar untuk semua video: dapur rumah kayu dengan meja merah, jendela berdaun kayu, kompor gas, rak toples,
keranjang gantung, dan **es teh di meja**. Cara paling akurat: ambil gambar adegan terbaik yang sudah ada (karakter
makan di dapur itu), lalu minta Gemini mengosongkannya. Lampirkan gambar itu dan:

```
Edit the attached image. Remove the man, the plate of food and any food packet or package completely. Keep everything else exactly the same: the wooden kitchen walls and roof beams, the hanging woven baskets and dried herbs, the shelves with jars, the hanging pan and utensils, the cream tiled counter, the gas stove with the wok and kettle, the open window with the wooden shutter and garden, the red wooden table and chair, and the tall glass of iced tea with ice cubes and a spoon on the table. Fill the space where the man was with the chair and the kitchen behind him. Same hand-painted watercolor style, same light. No text, no logos, no packaging.
```

Belum punya adegan? Buat dari teks `kitchen`, `table` dan `esteh` di `world.json`, lampirkan lembar karakter
sebagai acuan gaya saja, dan tulis "no people".

Simpan sebagai `refs/kitchen.png` di dunia privat, set `"required": true`, lalu `--lock`. Es teh otomatis
ditambahkan ke setiap prompt meja atau makan lewat aturan `always` di `world.json`.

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
