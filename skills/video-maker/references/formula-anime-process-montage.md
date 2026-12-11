# Formula "Montase Proses Anime" (10-15 detik, tanpa kata)

Sumber analisis: a viral anime-style cooking Reel (10 s, ~1,3 juta view, 13 shot, tanpa narasi; analisis 2026-12-11).
Dipakai untuk konten apa pun yang punya **bahan → langkah → hasil yang memuaskan**: masak, kerajinan, merakit
barang, berkebun, merapikan kamar, membangun rumah kecil, merawat hewan, dan sebagainya.

Status: gambar dan workflow **dikunci**. Suara dan backsound: **belum** (lihat bagian 6).

---

## 1. Struktur (dikunci)

| Detik (10 dtk) | Beat | Isi shot | Aturan |
|---|---|---|---|
| 0,0-0,9 | HOOK flat lay | Semua bahan tersusun rapi di satu permukaan, tangan memegang bahan utama | Penonton harus bisa menebak hasil akhirnya dari frame ini |
| 0,9-1,8 | AKSI PERTAMA | 2 shot cepat: bahan pertama "berubah" (masuk wajan, dipotong, ditanam...) | Shot paling "ramai" dan paling hidup |
| 1,8-4,3 | ESKALASI | 3-4 shot, setiap shot menambah satu bahan atau langkah | Selalu "lebih banyak" dari shot sebelumnya |
| 4,3-7,0 | INTI | 2 shot lebih panjang (1,2-1,5 dtk): langkah yang paling memuaskan dilihat | Di sini **janji** ditanam (keju masuk, cat dituang, lem menetes...) |
| 7,0-8,3 | DETAIL | 2 shot: topping/hiasan + satu potongan bersih dekat (pisau, gunting, kuas) | Detail kecil yang rapi |
| 8,3-9,2 | HASIL | Hasil akhir utuh di panggung yang sama | "Money shot" pertama |
| 9,2-10,0 | PAYOFF | Momen memuaskan yang menjawab janji di INTI, video berhenti di sini | Tanpa outro, tanpa logo |

Angka target: **12-14 shot**, rata-rata **0,6-0,9 dtk/shot**, **4 cut di 3 detik pertama**, dua shot terpanjang
di tengah. Versi 15 detik: tambah 3-4 langkah di ESKALASI, jangan perpanjang shot.

Untuk loop yang mulus (perbaikan dari sumber): shot terakhir diakhiri dengan gerakan ke arah meja/permukaan yang
sama dengan HOOK, supaya saat video berulang terasa seperti lanjutan.

## 2. Desain gambar (dikunci)

- **Gaya:** anime lukis tangan, latar cat air, garis tipis, warna hangat dan jenuh, cahaya pagi/sore yang lembut,
  uap dan kilap digambar jelas. Di repo publik gaya ini disebut `anime-watercolor`, bukan nama studio.
- **Panggung tetap:** satu benda utama (wajan, meja kerja, pot, kanvas) selalu di tengah, dari sudut yang sama
  (atas atau 45°). Cut boleh cepat karena mata tidak perlu mencari.
- **Tangan:** hanya di 3-4 shot (awal, satu langkah tengah, potongan bersih, payoff). Tanpa wajah.
- **Transformasi warna:** dari pucat/mentah di awal ke paling jenuh dan mengilap di akhir.
- **Format:** **9:16 vertikal** (1080x1920). Sumbernya 16:9, dan itu kelemahan terbesarnya.
- **Tanpa teks di layar.** Kalau perlu hook baca, maksimal satu baris nama hasil di frame pertama.

## 3. Lembar shot (isi untuk setiap konten baru)

| # | Detik | Beat | Apa yang terjadi | Panggung/sudut | Tangan? |
|---|---|---|---|---|---|
| 1 | 0,0-0,9 | HOOK | | atas | ya |
| 2 | 0,9-1,4 | AKSI | | | |
| 3 | 1,4-1,8 | AKSI | | | |
| 4 | 1,8-2,7 | ESKALASI | | | |
| 5 | 2,7-3,3 | ESKALASI | | | ya |
| 6 | 3,3-3,9 | ESKALASI | | | |
| 7 | 3,9-4,3 | ESKALASI | | | |
| 8 | 4,3-5,8 | INTI | | | |
| 9 | 5,8-7,0 | INTI (janji) | | | |
| 10 | 7,0-7,6 | DETAIL | | | |
| 11 | 7,6-8,3 | DETAIL (potongan bersih) | | | ya |
| 12 | 8,3-9,2 | HASIL | | | |
| 13 | 9,2-10,0 | PAYOFF | | | ya |

