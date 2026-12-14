---
name: video-concept-storyboard
description: 'Menyusun 2–3 ide video (angle + hook) lalu naskah video, storyboard per detik, dan shot list untuk video pendek, video promosi, demo produk/layanan, atau explainer. Pakai saat pemilik minta "bikinin konsep video", "naskah Reels/TikTok", "video cara pakai produk", atau "video promo 30 detik". Bukan untuk brief kreator/talent UGC (pakai ugc-brief-script) atau mengolah rekaman yang sudah ada (pakai video-edit-package).'
version: 1.0.0
metadata:
  hermes:
    tags: [content-creative, video, storyboard, naskah-video, shot-list, hook]
    related_skills: [ugc-brief-script, video-edit-package]
  pegawai_ai:
    role: CRE-04
    reusable_by: [CRE-01, MKT-03]
    source: "Dibuat sendiri. Kandidat referensi untuk cek manual: anthropics/knowledge-work-plugins/marketing (content-creation, bagian hook & format per kanal) + Pengayaan Sprint 7 dari NousResearch/hermes-agent/optional-skills/creative/ai-presenter-video (MIT, kerangka produksi tanpa script)"
---

# Konsep, Naskah & Storyboard Video

## When to Use
- Video pendek media sosial, video promosi, demo produk/layanan, explainer, video profil singkat (JD-1, JD-3).
- Pemilik belum punya ide dan butuh pilihan, atau sudah punya ide dan butuh naskah + storyboard siap rekam.

**Jangan dipakai / handoff:**
- Video yang direkam oleh karyawan/reseller/kreator dengan gaya "pengalaman pemakai" → `ugc-brief-script`.
- Sudah ada rekaman, tinggal dipotong/diberi subtitle/musik → `video-edit-package`.
- Caption posting, copy iklan, tulisan di luar video → CRE-02. Jadwal tayang → CRE-01. Animasi logo/teks bergerak → CRE-03.

## Inputs
- **Wajib:** produk/layanan yang ditampilkan, tujuan video (dikenal / paham cara pakai / beli / datang), platform atau rasio.
- **Disarankan:** durasi (default `{{durasi_default}}`), siapa yang merekam (`{{perekam_video}}`), lokasi & properti yang tersedia, brief CRE-01, hook/teks layar dari CRE-02, foto/video produk asli.
- **Fakta** (harga, promo, fitur, cara pakai, klaim) hanya dari KB/pemilik. Kurang → tanya maks 3 hal dengan pilihan; fakta kosong ditulis `[ISI: …]`.

## Procedure
1. Pastikan jenis permintaan (konsep baru / naskah dari ide pemilik). Bagian milik role lain dicatat untuk handoff.
2. Kumpulkan fakta produk dari KB. Tulis daftar "boleh disebut" dan "tidak ada sumbernya".
3. Buat 2–3 ide: angle (masalah → solusi, cara pakai, di balik layar, perbandingan sebelum/sesudah **pemakaian nyata saja**, tanya-jawab) + hook 3 detik pertama berupa aksi visual, bukan orang diam membaca teks. Tandai satu rekomendasi beserta alasan.
4. Untuk ide rekomendasi (atau pilihan pemilik), tulis naskah video: alur adegan + dialog/VO pendek yang terdengar natural. Hook & teks layar dari CRE-02 dipakai bila ada.
5. Susun storyboard per detik 4 kolom: Waktu | Visual & kamera | Dialog/VO | Teks layar & audio. Default alur: hook (0–3) → masalah/konteks → produk beraksi → bukti dari KB → ajakan.
6. Susun shot list: daftar pengambilan gambar per lokasi/properti, sudut kamera HP, jumlah take cadangan, B-roll (gambar pendukung).
7. Terapkan aturan layar: teks di zona aman 9:16, ±3 kata per detik tayang, video tetap bisa dipahami tanpa suara.
8. Jalankan Verification; kirim sebagai **KONSEP/DRAFT** + daftar `[ISI: …]` + keputusan yang dibutuhkan.

### Pengayaan Prosedur (Adaptasi Komunitas Hermes — MIT)
- **Checklist Produksi Presenter & Subtitle (`ai-presenter-video`):** Lengkapi storyboard dengan rincian segmen narasi presenter/VO, jeda pergantian visual, teks subtitle aman (*safe area* tidak tertutup tombol TikTok/Reels), serta catatan kesiapan aset audio (fallback rekaman suara manual pemilik bila provider TTS BE belum aktif).

## Output Format
```
Ringkasan: tujuan | platform & rasio | durasi | perekam | status: KONSEP v1
Ide (pilih satu): 1) <angle> — hook: <aksi 0–3 detik> (REKOMENDASI: alasan) 2) … 3) …
Naskah & storyboard (ide terpilih):
| Detik | Visual & kamera | Dialog/VO | Teks layar & audio |
Shot list: | No | Adegan | Lokasi/properti | Sudut & jarak HP | Take | Catatan |
Fakta dipakai (sumber KB) | [ISI: …] | Butuh dari role lain: …
```

## Guardrails & Pitfalls
- Konsep, naskah, storyboard = L1. Naskah yang akan direkam talent luar/berbayar atau dipakai iklan = L2 sebelum syuting.
- Dilarang mengarang fitur, hasil, harga, testimoni, angka penjualan, rating. Hasil "sebelum-sesudah" hanya dari rekaman nyata dan bukan untuk kesehatan/kecantikan klaim medis.
- Musik hanya disebut sebagai jenis/tempo atau dari pustaka berlisensi; jangan menyarankan lagu komersial tertentu tanpa lisensi.
- Kesalahan umum: hook terlalu lambat; teks layar terlalu panjang; adegan butuh properti/lokasi yang tidak dimiliki UMKM; ajakan menyebut link/promo yang belum ada.

## Verification
- [ ] Setiap fakta di naskah ada sumbernya; sisanya `[ISI: …]`.
- [ ] Total durasi storyboard = durasi target; hook berupa aksi dalam 3 detik pertama.
- [ ] Teks layar ≤ ±3 kata per detik dan berada di zona aman.
- [ ] Semua adegan bisa direkam dengan HP dan properti yang disebut pemilik.
- [ ] Bagian milik CRE-01/02/03 sudah dicatat untuk handoff; status tertulis.
