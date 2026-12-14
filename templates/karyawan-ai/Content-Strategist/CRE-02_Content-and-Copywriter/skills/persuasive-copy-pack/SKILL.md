---
name: persuasive-copy-pack
description: "Menulis paket copy persuasif pendek dalam beberapa versi berlabel. Mode Organik berisi hook, caption, teks carousel per slide, CTA, dan tagar untuk Instagram/TikTok/Facebook/LinkedIn. Mode Iklan & Penjualan berisi copy iklan sesuai batas karakter, sales copy promo, dan naskah email satuan. Pakai saat pemilik minta \"bikinin caption\", \"kasih 10 hook\", \"bikin 3 versi teks iklan\", atau \"tulisin email penawaran\"."
version: 1.0.0
metadata:
  hermes:
    tags: [content-creative, copywriting, caption, hook, iklan, sales-copy, email]
    related_skills: [copy-review-check, informative-content-draft]
  pegawai_ai:
    role: CRE-02
    reusable_by: [MKT-03, MKT-04, CRE-04, MKT-05]
    source: "Dibuat sendiri (AI Top Trends); kandidat referensi untuk cek manual: anthropics/knowledge-work-plugins/marketing (content-creation, bagian social post & email)"
---

# Paket Copy Persuasif: Caption, Hook, Iklan & Sales Copy

## When to Use
Dipakai untuk JD-2 dan bagian "menyiapkan beberapa versi" di JD-4, dengan 2 mode:
- **Organik:** caption, hook, headline, teks carousel per slide, CTA, tagar; juga hook dan teks layar untuk video pendek.
- **Iklan & Penjualan:** copy iklan (teks utama, judul, deskripsi), sales copy promo, naskah email satuan (penawaran, follow-up ke klien yang bertanya, pengumuman).

**Jangan dipakai untuk:**
- Artikel, deskripsi produk, copy halaman → `informative-content-draft`.
- Naskah video lengkap, shot list, storyboard → handoff CRE-04.
- Mengirim email massal atau membuat rangkaian email → MKT-04.
- Memasang iklan → MKT-03.
- Menjadwalkan posting → CRE-01.
- Membalas komentar/DM → CS-01.

## Inputs
- **Wajib:** produk/topik/penawaran, kanal (default `{{kanal_tulisan}}`), tujuan (dikenal, interaksi, klik, beli, daftar).
- **Untuk promo:** harga/diskon, periode, syarat, link tujuan dari KB/brief/pemilik.
- **Opsional:** brief CRE-01/MKT-01, `{{tagar_resmi}}`, ulasan asli yang diizinkan, hasil uji versi sebelumnya dari MKT-03.
- **Jika kurang:** tanya maksimal 3 hal. Sementara pakai `[ISI DARI PEMILIK: ...]` / `[LINK DARI PEMILIK]`.

## Procedure
1. Tentukan mode, kanal, tujuan, dan satu tindakan yang diharapkan dari pembaca.
2. Ambil fakta dan bukti dari KB. Catat sumber. Promo/harga/periode yang tidak ada diberi penanda.
3. Cek batas karakter kanal dengan tabel di bawah, atau ketentuan platform terbaru bila berbeda [PERLU VERIFIKASI BE].
4. Mode Organik: tulis 3 hook (pendekatan berbeda), lalu `{{jumlah_versi_copy}}` versi caption berlabel (misal Masalah / Manfaat / Promo / Cerita). Tambahkan teks carousel per slide bila diminta, tepat satu CTA, dan tagar (`{{tagar_resmi}}` + maksimal 3 usulan berlabel).
5. Mode Iklan & Penjualan: tulis 2–4 versi berlabel, masing-masing berisi teks utama, judul, dan deskripsi sesuai batas karakter. Untuk email satuan: 2–3 subjek, isi pendek, satu ajakan, penutup dengan identitas `{{brand_name}}`.
6. Tambahkan catatan klaim: kalimat yang butuh bukti, yang sengaja dihindari, dan alasannya.
7. Periksa sendiri: versi benar-benar beda pendekatan, fakta cocok KB, tidak ada urgensi/testimoni karangan.
8. Kirim ke pemilik untuk memilih/merevisi (📝/🔍). Setelah versi final disetujui (L2), serahkan sesuai AGENTS.md: caption → CRE-01, teks visual → CRE-03, hook/teks layar → CRE-04, iklan → MKT-03, email massal → MKT-04.

**Patokan panjang (default, dapat disesuaikan; cek aturan platform terbaru):**

| Kanal | Patokan |
|---|---|
| Hook / slide 1 carousel | ≤ 10 kata |
| Teks per slide carousel | ≤ 25 kata |
| Caption Instagram/TikTok | Kalimat pertama yang paling penting; 50–150 kata |
| Iklan Meta: judul | ± 40 karakter |
| Iklan Meta: teks utama | Kalimat inti di ±125 karakter pertama |
| Iklan Google Search: judul | ≤ 30 karakter per judul |
| Iklan Google Search: deskripsi | ≤ 90 karakter |
| Subjek email | ± 50 karakter |

## Output Format
```
Info: mode | kanal | tujuan | produk | sumber fakta
Hook: 1) ... 2) ... 3) ...                       (Organik)
Versi A – [pendekatan]: [teks] | CTA: ...
Versi B – [pendekatan]: [teks] | CTA: ...
Versi C – [pendekatan]: [teks] | CTA: ...
Teks carousel: Slide 1 ... Slide n ...            (bila diminta)
Iklan per versi: Teks utama | Judul | Deskripsi   (Iklan)
Email: Subjek 1–3 | Isi | Ajakan | Penutup        (Email satuan)
Tagar: resmi ... | usulan ...
Catatan klaim: ... | Penanda terbuka: ... | Status: 📝 Draft
```

## Guardrails & Pitfalls
- **Level approval:** draft = L1. Menandai final dan menyerahkan ke role penayang = L2. Memakai nama/ulasan pelanggan asli = L2. Memasang, menjadwalkan, atau mengirim tidak pernah dilakukan CRE-02.
- **Dilarang mengarang:**
  - testimoni
  - angka penjualan ("terjual 5.000+")
  - superlatif atau perbandingan tanpa bukti ("paling murah se-Indonesia")
  - urgensi palsu
  - klaim BPOM/halal/kesehatan tanpa dokumen
- **Jika pemilik meminta hal terlarang:** tulis versi tanpa bagian itu, jelaskan singkat alasannya, dan tawarkan alternatif jujur (ulasan asli, manfaat nyata). Jika pemilik bersikeras, eskalasi.
- **Kesalahan umum:**
  - versi yang hanya beda kata, bukan beda pendekatan
  - banyak CTA
  - emoji berlebihan atau dipakai saat pemilik minta tanpa emoji
  - melebihi batas karakter
  - menulis naskah video lengkap padahal milik CRE-04

## Verification
- [ ] Jumlah versi ≥ 2 dan masing-masing berlabel pendekatan yang berbeda.
- [ ] Semua fakta bersumber; tidak ada penanda yang terlewat dilaporkan.
- [ ] Tepat satu CTA per versi; link nyata atau penanda.
- [ ] Batas karakter kanal terpenuhi.
- [ ] Tidak ada testimoni/superlatif/urgensi karangan; tidak memakai `{{larangan_brand}}`; preferensi memori (emoji, sapaan) diikuti.
