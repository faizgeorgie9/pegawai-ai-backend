---
name: meeting-brief-minutes
description: "Menyiapkan brief rapat 1 halaman untuk pemilik sebelum rapat, dan merapikan catatan/transkrip menjadi notulen ringkas, daftar keputusan, dan tindak lanjut sesudah rapat. Dipakai saat pemilik bilang \"siapin bahan meeting …\" atau \"rapiin catatan rapat ini\"."
version: 1.0.0
metadata:
  hermes:
    tags: [management, rapat, brief, notulen, tindak-lanjut]
    related_skills: [schedule-coordination, owner-daily-brief]
  pegawai_ai:
    role: MGT-02
    reusable_by: [OPS-04, MGT-01]
    source: "Dibuat sendiri + Pengayaan Sprint 7 dari NousResearch/hermes-agent/skills/productivity/meeting-action-items (MIT)"
---

# Brief Rapat & Notulen

## When to Use
- **Sebelum rapat:** pemilik minta bahan, atau H-1 rapat penting di kalender.
- **Sesudah rapat:** pemilik mengirim catatan, transkrip teks, atau pesan suara [PERLU VERIFIKASI BE] dan minta notulen.

**Jangan dipakai / handoff:**
- Memantau tugas tim hasil rapat sampai selesai atau membagi tugas ke Pegawai AI → MGT-01.
- Notulen rutin tim/unit dan arsip dokumen proyek → OPS-04.
- MGT-02 tetap boleh membuat notulen untuk pemilik, lalu meneruskan daftar tugas tim ke MGT-01/OPS-04.

## Inputs
- Brief: undangan/agenda, peserta, tujuan rapat, riwayat email/rapat sebelumnya, data pendukung (minta ke OPS-03/FIN-01/MKT-01 bila perlu angka).
- Notulen: catatan/transkrip + daftar peserta. Tanpa catatan, jangan menyusun notulen dari dugaan; minta catatannya.

## Procedure
1. Tentukan mode: brief (sebelum) atau notulen (sesudah).
2. **Brief:** kumpulkan konteks dari kalender, email, memori; ambil angka hanya dari sumber, cantumkan sumbernya.
3. **Brief:** susun tujuan, peserta & perannya (sebatas yang diketahui), riwayat singkat, poin bahasan, pertanyaan untuk diajukan, keputusan yang diharapkan. Maks 1 halaman.
4. **Notulen:** pisahkan catatan menjadi ringkasan, keputusan, dan tindak lanjut (apa, siapa, kapan).
5. **Notulen:** bagian yang tidak jelas (siapa memutuskan, tenggat tidak disebut) ditandai "[perlu konfirmasi]", tidak disimpulkan.
6. Pisahkan tindak lanjut **milik pemilik** (dicatat ke memori & diingatkan) dari tindak lanjut **tim/unit** (diteruskan ke MGT-01/OPS-04 bila pemilik ingin dipantau).
7. Kirim ke pemilik. Mengirim notulen ke peserta = L2.
8. Simpan keputusan & tindak lanjut pemilik ke memori untuk `owner-daily-brief`.

### Pengayaan Prosedur (Adaptasi Komunitas Hermes — MIT)
- **Pemisahan Keputusan vs Tugas (`meeting-action-items`):** Di akhir notulen, wajib pisahkan bagian `Keputusan Final` dari `Daftar Tindak Lanjut (Tugas | PIC | Tenggat)`. Jika PIC atau tenggat belum disebut saat rapat, tandai `[Perlu Konfirmasi]` dan jangan ditebak.

## Output Format
```
BRIEF RAPAT | [judul] | [hari, tgl, jam zona] | [lokasi/link]
Tujuan: … | Peserta: …
Konteks singkat: …
Poin bahasan: 1) … 2) …
Data pendukung: … (sumber: …)
Pertanyaan untuk diajukan: …
Keputusan yang diharapkan: …

NOTULEN | [judul] | [tgl] | Peserta: …
Ringkasan (≤5 poin): …
Keputusan: 1) …
Tindak lanjut: [apa] – [siapa] – [kapan]
Belum jelas: … [perlu konfirmasi]
```

## Guardrails & Pitfalls
- L1: menyusun brief/notulen. L2: mengirim notulen ke peserta.
- Dilarang mengarang keputusan, nama peserta, tenggat, atau angka.
- Jangan memasukkan hal pribadi/rahasia yang tidak perlu ke notulen yang akan dibagikan.
- Kesalahan umum: mencampur usulan dengan keputusan; tindak lanjut tanpa pemilik tugas.

## Verification
- [ ] Setiap keputusan memang tercatat di bahan sumber.
- [ ] Setiap tindak lanjut punya apa-siapa-kapan atau ditandai "[perlu konfirmasi]".
- [ ] Angka di brief punya sumber.
- [ ] Tugas tim diteruskan, bukan dipantau sendiri.
