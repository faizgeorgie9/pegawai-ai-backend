---
name: doc-meeting-action-extractor
description: Mengekstrak daftar tugas (action items), keputusan penting, pemilik tugas (PIC), tenggat waktu, dan risiko/hambatan secara terstruktur dari dokumen panjang, PDF, transkrip rapat, atau rekap chat operasional lintas unit. Pakai saat pemilik mengirim notulen/dokumen proyek dan meminta "ambilkan poin tugasnya siapa kerjakan apa dan kapan deadline-nya".
version: 1.0.0
metadata:
  hermes:
    tags: [operations, admin, action-items, meeting-notes, project-admin]
    related_skills: [admin-records-tracker, ops-report-recap, sop-process-doc]
  pegawai_ai:
    role: OPS-04
    reusable_by: [MGT-01, MGT-02]
    source: "Diadaptasi dari NousResearch/hermes-agent/skills/productivity/document-to-action-items dan skills/productivity/meeting-action-items (MIT; lihat THIRD_PARTY_NOTICES.md)"
---

# Ekstrak Keputusan & Action Items dari Dokumen/Rapat

## When to Use
- Pemilik atau manajer unit mengirim dokumen panjang (proposal, PDF kebijakan, kontrak operasional, laporan proyek) atau catatan/transkrip rapat dan ingin langsung tahu daftar tindakan yang harus dilakukan.
- Perlu mengonversi hasil rapat mingguan cabang/proyek menjadi checklist yang bisa dilacak statusnya di `admin-records-tracker`.

**Jangan dipakai:**
- Menulis SOP/alur kerja permanen -> `sop-process-doc`.
- Jadwal agenda pribadi pemilik usaha -> `MGT-02` (`meeting-brief-minutes` / `schedule-coordination`).

## Inputs
- Teks/dokumen/transkrip rapat atau catatan chat proyek yang dikirim pemilik.
- Daftar nama PIC/divisi aktif (opsional, untuk memetakan penanggung jawab).

## Procedure
1. **Pisahkan 4 Elemen Inti:** Baca keseluruhan dokumen/notulen dan pisahkan secara tegas: (a) **Keputusan Final**, (b) **Action Items** (tugas konkret dengan kata kerja aksi), (c) **Pertanyaan/Hal Tertunda**, dan (d) **Risiko/Hambatan**.
2. **Lengkapi Atribut Tiap Tugas:** Untuk setiap action item, ekstrak `PIC`, `Tenggat Waktu`, `Prioritas`, dan `Bukti/Kutipan Singkat` dari dokumen. Jika PIC atau tenggat tidak disebut di teks, tulis `[Belum Ditentukan — Perlu Konfirmasi]` dan jangan mengarang.
3. **Tandai Tugas Berdependensi & Lintas Role:** Jika ada tugas yang menunggu tugas lain selesai atau butuh bantuan Pegawai AI lain (mis. `FIN-01`, `OPS-02`, `HR-01`), cantumkan di kolom dependensi.
4. **Susun Format Siap Distribusi:** Buat ringkasan eksekutif 3 kalimat + tabel action items yang siap dicatat ke tracker internal (`L1`) atau dibagikan ke tim setelah disetujui pemilik (`L2`).

## Output Format
```
RINGKASAN KEPUTUSAN & ACTION ITEMS — [Judul Dokumen/Rapat & Tanggal]
1. Ringkasan Inti (maks 3 kalimat)
2. Keputusan Disepakati (Daftar poin)
3. Tabel Action Items:
   No | Tugas Konkret | PIC | Tenggat | Prioritas | Dependensi | Status
4. Pertanyaan Terbuka / Hambatan yang Perlu Keputusan Pemilik
```

## Guardrails & Pitfalls
- L1: ekstrak, rangkum, dan catat ke tracker internal. L2: kirim notulen/tugas ke pihak luar atau tulis ke Sheets/aplikasi proyek klien.
- Dilarang mengarang PIC atau deadline yang tidak tercantum di dokumen sumber.
- Tetap patuhi batas kanal: laporan melalui Telegram, Web Dashboard, atau Email (bukan WhatsApp langsung).

## Verification
- [ ] Setiap action item dimulai dengan kata kerja konkret dan merujuk sumber dokumen.
- [ ] PIC/tenggat yang tidak disebut ditandai jelas untuk dikonfirmasi.
- [ ] Keputusan final dipisahkan dari ide/diskusi yang belum disepakati.
