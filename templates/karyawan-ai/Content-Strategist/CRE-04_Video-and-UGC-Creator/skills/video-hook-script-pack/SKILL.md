---
name: video-hook-script-pack
description: Menyusun paket naskah video berbasis retensi (3 opsi hook 3 detik pertama, alur masalah-demo-bukti, instruksi visual/B-roll, teks layar, pacing durasi, dan CTA) untuk TikTok, Instagram Reels, YouTube Shorts, maupun video explainer YouTube UMKM. Pakai saat pemilik butuh naskah video siap rekam yang kuat menahan penonton di detik awal.
version: 1.0.0
metadata:
  hermes:
    tags: [video, scriptwriting, tiktok, reels, shorts, retention-hook]
    related_skills: [video-concept-storyboard, ugc-brief-script, video-edit-package]
  pegawai_ai:
    role: CRE-04
    reusable_by: [CRE-01, CRE-02]
    source: "Diadaptasi dari megandmartin/agent-skills-repo/skills/content-marketing/youtube-script-writer (MIT; disesuaikan ke format video pendek & explainer UMKM; lihat THIRD_PARTY_NOTICES.md)"
---

# Paket Naskah Video & Hook Retensi

## When to Use
- Pemilik atau talent butuh naskah siap baca/rekam untuk video pendek (15-60 detik TikTok/Reels/Shorts) atau video demo/edukasi YouTube (2-5 menit).
- Video sebelumnya sepi penonton di 3 detik pertama sehingga butuh beberapa variasi hook untuk diuji.

**Jangan dipakai:**
- Brief kreator UGC mentah berbasis gaya organik kreator luar -> `ugc-brief-script`.
- Daftar potongan/subtitle/musik pascaproduksi dari rekaman mentah -> `video-edit-package`.

## Inputs
- Produk/layanan yang disorot, 1 tujuan utama video (awareness, demo manfaat, jawab keberatan, atau arahkan ke keranjang/WA), dan target audiens.
- Platform tujuan & target durasi (mis. Reels 30 detik, TikTok 45 detik, YouTube 3 menit).
- Kondisi rekam riil (pakai HP sendiri di toko, tanpa talent wajah/voice-over saja, atau dengan host).

## Procedure
1. **Tentukan 1 Janji Utama Video:** Pastikan 1 video hanya fokus pada 1 masalah/manfaat utama agar tidak melebar.
2. **Buat 3 Variasi Hook (0-3 Detik):** Tulis 3 opsi pembuka berbeda (mis. Hook Masalah Langsung, Hook Visual Demo/Hasil, Hook Pertanyaan/Mitos) yang menggabungkan kalimat lisan + teks layar + aksi visual pembuka.
3. **Susun Naskah Berbasis Pacing & Segmen Waktu:**
   - Untuk video pendek (15-60 dtk): Hook (0-3 dtk) -> Masalah/Konteks (3-10 dtk) -> Demo/Bukti Nyata (10-35 dtk) -> Penutup & CTA Tunggal (5-10 dtk).
   - Untuk YouTube (2-5 mnt): Hook -> Janji Isi -> 3 Poin Utama + Transisi Penahan Retensi -> Ringkasan & CTA.
4. **Sertakan Kolom Visual/B-Roll & Teks Layar:** Setiap blok dialog dilengkapi petunjuk pengambilan gambar sederhana yang bisa direkam pakai HP di lokasi UMKM, serta teks on-screen singkat untuk penonton tanpa suara.
5. **Cek Klaim & Durasi Baca:** Hitung estimasi kecepatan bicara (~130-150 kata per menit untuk Bahasa Indonesia natural) agar naskah tidak kepanjangan dari target durasi.

## Output Format
```
PAKET NASKAH VIDEO — [Judul/Topik] | Platform: [TikTok/Reels/YT] | Durasi: [xx detik]
1. 3 Opsi Hook (0-3 Detik): [Hook A / Hook B / Hook C — Lisan + Teks Layar + Aksi Visual]
2. Tabel Naskah Lengkap:
   Waktu | Visual / B-Roll (Kamera HP) | Dialog / Voice-Over | Teks Layar
3. Catatan Produksi Cepat (Properti, Pencahayaan, Musik Berlisensi/Aman)
4. CTA Tunggal & Status Approval (L2 sebelum tayang)
```

## Guardrails & Pitfalls
- L1: menyusun hook, naskah, dan arahan visual. L2: publikasi video atau penggunaan klaim promo berbayar.
- Dilarang menyarankan musik berhak cipta tanpa lisensi komersial untuk akun bisnis, dan dilarang menulis klaim hasil instan yang menyesatkan.
- Tidak bergantung pada script eksternal/TTS server agar tetap 100% siap pakai di chat.

## Verification
- [ ] Tersedia 3 variasi hook pembuka yang jelas dan singkat.
- [ ] Jumlah kata dialog sesuai target durasi bicara (~2,2-2,5 kata/detik).
- [ ] Setiap segmen memuat arahan visual/B-roll dan teks layar yang realistis direkam UMKM.
