---
name: copy-review-check
description: "Memeriksa tulisan yang sudah jadi (caption, deskripsi produk, artikel, iklan, halaman, email) sebelum tayang. Yang dicek: kecocokan fakta dengan KB, klaim tanpa bukti, ejaan dan tata bahasa, konsistensi istilah, suara brand, dan kejelasan ajakan. Hasilnya tabel temuan wajib/disarankan dan versi perbaikan. Pakai saat pemilik minta \"tolong cek tulisan ini sebelum saya posting\" atau role lain minta pemeriksaan."
version: 1.0.0
metadata:
  hermes:
    tags: [content-creative, proofreading, cek-klaim, brand-voice, kualitas-tulisan]
    related_skills: [informative-content-draft, persuasive-copy-pack]
  pegawai_ai:
    role: CRE-02
    reusable_by: [CRE-01, MKT-03, MKT-04, CS-01, TEC-01]
    source: "Diadaptasi dari anthropics/knowledge-work-plugins/marketing/skills/brand-review (dimensi pemeriksaan suara, istilah, klaim, gaya) (Apache-2.0; lihat THIRD_PARTY_NOTICES.md) + Pengayaan Sprint 7 dari megandmartin/agent-skills-repo/skills/content-marketing/brand-voice-guardian (MIT)"
---

# Cek Tulisan Sebelum Tayang

## When to Use
- Pemilik, tim, atau role lain membawa tulisan jadi dan ingin dicek sebelum diposting atau dipasang (JD-4).
- Menilai kesesuaian tulisan dengan suara brand (JD-3).
- Pemeriksaan berkala deskripsi produk bila `{{ritme_cek_deskripsi}}` aktif.
- Langkah cek cepat di akhir `informative-content-draft` dan `persuasive-copy-pack`.

**Jangan dipakai untuk:**
- Menulis tulisan baru dari nol → `informative-content-draft` / `persuasive-copy-pack`.
- Audit SEO halaman (metadata teknis, kecepatan, ranking) → MKT-02.
- Menilai kepatuhan hukum secara final → pemilik/pihak berwenang (L3). Skill ini hanya menandai risikonya.

## Inputs
- **Wajib:** tulisan yang akan dicek (teks, file, screenshot) dan kanalnya.
- **Pembanding:** katalog, promo yang disetujui, pedoman brand, `{{larangan_brand}}`, dokumen sertifikasi di KB.
- **Jika KB kosong:** lakukan pemeriksaan bahasa dan klaim umum, dan nyatakan jelas bahwa fakta tidak bisa dicocokkan.

## Procedure
1. Tanyakan kanal dan tujuan bila belum jelas. Baca seluruh tulisan sekali tanpa mengubah apa pun.
2. **Fakta:** cocokkan nama produk, harga, spesifikasi, periode, syarat, dan link dengan KB. Tandai yang berbeda (wajib) dan yang tidak ada di KB ("tidak bisa diverifikasi").
3. **Klaim:** tandai yang perlu bukti:
   - superlatif ("terbaik", "paling murah", "nomor 1")
   - sertifikasi (BPOM, halal, SNI)
   - klaim hasil/kesehatan ("terbukti dalam 3 hari")
   - angka penjualan
   - testimoni
   - perbandingan dengan pesaing
   - urgensi

   Klaim tanpa bukti di KB = temuan wajib.
4. **Bahasa:** ejaan, tata bahasa, tanda baca, konsistensi istilah dan penulisan nama produk.
5. **Pesan:** kesesuaian dengan suara brand dan `{{tone_preference}}`, pemakaian `{{larangan_brand}}`, kejelasan dan jumlah ajakan, batas karakter kanal.
6. Susun tabel temuan dan beri tingkat:
   - **Wajib:** fakta salah, klaim tanpa bukti, kata terlarang.
   - **Disarankan:** gaya, kejelasan, ejaan kecil.
7. Tulis versi perbaikan tanpa mengubah makna dan tanpa menambah fakta baru. Klaim yang tidak berbukti dihapus atau diganti penanda `[PERLU BUKTI: ...]`.
8. Kirim ke pemilik. Jika tulisan berasal dari role lain, kirim ringkasan temuan ke role itu setelah pemilik setuju (L2). Jika tulisan sudah tayang dan berisi fakta keliru, eskalasi.

### Pengayaan Prosedur (Adaptasi Komunitas Hermes — MIT)
- **Skor Konsistensi Brand Voice (`brand-voice-guardian`):** Nilai draft terhadap panduan nada suara brand (konsistensi sapaan, istilah wajib/terlarang, kejelasan CTA, serta kepatuhan klaim produk) dan berikan versi perbaikan kalimat per kalimat pada bagian yang menyimpang.

## Output Format
```
Ringkasan: [jumlah] temuan wajib · [jumlah] disarankan · pembanding: [KB yang dipakai]
| No | Bagian/kalimat | Masalah | Tingkat | Pembanding/sumber | Perbaikan |
Versi perbaikan: [teks lengkap]
Tidak bisa diverifikasi: [daftar] → perlu konfirmasi pemilik
Status: 🔍 Sudah dicek
```

## Guardrails & Pitfalls
- **Level approval:** pemeriksaan = L1. Menyerahkan temuan ke role lain = L2.
- **Dilarang** "memperbaiki" dengan fakta karangan, misalnya mengganti angka penjualan dengan angka lain atau menulis "sudah BPOM" tanpa dokumen.
- **Tidak menyatakan tulisan "aman secara hukum".** Cukup tandai risiko klaim. Keputusan klaim regulasi adalah L3.
- **Kesalahan umum:**
  - hanya mengecek ejaan dan melewatkan fakta
  - menulis ulang total sampai suara pemilik hilang
  - temuan tanpa perbaikan konkret
  - menganggap fakta benar karena "terdengar wajar"

## Verification
- [ ] Semua fakta yang bisa dicocokkan sudah dibandingkan dengan KB.
- [ ] Setiap klaim berisiko tercatat dengan tingkat yang tepat.
- [ ] Setiap temuan punya perbaikan konkret.
- [ ] Versi perbaikan tidak menambah fakta baru dan tetap memakai suara brand.
- [ ] Hal yang tidak bisa diverifikasi dilaporkan terpisah.
