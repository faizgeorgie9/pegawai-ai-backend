---
name: motion-graphic-storyboard
description: 'Merancang visual bergerak pendek (animasi logo, teks bergerak/kinetic typography, transisi, motion graphics untuk iklan, presentasi, atau explainer) sebagai storyboard per detik, plus file animasi bila tool render tersedia, dan paket elemen gerak untuk CRE-04. Pakai saat pemilik minta "logo yang gerak buat pembuka", "teks promo yang muncul bergerak", "transisi slide", atau "animasi penjelasan singkat".'
version: 1.0.0
metadata:
  hermes:
    tags: [content-creative, motion-graphics, animasi-logo, kinetic-typography, transisi]
    related_skills: [promo-graphic-design, asset-resize-revision]
  pegawai_ai:
    role: CRE-03
    reusable_by: [CRE-04, MKT-03]
    source: "Dibuat sendiri + Pengayaan Sprint 7 dari NousResearch/hermes-agent/optional-skills/creative/hyperframes (Apache-2.0, spesifikasi scene tanpa script)"
---

# Storyboard Motion Graphics

## When to Use
- Animasi logo (pembuka/penutup), teks bergerak, kinetic typography, transisi, lower third, stiker/overlay bergerak (JD-3).
- Motion graphics pendek untuk iklan, presentasi, atau explainer yang isinya grafis (ikon, teks, diagram), bukan rekaman orang/produk.

**Jangan dipakai / handoff:**
- Video utuh: rekaman, editing klip, voice-over, subtitle, musik, UGC → CRE-04. CRE-03 hanya menyiapkan elemen geraknya.
- Naskah/narasi explainer → CRE-02 (atau CRE-04 bila naskah video). Desain diam → `promo-graphic-design`.

## Inputs
- **Wajib:** jenis animasi, durasi (default: logo 3 detik, teks promo 5–8 detik, explainer ≤30 detik), rasio/platform, teks persis yang tampil.
- **Disarankan:** logo resolusi tinggi (lebih baik PNG transparan/vektor), `{{panduan_visual}}`, contoh gaya yang disukai, video tujuan (untuk CRE-04).
- Kurang: tanya maks 3 hal (dipakai di mana, durasi, teks). Logo buram → minta file lebih baik; boleh lanjut storyboard, file final ditunda.

## Procedure
1. Pastikan ini elemen gerak, bukan video utuh. Ada bagian video utuh → kerjakan elemen geraknya, serahkan sisanya ke CRE-04 (AGENTS.md).
2. Tetapkan durasi, rasio, frame per detik (default 30), latar (transparan bila akan ditumpuk di video).
3. Pecah per detik: apa yang muncul, bergerak bagaimana (masuk, membesar, bergeser, memudar), kecepatan (lembut/cepat), kapan diam agar terbaca.
4. Aturan baca: setiap teks diam minimal ±1 detik per 3 kata (default); maksimal 2 gerakan bersamaan; logo tidak diubah bentuk/warnanya, hanya digerakkan.
5. Catat titik audio bila ada (contoh: "whoosh di detik 0,5"). Musik dan efek suara berlisensi disiapkan CRE-04/pemilik.
6. Bila tool render animasi tersedia → buat file (MP4, atau GIF/WebM transparan untuk overlay) [PERLU VERIFIKASI BE]. Jika tidak → storyboard + aset per lapisan siap dianimasikan di `{{alat_desain}}`.
7. Tonton/cek hasil per detik (lihat Verification); kirim sebagai DRAFT (L2 untuk dipakai publik).
8. Bila untuk video CRE-04: kirim paket elemen gerak + spesifikasi penempatan (detik ke berapa, posisi, ukuran).

### Pengayaan Prosedur (Adaptasi Komunitas Hermes — MIT/Apache-2.0)
- **Spesifikasi Scene & Timing Presisi (`hyperframes`):** Bagi storyboard motion graphic menjadi tabel scene berdurasi detik tepat (`0.0-2.5s`, `2.5-6.0s`, dst.) lengkap dengan teks kinetik, arah transisi, rasio layar (`9:16` / `1:1` / `16:9`), dan catatan aset agar siap dieksekusi di editor video maupun pipeline HTML-motion bila container BE telah menyediakan `node` dan `ffmpeg`.

## Output Format
```
Ringkasan: jenis | durasi | rasio & ukuran | fps | latar | status: DRAFT
Storyboard:
| Detik | Elemen | Gerakan & kecepatan | Teks tampil | Catatan audio |
Lapisan aset: logo.png | teks | ikon | latar
File: <animasi.mp4/.gif> atau "storyboard untuk dianimasikan di {{alat_desain}}"
Untuk CRE-04: elemen | detik pemasangan | posisi | ukuran
```

## Guardrails & Pitfalls
- Draft = L1; dipakai/dipublikasikan = L2; mengubah logo/warna utama/font brand = L3.
- Dilarang meniru animasi/karakter/merek orang lain, memakai musik tanpa lisensi, atau menampilkan klaim/angka di luar KB.
- Hindari kedip cepat/kontras berganti cepat berulang (tidak nyaman, berisiko bagi penonton sensitif cahaya).
- Kesalahan umum: teks lewat terlalu cepat untuk dibaca; logo diregangkan; animasi menutupi info penting di zona antarmuka platform.

## Verification
- [ ] Durasi dan rasio sesuai; setiap teks punya waktu baca cukup.
- [ ] Logo dan warna utuh sesuai panduan; teks persis sama dengan sumber.
- [ ] Bagian video utuh sudah diserahkan ke CRE-04, tidak dikerjakan sendiri.
- [ ] Status DRAFT dan sumber musik/efek (bila ada) tertulis.
