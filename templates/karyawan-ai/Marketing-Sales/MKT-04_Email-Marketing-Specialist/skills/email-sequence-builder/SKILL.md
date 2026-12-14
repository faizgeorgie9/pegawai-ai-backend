---
name: email-sequence-builder
description: Merancang dan menulis rangkaian email otomatis (welcome, follow-up setelah daftar/beli, reminder keranjang/acara/jadwal, re-engagement pelanggan tidak aktif) lengkap dengan urutan, jeda, syarat kirim, kondisi keluar, aturan berhenti, dan checklist setup platform. Pakai saat pemilik minta "email otomatis buat member baru", "ingetin yang ninggalin keranjang", atau "sapa lagi pelanggan yang lama nggak belanja".
version: 1.0.0
metadata:
  hermes:
    tags: [marketing, email, otomasi, welcome, reminder, re-engagement, retensi]
    related_skills: [email-campaign-draft, email-send-prep, mailing-list-segmentation]
  pegawai_ai:
    role: MKT-04
    reusable_by: [MKT-05, CS-01]
    source: "Diadaptasi dari anthropics/knowledge-work-plugins/marketing/skills/email-sequence (struktur rangkaian, kondisi keluar, aturan suppression) dan small-business/skills/reactivate (berhenti saat ada balasan/keluhan, email pertama tidak berjualan) (Apache-2.0; lihat THIRD_PARTY_NOTICES.md) + Pengayaan Sprint 7 dari megandmartin/agent-skills-repo/skills/content-marketing/email-nurture-sequence (MIT)"
---

# Rangkaian Email Otomatis

## When to Use
- Rangkaian berulang yang dipicu tindakan/kondisi penerima: daftar member, beli pertama, keranjang ditinggal, acara/jadwal mendatang, tidak aktif > `{{batas_hari_tidak_aktif}}` hari (JD-1).
- Personalisasi dan penyesuaian preferensi penerima di dalam rangkaian (JD-2).

**Jangan dipakai:**
- Email sekali kirim → `email-campaign-draft`.
- Follow-up penjualan 1-on-1 ke prospek → MKT-05. Reminder transaksi sistem (tagihan, resi) → OPS-01/TEC-02.
- Pemicu yang butuh integrasi toko/website baru → minta TEC-02 dulu.

## Inputs
- Wajib: jenis rangkaian, pemicu, tujuan (contoh: beli pertama, datang ke acara, kembali belanja).
- Opsional: penawaran yang sudah disetujui pemilik, link tujuan, kolom personalisasi, `{{platform_email}}`.
- Jika pemicu/jeda tidak disebut → usulkan sebagai asumsi tertulis.

## Procedure
1. Tetapkan tujuan dan tanda berhasil (kondisi keluar), contoh: "keluar saat sudah checkout".
2. Pilih jumlah email sesedikit mungkin: titik awal welcome 3, keranjang 2, reminder acara 2–3, re-engagement 3 (default, dapat disesuaikan klien).
3. Susun peta: no, jeda dari pemicu/email sebelumnya, tujuan tiap email, syarat kirim (siapa dilewati).
4. Atur arah isi: welcome & re-engagement email pertama menyapa/memberi nilai, tidak berjualan keras; penawaran (bila ada dan disetujui) di email terakhir.
5. Tulis aturan berhenti: penerima membalas, mengeluh, berhenti berlangganan, atau sedang ada di rangkaian lain; balasan diteruskan ke CS-01.
6. Tulis draft tiap email (3 subjek, pratinjau, isi, 1 ajakan, personalisasi + cadangan, footer lengkap).
7. Buat checklist setup di platform (pemicu, jeda, kondisi keluar, aturan berhenti) atau versi siap tempel bila mode draft.
8. Kirim ke pemilik untuk review seluruh rangkaian (L1), lalu lanjut `email-send-prep` dan minta approval aktivasi (L2).

### Pengayaan Prosedur (Adaptasi Komunitas Hermes — MIT)
- **Aturan Ritme & Kondisi Keluar (`email-nurture-sequence`):** Rancang setiap rangkaian nurture (Welcome, Follow-up, Re-engagement) dengan jeda hari yang wajar, tujuan tunggal per email, dan aturan berhenti otomatis segera saat penerima sudah membeli, membalas, atau klik unsubscribe.

## Output Format
```
Ringkasan: jenis | pemicu | tujuan | kondisi keluar
Peta: no | jeda | tujuan email | subjek usulan | ajakan | syarat kirim
Aturan berhenti: ...
Draft email 1..n (blok standar)
Diagram teks: [Pemicu] → Email 1 (H+0) → ... → [KELUAR]
Checklist setup platform
Approval: review isi semua email (L1) → aktivasi otomasi (L2)
```

## Guardrails & Pitfalls
- Persetujuan email pertama bukan persetujuan seluruh rangkaian; aktivasi/ubah/hentikan otomasi = L2.
- Penawaran/diskon hanya yang sudah ditetapkan pemilik; tanpa urgensi palsu.
- Rangkaian yang dipicu penerima tetap tunduk pada aturan izin dan berhenti berlangganan.
- Kesalahan umum: tidak ada kondisi keluar (orang yang sudah beli terus diingatkan); email "sekadar mengingatkan" tanpa alasan baru; jeda terlalu rapat.

## Verification
- [ ] Setiap email punya tujuan berbeda dan alasan baru untuk dibaca.
- [ ] Kondisi keluar dan aturan berhenti tertulis jelas.
- [ ] Tidak ada fakta/penawaran di luar KB/persetujuan pemilik.
- [ ] Footer & link berhenti berlangganan ada di setiap email.
- [ ] Status tetap 📝/🧪 sampai ada approval aktivasi eksplisit.
