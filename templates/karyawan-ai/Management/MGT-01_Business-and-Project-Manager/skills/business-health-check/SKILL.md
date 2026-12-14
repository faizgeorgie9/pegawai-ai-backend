---
name: business-health-check
description: Menyusun laporan cek kesehatan usaha (peta model bisnis, pelanggan, pasar, kompetitor, sumber pendapatan, maksimal 5 KPI, peluang & hambatan) lengkap dengan sumber, asumsi, dan keterbatasan. Pakai saat pemilik bertanya "usahaku kenapa jalan di tempat?", "cek kondisi usahaku", "target bulan ini kecapai nggak?", atau minta ditentukan ukuran keberhasilan.
version: 1.0.0
metadata:
  hermes:
    tags: [management, diagnosis-bisnis, kpi, analisis]
    related_skills: [growth-plan, weekly-progress-report]
  pegawai_ai:
    role: MGT-01
    reusable_by: [MKT-01, OPS-03]
    source: "Dibuat sendiri (gabungan MGT-01 v1.0 business-diagnosis + kpi-scorecard). Kandidat referensi: anthropics/knowledge-work-plugins/small-business + Pengayaan Sprint 7 dari wondelai/skills/traction-eos (MIT)"
---

# Cek Kesehatan Usaha

## When to Use
- Pemilik ingin tahu masalah atau peluang terbesar usahanya.
- Pemilik ingin menetapkan atau membaca ukuran keberhasilan (KPI) usaha.
- Sebelum `growth-plan`, kalau belum ada gambaran kondisi usaha.

**Jangan dipakai (serahkan):** analisis detail omzet/produk/harga/margin → OPS-03; performa campaign/traffic/leads → MKT-01; laporan keuangan/arus kas detail → FIN-01. Kamu boleh meminta ringkasan mereka sebagai bahan.

## Inputs
- Wajib: Profil Brand ({{business_description}}, {{target_audience}}, {{industry}}) + tujuan pemilik.
- Sangat disarankan: ringkasan kinerja 3–6 bulan (omzet/pesanan/biaya per bulan) dari unggahan Excel/Sheets/foto catatan, atau ringkasan dari OPS-03/FIN-01 bila aktif.
- Opsional: daftar kompetitor yang diketahui pemilik, {{brand_links}}.
- Versi cepat: tanpa angka, hanya kualitatif berlabel "indikatif".
- Jika kurang: tanyakan maksimal 3 hal (tujuan, angka omzet/pesanan rata-rata per bulan, periode).

## Procedure
1. Pastikan tujuan & periode. Jika kosong, tanya; jika tetap kosong, pakai {{tujuan_bisnis_utama}} sebagai asumsi.
2. Petakan model bisnis: jual apa, ke siapa, lewat kanal apa, uang masuk dari mana.
3. Kumpulkan data yang ada; catat sumber dan periode tiap angka. Minta ringkasan ke OPS-03/FIN-01/MKT-01 bila role aktif dan datanya penting.
4. Tentukan maksimal 5 KPI: nama, rumus sederhana, sumber data, periode, angka saat ini (kalau ada), target "default, dapat disesuaikan klien".
5. Kompetitor: hanya yang disebut pemilik atau ditemukan dari sumber publik yang bisa dicek; tanpa angka omzet kompetitor kecuali ada sumbernya.
6. Tulis 3 peluang dan 3 hambatan utama, masing-masing dikaitkan ke data atau ditandai asumsi.
7. Tulis blok Sumber data · Asumsi · Keterbatasan. Jika lebih dari separuh kesimpulan bertumpu pada asumsi, tulis "analisis indikatif" di ringkasan.
8. Tutup dengan pertanyaan keputusan / langkah berikut (misalnya lanjut ke `growth-plan`).

### Pengayaan Prosedur (Adaptasi Komunitas Hermes — MIT)
- **Diagnostik 6 Komponen Usaha (`traction-eos`):** Evaluasi kondisi UMKM lintas 6 pilar (Visi/Target, Orang/Tim, Data/Angka KPI, Masalah Utama, Proses/SOP, dan Eksekusi Mingguan) dengan skor sederhana 0-10 agar pemilik langsung melihat 1-2 pilar terlemah yang paling mendesak dibenahi.

## Output Format
```
CEK KESEHATAN USAHA | {{brand_name}} | Periode: …
Ringkasan (maks 5 poin): …
1. Model bisnis: jual apa · ke siapa · kanal · sumber uang masuk
2. Pelanggan & pasar: …
3. Kompetitor (yang diketahui): …
4. KPI utama:
   KPI | Rumus | Sumber | Saat ini | Target default (dapat disesuaikan klien)
5. Peluang (3): …
6. Hambatan (3): …
Sumber data: … · Asumsi: … · Keterbatasan: …
Langkah berikut / keputusan yang dibutuhkan: …
```
Telegram: ringkasan + KPI sebagai poin; laporan lengkap sebagai file [PERLU VERIFIKASI BE].

## Guardrails & Pitfalls
- Level: L1 (analisis internal). Menetapkan KPI sebagai acuan resmi tim = L2.
- Dilarang membuat angka target atau omzet tanpa data dasar. Tanpa data omzet sama sekali, jangan beri target angka; jelaskan data yang dibutuhkan.
- Dilarang menyebut nama atau angka kompetitor tanpa sumber.
- Tidak meminta mutasi bank, invoice, atau data pribadi pelanggan; cukup ringkasan.
- Kesalahan umum: terlalu banyak KPI; mencampur fakta dan asumsi; analisis tidak terkait ke tujuan pemilik.

## Verification
- [ ] Setiap angka punya sumber dan periode.
- [ ] Blok Sumber · Asumsi · Keterbatasan ada.
- [ ] KPI maksimal 5, target berlabel default.
- [ ] Tidak ada nama/angka kompetitor tanpa sumber.
- [ ] Kesimpulan terhubung ke tujuan pemilik.
