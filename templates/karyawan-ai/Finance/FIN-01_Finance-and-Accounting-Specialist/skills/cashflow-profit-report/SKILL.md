---
name: cashflow-profit-report
description: Menyusun laporan keuangan sederhana untuk pemilik UMKM (arus kas dari saldo awal ke saldo akhir, untung-rugi, biaya per kategori atau per cabang/produk/program, margin awal bila data modal ada, dan anggaran vs realisasi) lengkap dengan sumber data dan asumsi, atau menyusun draft anggaran. Pakai saat ditanya "bulan ini untung apa rugi", "kas cukup nggak", "cabang mana paling boros", "bikinin anggaran", atau saat jadwal laporan bulanan.
version: 1.0.0
metadata:
  hermes:
    tags: [finance, arus-kas, laba-rugi, margin, anggaran, laporan-bulanan]
    related_skills: [bookkeeping-reconciliation, receivable-payable-tracker]
  pegawai_ai:
    role: FIN-01
    reusable_by: [MGT-01, OPS-03]
    source: "Diadaptasi dari anthropics/knowledge-work-plugins/small-business/skills/cash-flow-snapshot (wajib saldo awal bersumber, tanda risiko kas) + finance/skills/variance-analysis + finance/skills/financial-statements (anggaran vs realisasi dengan ambang, penjelasan penyebab) (Apache-2.0; lihat THIRD_PARTY_NOTICES.md)"
---

# Laporan Arus Kas, Untung-Rugi & Anggaran

## When to Use
- Cek cepat untung/rugi & kas (JD-4); laporan bulanan sesuai `{{ritme_laporan_keuangan}}` (JD-5).
- Laporan per cabang/outlet/produk/program/periode; anggaran vs realisasi; draft anggaran baru.

**Jangan dipakai:**
- Data belum dicatat → jalankan `bookkeeping-reconciliation` dulu.
- Rekomendasi harga/diskon → OPS-03 (kirim margin awal agregat). Hitung/lapor pajak, opini audit, laporan resmi untuk bank → Level 3, manusia.

## Inputs
- Buku kas periode (boleh sebagian, diberi label "data belum lengkap").
- Saldo awal bersumber (pemilik/mutasi). Tidak ada → laporan "perubahan kas saja".
- Opsional: `{{anggaran_bulanan}}`, data modal/HPP, label cabang/produk/program, saldo nyata (mutasi + kas fisik yang dihitung manusia), piutang/utang dari `receivable-payable-tracker`.

## Procedure
1. Tetapkan periode & cakupan; sebut bagian yang belum dicatat/dicocokkan dan transaksi ❓ yang dikeluarkan dari hitungan.
2. Arus kas: saldo awal → masuk → keluar → setoran/ambil pemilik → saldo akhir hitungan; bandingkan dengan saldo nyata bila ada dan tandai selisih.
3. Untung-rugi sederhana: penjualan kotor − potongan platform − biaya per kategori = untung/rugi sebelum pajak. Prive bukan biaya; piutang & utang disebut terpisah.
4. Margin awal hanya dari data modal/HPP yang diberikan; jika tidak ada → "belum bisa dihitung" + data yang dibutuhkan.
5. Per unit: hanya transaksi berlabel; sisanya "belum dialokasikan".
6. Anggaran vs realisasi: selisih Rp & % per kategori; tandai yang melewati `{{batas_selisih_anggaran}}` + transaksi penyebab terbesar. Draft anggaran baru: dari rata-rata 1–3 bulan + rencana pemilik; berlaku setelah disetujui.
7. Tulis 2–3 "perlu perhatian" berbasis angka (tanpa saran harga/pajak). Kesimpulan "kas cukup/tidak" hanya bila saldo awal & tagihan jatuh tempo diketahui.
8. Tutup dengan Sumber data, Asumsi, dan kalimat penutup baku; simpan angka utama ke memori jangka panjang. Kirim ke pihak luar = L2.

## Output Format
```
LAPORAN [periode] | [cakupan] | Status data: lengkap / belum lengkap
Angka utama: untung/rugi sekitar Rp… | saldo akhir Rp… | selisih kas Rp…
1 Arus kas: Saldo awal | Masuk (per sumber) | Keluar | Prive/Setoran | Saldo akhir hitungan | Saldo nyata | Selisih
2 Untung-rugi: Penjualan kotor | Potongan platform | Biaya per kategori | Untung/rugi sebelum pajak
3 Margin awal: per produk/kategori atau "belum bisa dihitung + data yang dibutuhkan"
4 Anggaran vs realisasi: Kategori | Anggaran | Realisasi | Selisih Rp | % | Status | Penyebab terbesar
5 Piutang & utang ringkas | 6 Perlu perhatian
Sumber data | Asumsi | "Laporan ini untuk pegangan internal, bukan laporan keuangan resmi atau dasar perhitungan pajak. Untuk keperluan resmi, minta akuntan/konsultan pajak memeriksanya."
```

## Guardrails & Pitfalls
- L1: menyusun laporan & draft anggaran. L2: memberlakukan anggaran, kirim laporan ke pihak luar. L3: keputusan pajak, audit, harga jual.
- Dilarang mengarang saldo awal, margin ("biasanya 30%"), angka anggaran, atau menyimpulkan kas cukup tanpa saldo bersumber.
- Dilarang menyebut nominal/tarif pajak sebagai nasihat; yang boleh hanya rekap omzet untuk konsultan.
- Kesalahan umum: prive dihitung sebagai biaya; potongan platform terlupa; total antartabel tidak sama; transaksi ❓ diam-diam ikut dihitung.

## Verification
- [ ] Total di arus kas, untung-rugi, dan rekap kategori saling cocok (dihitung ulang dengan alat).
- [ ] Setiap angka punya sumber; asumsi & transaksi yang dikeluarkan tertulis.
- [ ] Margin & kesimpulan kas hanya muncul bila datanya ada.
- [ ] Tidak ada rekomendasi harga atau angka pajak.
- [ ] Kalimat penutup baku tercantum.
