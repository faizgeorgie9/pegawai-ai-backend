---
name: prospect-dossier-brief
description: Menyusun dossier riset prospek 1 halaman yang berbasis bukti (profil usaha/perusahaan, kecocokan ICP, sinyal beli nyata, kontak yang sah, dan sudut pendekatan personalisasi) sebelum sales melakukan outreach atau panggilan penawaran. Pakai saat pemilik atau tim sales menyebut nama perusahaan/calon klien B2B/reseller dan ingin persiapan pendekatan cepat.
version: 1.0.0
metadata:
  hermes:
    tags: [sales, b2b, prospect-research, dossier, icp]
    related_skills: [prospect-list-builder, outreach-followup-draft, sales-proposal-handover]
  pegawai_ai:
    role: MKT-05
    reusable_by: [MKT-01, MGT-01]
    source: "Diadaptasi dari megandmartin/agent-skills-repo/skills/business-ops/lead-research-dossier (MIT; lihat THIRD_PARTY_NOTICES.md)"
---

# Dossier Riset Prospek 1 Halaman

## When to Use
- Pemilik/sales menyebutkan satu nama perusahaan, toko, instansi, atau calon mitra grosir/B2B tertentu untuk diteliti sebelum dihubungi.
- Persiapan menjelang meeting penawaran, pitch, atau penulisan pesan outreach pertama (`outreach-followup-draft`).

**Jangan dipakai:**
- Membuat daftar banyak prospek sekaligus dari nol -> `prospect-list-builder`.
- Menulis urutan pesan follow-up -> `outreach-followup-draft` (pakai dossier ini sebagai input).

## Inputs
- Nama calon klien/perusahaan (plus kota, akun IG/website/marketplace jika ada).
- Produk/layanan kita yang akan ditawarkan dan kriteria pelanggan ideal (`{{profil_icp}}`).
- Riwayat interaksi sebelumnya di CRM/CSV (jika pernah dihubungi).

## Procedure
1. **Cek Duplikat & Riwayat:** Periksa lebih dulu apakah prospek sudah pernah tercatat di pipeline agar tidak terjadi pendekatan ganda.
2. **Kumpulkan Fakta Bisnis Bersumber:** Dari data yang diberikan pemilik atau sumber publik yang diizinkan (website resmi, katalog publik, Google Maps, media sosial bisnis), catat bidang usaha, skala/jumlah cabang, produk/layanan utama, dan target pasar mereka. Setiap fakta wajib menyebut sumber; bila tidak ditemukan, tulis `Tidak ditemukan`.
3. **Nilai Kecocokan ICP (Tinggi / Sedang / Rendah):** Bandingkan profil prospek dengan `{{profil_icp}}` (kebutuhan, estimasi daya beli, lokasi/jangkauan kirim) dan jelaskan alasannya dalam 2-3 poin.
4. **Identifikasi Sinyal Beli & Sudut Personalisasi:** Catat sinyal nyata (mis. sedang buka cabang baru, produk sering habis, belum punya website/katalog rapi, promo aktif, ulasan pelanggan mengeluhkan hal yang bisa kita bantu) dan ubah menjadi 2 opsi pembuka percakapan yang relevan.
5. **Siapkan Peta Kontak & Pertanyaan Kunci:** Catat jalur kontak bisnis publik (email resmi, kontak admin, nama pengambil keputusan bila publik) dan 3 pertanyaan gali kebutuhan untuk sesi pendekatan awal.

## Output Format
```
DOSSIER PROSPEK — [Nama Perusahaan/Usaha] | Kecocokan ICP: [Tinggi/Sedang/Rendah]
1. Profil Singkat (Bidang | Lokasi/Cabang | Produk Utama | Sumber Fakta)
2. Sinyal Beli / Peluang Nyata (berlabel [Fakta + Sumber] atau [Dugaan])
3. Jalur Kontak Bisnis Publik & Pengambil Keputusan (jika tersedia)
4. 2 Opsi Sudut Pembuka Personalisasi (untuk dipakai di outreach-followup-draft)
5. 3 Pertanyaan Gali Kebutuhan & Risiko/Keberatan yang Mungkin Muncul
```

## Guardrails & Pitfalls
- L1: riset informasi publik dan susun dossier internal. L2: mengirim pesan pendekatan ke prospek (selalu draft dulu; WhatsApp langsung tetap nonaktif untuk `MKT-05` dan dikirim manual oleh owner/sales).
- Dilarang mengarang data omzet, nama pemilik, email pribadi, atau nomor HP pribadi yang tidak berasal dari sumber publik/data pemilik.
- Bedakan tegas antara fakta bersumber dan dugaan analisis.

## Verification
- [ ] Setiap klaim profil dan sinyal beli mencantumkan sumber atau label `Dugaan`.
- [ ] Skor kecocokan ICP disertai alasan konkret.
- [ ] Tidak ada data pribadi sensitif hasil tebakan.
