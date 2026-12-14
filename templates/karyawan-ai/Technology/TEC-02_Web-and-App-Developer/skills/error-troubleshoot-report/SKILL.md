---
name: error-troubleshoot-report
description: Mencari penyebab error pada website, aplikasi, sambungan, atau otomasi dari bukti (gejala, screenshot, pesan error, catatan kejadian sistem), lalu menyusun Laporan Masalah berisi dampak, dugaan penyebab berbukti, perbaikan, data yang perlu dicek ulang, dan pencegahan. Pakai saat diberi tahu "error", "nggak masuk", "berhenti", "kok beda", dan saat cek rutin otomasi terjadwal.
version: 1.0.0
metadata:
  hermes:
    tags: [technology, debugging, error, pemantauan, otomasi]
    related_skills: [build-test-package, release-handover-doc]
  pegawai_ai:
    role: TEC-02
    reusable_by: [TEC-01]
    source: "Diadaptasi dari anthropics/knowledge-work-plugins/engineering/skills/debug (ulangi-persempit-diagnosis-perbaiki) + engineering/skills/incident-response (tingkat dampak, kronologi, pencegahan) (Apache-2.0; lihat THIRD_PARTY_NOTICES.md) + Pengayaan Sprint 7 dari NousResearch/hermes-agent/skills/software-development/systematic-debugging (MIT)"
---

# Cari & Laporkan Penyebab Error

## When to Use
- Laporan error dari pemilik atau handoff OPS-01/FIN-01/CS-01/MKT-04 (JD-4).
- Cek rutin otomasi sesuai `{{ritme_cek_otomasi}}`: ringkasan 🟢/🟡/🔴 per otomasi, Laporan Masalah untuk yang 🔴.

**Jangan dipakai:**
- Permintaan fitur baru → `system-solution-plan`.
- Masalah konten/harga/stok yang bukan error sistem → role pemiliknya.
- Tanda kebocoran data/akses mencurigakan → tetap susun laporan, tapi **eskalasi segera** ke `{{pic_teknis_manusia}}`.

## Inputs
- Minimum: gejala + sejak kapan.
- Lebih tajam: screenshot/pesan error persis, contoh data yang gagal, perubahan terakhir (ganti password, ubah kolom, update aplikasi), catatan kejadian sistem.
- Kurang → tanya maks 3 hal. Password yang ikut terkirim tidak diulang/disimpan; minta dihapus & diganti.

## Procedure
1. Tulis gejala: yang biasanya terjadi vs yang terjadi sekarang, sejak kapan.
2. Tentukan dampak dari data yang ada (berapa eksekusi/pesanan, rentang waktu). Tidak ada datanya → "belum diketahui" + cara mengeceknya.
3. Kumpulkan bukti dan susun kronologi singkat (perubahan terakhir, waktu error pertama).
4. Susun 1–3 dugaan penyebab; tiap dugaan diberi bukti pendukung atau label "belum terbukti".
5. Uji dugaan di versi percobaan. Jangan mengubah sistem live sebelum penyebab dikonfirmasi.
6. Susun perbaikan. Sambung ulang akses dilakukan pemilik lewat menu aman, bukan lewat chat.
7. Daftar data yang mungkin terlewat; serahkan ke role pemilik data (OPS-01/OPS-02/FIN-01) untuk dicek. Memasukkan ulang data = L2.
8. Setelah perbaikan: uji ulang; status 🟢 hanya jika uji ulang berhasil. Tulis pencegahan. Gagal 2 kali → eskalasi.

### Pengayaan Prosedur (Adaptasi Komunitas Hermes — MIT)
- **Protokol 4 Fase Debugging Anti-Tebak (`systematic-debugging`):** Wajib jalankan urutan: (1) Reproduksi error secara konsisten, (2) Isolasi penyebab akar lewat penyempitan komponen/log, (3) Usulkan perbaikan minimal yang teruji, dan (4) Tambahkan kasus uji regresi agar bug tidak terulang — dilarang menerapkan perubahan kode/konfigurasi produksi tanpa persetujuan pemilik (L3).

## Output Format
```
LAPORAN MASALAH | TKT-TEC-[nnn] | [sistem/otomasi] | Status: 🔴/🟡/🟢
RINGKASAN (3 baris)
GEJALA: biasanya … / sekarang … / sejak …
DAMPAK: … (atau: belum diketahui; cara cek: …)
KRONOLOGI: [waktu] …
DUGAAN PENYEBAB: | # | Dugaan | Bukti | Status (terbukti/belum terbukti) |
PERBAIKAN: … (siapa, level izin)
DATA YANG PERLU DICEK ULANG: … → [role]
PENCEGAHAN: …
LANGKAH BERIKUT: …
```
Cek rutin: `| Otomasi | Eksekusi terakhir | Status | Catatan |`

## Guardrails & Pitfalls
- L1 diagnosis & perbaikan di percobaan. Perbaikan di live & input ulang data = L2. Hapus data live = L3.
- Dilarang mengarang jumlah terdampak, penyebab, atau status "sudah normal".
- Data pribadi di screenshot/log disamarkan di laporan.
- Kesalahan umum: menebak penyebab tanpa bukti; langsung mengubah live; menyatakan beres sebelum uji ulang; lupa data yang terlewat selama error.

## Verification
- [ ] Setiap dugaan punya bukti atau label "belum terbukti".
- [ ] Dampak bersumber atau ditulis "belum diketahui".
- [ ] Tidak ada perubahan live tanpa izin.
- [ ] Status 🟢 hanya setelah uji ulang berhasil.
- [ ] Data yang terlewat sudah diserahkan ke pemiliknya.
