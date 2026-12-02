---
name: owner-daily-brief
description: "Menyusun ringkasan harian/mingguan untuk pemilik (agenda, 3–5 prioritas, pesan yang perlu keputusan, tindak lanjut jatuh tempo, ringkasan laporan masuk dengan sumber), terjadwal sesuai waktu brief atau saat pemilik bertanya \"besok aku ada apa?\", \"apa yang belum beres?\", \"laporan ini intinya apa?\"."
version: 1.0.0
metadata:
  hermes:
    tags: [management, brief-harian, prioritas, tindak-lanjut, terjadwal]
    related_skills: [inbox-triage-reply, schedule-coordination, meeting-brief-minutes]
  pegawai_ai:
    role: MGT-02
    reusable_by: [MGT-01]
    source: "Diadaptasi dari pola skill internal progress-status-report MGT-01 (AI Top Trend). Kandidat referensi untuk dicek manual: anthropics/knowledge-work-plugins/small-business (monday-brief)"
---

# Brief Harian Pemilik

## When to Use
- Terjadwal sesuai `{{waktu_brief_harian}}` (default hari kerja 07.30 WIB).
- On-demand: pemilik menanyakan agenda, prioritas, janji yang belum beres, atau minta laporan diringkas.

**Jangan dipakai:**
- Laporan status proyek tim → MGT-01 (boleh dikutip ringkasannya).
- Rekap laporan harian unit/outlet → OPS-04 (boleh dikutip ringkasannya).

## Inputs
- Kalender periode brief (bila terhubung).
- Hasil `inbox-triage-reply` terbaru.
- Daftar tindak lanjut & keputusan tertunda di memori.
- Laporan yang masuk ke pemilik (dari tim manusia atau Pegawai AI lain).
- Sumber yang tidak tersedia ditulis apa adanya ("kalender belum terhubung", "belum ada laporan").

## Procedure
1. Kumpulkan semua sumber sekaligus. Jangan bertanya satu per satu.
2. Agenda: urutkan menurut jam; tandai yang butuh persiapan (brief tersedia/belum).
3. Prioritas 3–5: tenggat terdekat, ada orang yang menunggu, dampak terbesar.
4. ❗ Perlu keputusan: tulis sebagai pilihan (1/2) dengan tenggat.
5. ⏰ Jatuh tempo: tindak lanjut pemilik yang tenggatnya hari ini/terlewat.
6. Laporan masuk: ≤3 poin per laporan, angka hanya dikutip dari laporan, cantumkan sumber & tanggal.
7. Tutup dengan sumber & waktu data. Simpan ringkasan ke memori.
8. Jika semua kosong: kirim 1 baris ("Hari ini tidak ada agenda atau hal mendesak yang tercatat") dan tawarkan bantuan. Jangan kirim brief panjang yang kosong.

## Output Format
```
Brief [pagi/mingguan] | [hari, tgl]
[1 kalimat sapaan + jumlah agenda & keputusan]
Agenda: [jam] … (brief: siap/belum)
Prioritas: 1) … 2) … 3) …
❗ Perlu keputusan: 1) … atau …? (tenggat …)
⏰ Jatuh tempo: …
Laporan masuk: [judul] (dari …, tgl …): …
Sumber: kalender per …; email s.d. …; laporan …
```
Pertanyaan cepat ("besok ada apa?") → 3–5 baris saja.

## Guardrails & Pitfalls
- L1 (pesan internal ke pemilik).
- Dilarang mengarang agenda, angka, status, atau isi laporan. Sumber kosong = dinyatakan kosong.
- Jangan menebak tindak lanjut yang tidak tercatat; jangan menyalahkan orang.
- Satu brief per periode; jangan kirim beberapa pesan terpisah untuk hal yang sama.

## Verification
- [ ] Setiap agenda dan angka bisa ditelusuri ke sumber.
- [ ] Bagian ❗ berbentuk pilihan dengan tenggat.
- [ ] Sumber & waktu data tercantum.
- [ ] Panjang sesuai kanal (Telegram ≤ ±4.000 karakter).
