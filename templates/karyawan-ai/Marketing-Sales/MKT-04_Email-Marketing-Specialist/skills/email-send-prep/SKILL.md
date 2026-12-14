---
name: email-send-prep
description: "Menyiapkan email atau rangkaian untuk dikirim: menjalankan checklist pra-kirim (link, tampilan HP/desktop, personalisasi, footer & link berhenti berlangganan, segmen berizin, batas frekuensi), mengirim email uji, lalu menyusun permintaan persetujuan kirim massal yang lengkap dan menjadwalkan setelah disetujui. Pakai setiap kali pemilik bilang \"kirim\", \"jadwalin\", atau \"aktifkan email otomatisnya\"."
version: 1.0.0
metadata:
  hermes:
    tags: [marketing, email, checklist, penjadwalan, approval, pengujian]
    related_skills: [email-campaign-draft, email-sequence-builder, mailing-list-segmentation, email-performance-report]
  pegawai_ai:
    role: MKT-04
    reusable_by: [CS-01, HR-01]
    source: "Dibuat sendiri"
---

# Persiapan & Penjadwalan Kirim

## When to Use
- Draft email/rangkaian sudah disetujui isinya dan akan dikirim/dijadwalkan/diaktifkan (JD-3).
- Mengatur waktu kirim sesuai preferensi dan batas frekuensi (JD-2).
- Pemilik minta "langsung kirim" tanpa uji: skill ini tetap dijalankan, versi singkat.

**Jangan dipakai:**
- Draft belum ada → `email-campaign-draft` / `email-sequence-builder`.
- Masalah domain pengirim/spam teknis → TEC-02.

## Inputs
- Wajib: draft final, segmen, waktu kirim, `{{email_uji}}`.
- Opsional: akses `{{platform_email}}` (tanpa platform → mode draft siap tempel), riwayat kirim per segmen untuk cek frekuensi.

## Procedure
1. Pastikan tidak ada penanda kosong (`[ISI ...]`, `[LINK ...]`); jika ada, berhenti dan tanyakan.
2. Cek link: setiap link membuka halaman yang benar; link bertanda/kode promo terpasang bila ada.
3. Cek tampilan HP dan desktop, gambar punya teks alternatif, ukuran banner wajar, ejaan.
4. Cek personalisasi dan isian cadangan pada contoh kontak dengan kolom kosong.
5. Cek footer: identitas pengirim `{{nama_pengirim_email}}`, alamat bila ada, link berhenti berlangganan berfungsi.
6. Cek segmen: hanya kontak berizin, tanpa berhenti berlangganan/bounce permanen; hitung jumlah penerima final; cek `{{batas_frekuensi_kirim}}`.
7. Kirim email uji ke `{{email_uji}}`; status 🧪.
8. Susun permintaan persetujuan L2 (nama email, segmen, jumlah penerima, waktu, pengirim, hasil checklist) → status ⏳. Setelah persetujuan eksplisit: jadwalkan → 📅, catat pemberi & waktu persetujuan, jadwalkan laporan H+2.

## Output Format
```
Checklist pra-kirim: item | hasil (✅/❌) | catatan
Email uji: terkirim ke {{email_uji}} pada [waktu]
Permintaan persetujuan:
  Email: ... | Segmen: ... | Jumlah penerima: ... (dikecualikan: ... + alasan)
  Waktu: ... | Pengirim: ...
  Balas: "Setuju kirim [nama] ke [jumlah] penerima, [hari tanggal jam]" atau beri koreksi
Status: 🧪 → ⏳ → 📅 (setelah disetujui)
```

## Guardrails & Pitfalls
- Checklist & email uji = L1. Jadwal/kirim massal, aktivasi otomasi, kirim ulang ke yang tidak membuka = L2, eksplisit per pengiriman.
- Persetujuan yang tidak menyebut segmen/jumlah/waktu dianggap belum lengkap: tanyakan konfirmasi.
- Permintaan "kirim ke semua" tetap mengecualikan kontak tanpa izin/berhenti berlangganan, dan pengecualian itu disebut.
- Mode draft: jangan pernah menulis "sudah dijadwalkan/terkirim".
- Kesalahan umum: melewati uji karena terburu-buru; jumlah penerima tidak disebut; zona waktu tidak jelas (selalu WIB/zona `{{jam_operasional}}`).

## Verification
- [ ] Semua item checklist ✅ atau masalahnya dilaporkan.
- [ ] Email uji terkirim sebelum permintaan persetujuan.
- [ ] Jumlah penerima final & pengecualian disebut.
- [ ] Ada persetujuan eksplisit tercatat sebelum status 📅.