## 4. Template prompt per shot (generator gambar/video AI)

Bagian gaya ditulis sama persis di setiap shot supaya ke-13 shot terlihat dari satu film:

```
STYLE: hand-painted anime still, watercolor background, thin clean line art, warm saturated colors,
soft golden light, visible steam and glossy highlights, cozy, highly detailed, vertical 9:16
SHOT: <apa yang terjadi di shot ini, satu aksi saja>
STAGE: <benda panggung>, <sudut: top-down / 45 degree>, same <benda panggung> as previous shots
HANDS: <none / two hands holding ..., no face>
MOTION (video, 1-2 s): <satu gerakan: pour / stir / drop in / slice / lift>, camera static
NEGATIVE: text, logo, watermark, extra fingers, face, blurry, 3D render, photo
```

Aturan: satu aksi per shot, kamera diam (gerakan dari bendanya), bahan yang sama harus digambarkan sama di semua
prompt (tulis warna dan bentuknya). Pakai merek nyata hanya jika memang bagian dari ide.

## 5. Contoh konten lain dengan formula ini

| Konten | HOOK flat lay | Janji (INTI) | PAYOFF |
|---|---|---|---|
| Kue cokelat leleh | tepung, telur, cokelat batang, mentega di meja kayu | cokelat cair dituang ke adonan | sendok membelah kue, cokelat meleleh keluar |
| Terrarium mini | toples kaca, kerikil, tanah, lumut, tanaman kecil | lumut ditekan rapi di atas tanah | semprotan air, butiran embun di kaca |
| Membuat lilin aroma | lilin kedelai, sumbu, minyak wangi, bunga kering, gelas | lilin cair dituang ke gelas | sumbu dinyalakan, nyala api pertama |
| Rumah kayu mini | papan kecil, lem, kuas, cat, atap jerami | atap dipasang | lampu kecil di dalam menyala |
| Mi rebus warung malam | mi, telur, kornet, cabai rawit, sawi | telur dipecah ke kuah | kuning telur pecah di atas mi |

## 5b. Pelajaran dari video pembanding

Pembanding: an anime-style fried-rice Reel (15 s, 4:3, ~41K views, ±16 langkah dengan transisi morph, dibuka dengan
karakter di dapur, ditutup dengan meja cozy dekat jendela, tanpa payoff; analisis 2026-12-11). Views-nya jauh lebih
rendah. Hipotesis (bukan bukti, akunnya berbeda):
- **Frame 0 = bahan, bukan karakter.** Karakter kecil di dapur belum menunjukkan makanannya.
- **Wajib janji → bayar.** Tanpa momen memuaskan di akhir, tidak ada alasan menonton ulang.
- **Jangan akhiri dengan gambar diam.** Shot cozy (jendela, meja, uap) boleh, tapi maksimal 1 dtk dan **sebelum**
  payoff, atau payoff-nya terjadi di dalam shot cozy itu.
- **Boleh diambil:** pola "satu bahan per ketukan" dengan framing pisau yang sama di papan potong (untuk ESKALASI);
  karakter boleh muncul di tengah/akhir (mis. suapan pertama); transisi morph halus boleh setelah detik 3, tapi hook
  (0-3 dtk) tetap pakai cut keras.

## 6. Suara (BELUM, nanti)

Catatan dari sumber, untuk dipakai saat bagian ini dikerjakan:
- Sumber: tanpa musik, tanpa narasi, hanya foley di setiap cut. Paling keras di AKSI PERTAMA (desis), lalu menurun.
- Kelemahan sumber: payoff justru paling pelan. Versi kita: payoff harus punya satu suara yang paling jelas.
- Belum diputuskan: foley saja atau foley + backsound lo-fi pelan; dari mana suaranya dibuat.
