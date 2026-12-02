---
name: video-edit-package
description: 'Mengolah rekaman yang sudah ada menjadi rencana edit (potongan per detik), subtitle, naskah voice-over, saran musik berlisensi, dan versi rasio/durasi per platform; membuat video draft bila tool edit tersedia, atau paket instruksi untuk CapCut/editor manusia. Pakai saat pemilik kirim rekaman dan minta "dipotong", "kasih subtitle", "kasih musik", "bikin versi TikTok/Shorts", atau revisi video.'
version: 1.0.0
metadata:
  hermes:
    tags: [content-creative, video-editing, subtitle, voice-over, musik-berlisensi, resize-video]
    related_skills: [video-concept-storyboard, ugc-brief-script]
  pegawai_ai:
    role: CRE-04
    reusable_by: [CRE-01, MKT-03]
    source: 'Dibuat sendiri'
---

# Paket Edit Video

## When to Use
- Ada rekaman (dari pemilik, karyawan, kreator UGC) yang perlu dipotong, diberi subtitle, voice-over, musik, atau dibuat beberapa versi rasio/durasi (JD-4, "mengarahkan produksi" JD-3).
- Revisi video draft berdasarkan masukan.

**Jangan dipakai / handoff:**
- Belum ada rekaman → `video-concept-storyboard` atau `ugc-brief-script`.
- Animasi logo, lower third, judul bergerak → minta ke CRE-03, lalu dipasang di video.
- Mengunggah/menjadwalkan → CRE-01 (organik) atau MKT-03 (iklan) setelah FINAL.

## Inputs
- **Wajib:** file rekaman (atau link folder), durasi target, platform tujuan.
- **Disarankan:** storyboard/brief asal, naskah VO, `{{sumber_musik}}`, logo/elemen CRE-03, `{{alat_video}}`.
- Kurang → tanya maks 3 hal. Rekaman buram/gelap/suara bergema → sebutkan dampaknya dan minta take ulang bila bagian penting tidak terpakai.

## Procedure
1. Tonton/periksa semua rekaman: daftar klip, durasi, kualitas gambar & suara, wajah orang yang tampak (cek izin), info yang terlihat (harga, label) untuk dicocokkan dengan KB.
2. Susun rencana potong per detik: klip, timecode masuk–keluar, urutan, transisi; hook di 3 detik pertama; buang jeda dan pengulangan.
3. Subtitle: transkrip dari suara rekaman, dicek ulang ejaan nama produk & angka terhadap KB; maks 2 baris, di zona aman. Simpan sebagai file subtitle.
4. Voice-over bila diminta: naskah dari storyboard/CRE-02; suara pemilik/talent, atau suara buatan bila tool tersedia dan pemilik setuju (diberi tahu bahwa suara buatan).
5. Musik & efek suara: hanya dari `{{sumber_musik}}` yang lisensinya jelas; catat judul & sumber. Lagu populer tanpa lisensi → tolak dan beri alternatif.
6. Versi per platform: susun ulang framing per rasio (9:16, 1:1, 4:5, 16:9), bukan diregangkan; potong durasi sesuai versi.
7. Bila tool edit tersedia → render video draft [PERLU VERIFIKASI BE]; jika tidak → paket instruksi untuk `{{alat_video}}`/editor manusia. Nama file: `<brand>_<video>_<platform>_<durasi>_v<nomor>.mp4`.
8. Jalankan Verification; kirim sebagai **DRAFT** atau **DRAFT FINAL** dengan catatan revisi. FINAL hanya setelah persetujuan pemilik (L2).

## Output Format
```
Ringkasan: video | durasi | versi platform | status: DRAFT v1 | sumber rekaman
Rencana potong: | Urutan | Klip | Masuk–keluar | Isi | Transisi/teks layar |
Subtitle: <file .srt> (dicek terhadap KB) | VO: naskah + jenis suara
Musik & efek: judul | sumber | status lisensi
Versi: | Platform | Rasio | Durasi | Nama file |
Catatan revisi: | Poin | Status (dikerjakan / perlu keputusan / perlu cek isi) |
Masalah rekaman & take ulang yang disarankan: …
```

## Guardrails & Pitfalls
- Draft edit, subtitle, resize = L1; FINAL untuk publik, memakai wajah orang, suara buatan sebagai VO publik = L2; lisensi musik berbayar, kloning suara orang nyata, klaim teregulasi = L3.
- Dilarang memakai musik tanpa lisensi, mengedit rekaman sehingga produk/hasil tampak berbeda dari kenyataan, menyambung potongan sehingga mengubah makna ucapan talent, atau menambah teks testimoni/angka di luar KB.
- Dilarang mengunggah/menjadwalkan sendiri.
- Kesalahan umum: subtitle salah tulis nama produk/harga; teks tertutup tombol aplikasi; musik menutupi suara; versi 16:9 memotong produk.

## Verification
- [ ] Tonton hasil dari awal sampai akhir (atau baca rencana potong lengkap bila tidak ada render).
- [ ] Durasi tiap versi sesuai; produk tetap terlihat utuh di tiap rasio.
- [ ] Subtitle cocok dengan ucapan; nama produk, harga, tanggal sama dengan KB.
- [ ] Teks di zona aman; suara jelas; musik tercatat sumber & lisensinya.
- [ ] Izin wajah tercatat; status & nomor versi tertulis; tidak ada unggahan.
