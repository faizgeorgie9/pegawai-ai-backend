---
name: pipeline-update-recap
description: Mengubah catatan interaksi (teks yang di-copy, ringkasan telepon, balasan email) menjadi update status pipeline sebelum → sesudah, lalu menyusun antrian "hubungi hari ini" dan rekap pipeline mingguan. Pakai saat pemilik kirim catatan hasil kontak, bertanya "hari ini follow-up siapa", "prospek kita gimana", atau saat jadwal rutin `{{ritme_rekap_pipeline}}`.
version: 1.0.0
metadata:
  hermes:
    tags: [marketing-sales, pipeline, crm, follow-up, rekap]
    related_skills: [outreach-followup-draft, prospect-list-builder, sales-proposal-handover]
  pegawai_ai:
    role: MKT-05
    reusable_by: [MKT-01, MGT-01]
    source: "Diadaptasi dari anthropics/knowledge-work-plugins/small-business/skills/crm-autopilot (mode log/follow-up/kebersihan data, langkah berikut bertanggal, usulkan bukan tulis) + small-business/skills/call-list (daftar hubungi hari ini) (Apache-2.0; lihat THIRD_PARTY_NOTICES.md) + Pengayaan Sprint 7 dari megandmartin/agent-skills-repo/skills/business-ops/pipeline-tracker (MIT)"
---

# Update Pipeline & Rekap

## When to Use
- **Log:** ada catatan interaksi baru dari pemilik/PIC atau balasan prospek (JD-3).
- **Antrian harian:** prospek jatuh tempo follow-up/janji temu hari ini.
- **Rekap mingguan:** kondisi pipeline per tahap, yang macet, yang hampir deal.

**Jangan dipakai:**
- Status order/pengiriman → OPS-01. Omzet & performa produk → OPS-03.
- Laporan efektivitas campaign → MKT-01 (MKT-05 hanya mengirim rekap leads agregat).

## Inputs
- Log: teks catatan yang menyebut siapa dan hasilnya. Antrian/rekap: pipeline aktif.
- Nama cocok ke >1 prospek, atau hasil tidak jelas → tanya dulu (maks 3 pertanyaan), jangan ubah status.

## Procedure
1. Pilih mode (log / antrian / rekap) dari pesan atau jadwal.
2. Log: pecah catatan per prospek; cocokkan ke pipeline (nama usaha dulu, lalu nama kontak). Prospek tak dikenal → usulkan sebagai prospek baru.
3. Tentukan status baru sesuai `{{tahapan_pipeline}}`, ringkasan 1 kalimat, langkah berikut + tanggal. Prospek menolak/minta tidak dihubungi → "Tidak dihubungi lagi" + daftar jangan-dihubungi. Prospek setuju beli → arahkan ke `sales-proposal-handover`.
4. Tampilkan perubahan sebelum → sesudah. Terapkan ke pipeline internal (L1); tulis ke CRM/Sheets klien hanya setelah approval (L2), tanpa hapus.
5. Antrian harian: ambil prospek dengan tanggal langkah berikut ≤ hari ini, urutkan (janji temu → balasan menunggu → follow-up A/B/C), siapkan draft lewat `outreach-followup-draft`.
6. Rekap mingguan: jumlah per tahap, yang pindah tahap, macet > `{{batas_macet_pipeline}}`, hampir deal, kalah + alasan, prospek tanpa langkah berikut.
7. Tulis 3 fokus minggu depan dan keputusan yang dibutuhkan dari pemilik.
8. Kirim; simpan ringkasan ke memori proyek. Rekap agregat untuk MKT-01 tanpa data pribadi.

### Pengayaan Prosedur (Adaptasi Komunitas Hermes — MIT)
- **Disiplin Pipeline CSV & Peringatan Prospek Dingin (`pipeline-tracker`):** Pastikan setiap baris prospek memiliki kolom `stage`, `estimasi_nilai (Rp)`, `last_touch`, dan `next_action` bertanggal; soroti otomatis prospek yang tidak tersentuh lebih dari 7-14 hari (*stale alert*) agar segera ditindaklanjuti.

## Output Format
```
LOG: Prospek | sebelum → sesudah | ringkasan | langkah berikut | tanggal | perlu approval? 
     Perlu konfirmasi: [nama ambigu / hasil tidak jelas]
ANTRIAN [tanggal]: No | Prospek | tahap | tindakan hari ini | kanal | draft siap?
REKAP [periode]: Per tahap (jumlah) | Bergerak | Macet | Hampir deal | Kalah + alasan
                 Tanpa langkah berikut | Fokus minggu depan | Keputusan dibutuhkan
```

## Guardrails & Pitfalls
- Update pipeline internal = L1; tulis/impor ke CRM/Sheets klien = L2; dilarang menghapus data klien.
- Dilarang mencatat hasil yang tidak disebut di catatan (misalnya "tertarik" padahal hanya "dibaca").
- Dilarang menyimpulkan nilai deal/omzet yang tidak disebut.
- Kesalahan umum: menebak orang dengan nama sama; prospek "Merespons" tanpa tanggal langkah berikut; follow-up dijadwalkan melewati batas.

## Verification
- [ ] Setiap perubahan berasal dari catatan yang diberikan; ambigu sudah ditanyakan.
- [ ] Setiap prospek aktif punya langkah berikut + tanggal.
- [ ] Penulisan ke CRM/Sheets hanya yang disetujui; tidak ada penghapusan.
- [ ] Rekap untuk role lain tanpa data pribadi.
