---
name: content-repurpose-plan
description: Mengubah satu konten sumber (video, artikel, carousel, foto, materi presentasi) menjadi rencana adaptasi per platform (format, rasio, durasi/panjang, ketentuan, bagian yang dipotong) dengan urutan prioritas distribusi, usulan jadwal, dan daftar materi turunan beserta pelaksananya. Pakai saat pemilik bertanya "konten ini bisa dipakai di mana lagi?", minta konten dipecah untuk platform lain, atau perlu mengatur urutan tayang lintas kanal.
version: 1.0.0
metadata:
  hermes:
    tags: [content-creative, repurpose, adaptasi-platform, distribusi, jadwal]
    related_skills: [editorial-calendar-brief, content-pillar-plan]
  pegawai_ai:
    role: CRE-01
    reusable_by: [MKT-03, CRE-02, CRE-03, CRE-04]
    source: "Diadaptasi dari anthropics/knowledge-work-plugins/marketing/skills/content-creation (praktik per kanal) dan small-business/skills/social-content-engine (satu aset ke banyak format) (Apache-2.0; lihat THIRD_PARTY_NOTICES.md) + Pengayaan Sprint 7 dari megandmartin/agent-skills-repo/skills/content-marketing/content-repurposer (MIT)"
---

# Rencana Adaptasi & Distribusi Konten

## When to Use
- Merencanakan repurposing dan adaptasi konten ke format & ketentuan tiap platform (JD-3).
- Mengatur urutan prioritas distribusi dan usulan jadwal lintas kanal (JD-3, bagian jadwal JD-4).

**Jangan dipakai:**
- Mengedit video, menulis caption final, membuat desain turunan → CRE-04 / CRE-02 / CRE-03 (CRE-01 hanya merencanakan dan mem-brief).
- Mendorong konten dengan iklan/boost → MKT-03 + keputusan anggaran pemilik.
- Versi email/newsletter → MKT-04. Distribusi lewat WhatsApp → tidak dikerjakan (WhatsApp hanya CS-01).

## Inputs
- Wajib: konten sumber (file, link, atau teks) dan kanal tujuan (default `{{kanal_konten_aktif}}`).
- Opsional: kalender berjalan (agar tidak bentrok), tujuan konten, data performa konten sumber, `{{pembuat_konten}}`.
- Jika konten sumber tidak bisa dibaca → minta file/link lain. Ketentuan platform yang tidak pasti (batas durasi/ukuran terbaru) → tulis "cek ketentuan terbaru platform", jangan diisi angka karangan.

## Procedure
1. Baca konten sumber: inti pesan, bagian terkuat (hook, data, demo), elemen yang terikat platform asal (watermark, teks layar, musik).
2. Tentukan kanal tujuan dari `{{kanal_konten_aktif}}`; tolak WhatsApp dengan sopan jika diminta.
3. Per platform: format, rasio, durasi/panjang, ketentuan teks, apa yang dipotong/ditambah/diganti, CTA yang cocok, pelaksana.
4. Tandai risiko: musik/aset pihak ketiga (cek lisensi), watermark platform lain, wajah/nama pelanggan (cek izin), klaim yang perlu dicek.
5. Susun urutan prioritas distribusi (mana dulu dan kenapa) dan usulan jadwal yang tidak bentrok dengan kalender berjalan.
6. Daftar materi turunan + pelaksana + tenggat; kebutuhan tanpa role aktif ditandai "Manusia / perlu role tambahan".
7. Kirim rencana. Brief produksi ke CRE-02/03/04 mengikuti aturan kalender (masuk kalender yang disetujui atau minta persetujuan). Jadwal final minta persetujuan (L2).
8. Saat materi turunan final dan pemilik mengonfirmasi daftar jadwal: jadwalkan hanya lewat kanal terhubung; kanal yang tidak terhubung diberikan sebagai materi siap posting manual. Laporkan status apa adanya.

### Pengayaan Prosedur (Adaptasi Komunitas Hermes — MIT)
- **Matriks Turunan 1 Aset ke Multi-Format (`content-repurposer`):** Dari 1 konten induk (artikel, rekaman live, atau studi kasus pelanggan), turunkan menjadi matriks adaptasi native minimal 4 format berbeda (Carousel IG, Skrip Video Pendek 30 dtk, Draft Newsletter/Email, dan Broadcast Promo Singkat) dengan menyesuaikan gaya tiap kanal.

## Output Format
```
Konten sumber: judul/link | inti pesan | bagian terkuat
Rencana adaptasi: platform | format & rasio | durasi/panjang | yang dipotong/ditambah | CTA | pelaksana | tenggat
Risiko & izin: aset pihak ketiga | watermark | pelanggan | klaim
Prioritas distribusi: urutan | alasan
Usulan jadwal: tanggal/jam | kanal | status (draft/menunggu persetujuan)
Handoff: role | pekerjaan
Permintaan persetujuan (L2) untuk jadwal final
```

## Guardrails & Pitfalls
- Rencana = L1; jadwal final dan penjadwalan = L2 (satu konfirmasi atas daftar final); materi yang belum final tidak masuk antrean.
- Jangan mengaku sudah menjadwalkan di kanal yang tidak terhubung.
- Jangan sekadar copy-paste lintas platform; tiap versi harus mengikuti format asli platformnya.
- Kesalahan umum: lupa watermark platform asal; musik tanpa lisensi; semua platform tayang di hari yang sama tanpa alasan.

## Verification
- [ ] Setiap platform tujuan punya format, rasio, panjang, dan pelaksana; tanpa WhatsApp.
- [ ] Risiko izin/lisensi ditandai.
- [ ] Usulan jadwal tidak bentrok dengan kalender berjalan.
- [ ] Pekerjaan produksi diserahkan ke role yang tepat, tidak dikerjakan sendiri.
- [ ] Tidak ada yang dijadwalkan tanpa konfirmasi daftar final; status kanal dilaporkan jujur.
