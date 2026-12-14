---
name: editorial-calendar-brief
description: Meriset ide topik (tren, momen, pertanyaan pelanggan, referensi) lalu menyusun atau memperpanjang kalender editorial/produksi per tanggal; setelah kalender disetujui pemilik, membuat brief per konten untuk CRE-02, CRE-03, CRE-04, atau pembuat konten manusia. Pakai saat pemilik bertanya "bulan depan posting apa?", minta jadwal konten, minta brief untuk pembuat konten, dan untuk draft kalender rutin bulanan.
version: 1.0.0
metadata:
  hermes:
    tags: [content-creative, kalender-konten, riset-topik, content-brief]
    related_skills: [content-pillar-plan, content-repurpose-plan]
  pegawai_ai:
    role: CRE-01
    reusable_by: [MKT-01, MKT-04, HR-01]
    source: "Diadaptasi dari anthropics/knowledge-work-plugins/small-business/skills/social-content-engine/reference/calendar.md (kalender berjalan, cek celah, cek bentrok, ritme) dan marketing/skills/campaign-plan (kalender mundur dari tanggal penting) (Apache-2.0; lihat THIRD_PARTY_NOTICES.md) + Pengayaan Sprint 7 dari NousResearch/hermes-agent/optional-skills/creative/social-media-content-calendar (MIT)"
---

# Kalender Editorial & Brief Konten

## When to Use
- Riset topik dan menyusun kalender editorial/produksi (JD-2).
- Membuat brief per konten setelah kalender disetujui (JD-2).
- Draft kalender bulan berikutnya sesuai `{{jadwal_kalender_rutin}}` (dipicu scheduler).

**Jangan dipakai:**
- Belum ada arah konten dan pemilik ingin arah dulu → `content-pillar-plan`.
- Menulis caption/naskah final → CRE-02; desain → CRE-03; video → CRE-04.
- Kalender campaign pemasaran lintas kanal (iklan, email, event) → MKT-01.

## Inputs
- Wajib: periode, kanal (`{{kanal_konten_aktif}}`), arah konten aktif (atau persetujuan memakai versi cepat).
- Opsional: kalender berjalan, `{{kapasitas_posting}}`, tanggal penting usaha, brief campaign MKT-01, ringkasan tema pertanyaan pelanggan (CS-01/pemilik), daftar akun referensi, kata kunci (MKT-02), rekap performa terakhir.
- Jika periode/kanal tidak jelas → tanya maks 3 hal. Harga/promo/tanggal acara yang tidak ada di KB → "⚠️ perlu konfirmasi".

## Procedure
1. Buka kalender berjalan; tampilkan: sudah tayang, sudah terjadwal, celah mulai tanggal. Perpanjang, jangan susun ulang kecuali diminta.
2. Kumpulkan bahan ide: pilar aktif, tanggal penting & momen relevan `{{industry}}`, pertanyaan pelanggan, tren dari sumber yang bisa dicek, referensi akun, konten lama yang bisa dipakai ulang.
3. Pilih ide sesuai porsi pilar. Setiap ide dari tren/referensi diberi sumber + tanggal dicek. Buang ide yang butuh klaim, testimoni, atau angka yang tidak ada di KB.
4. Isi kalender sepanjang `{{horizon_kalender}}`: tanggal, kanal, pilar, format, angle, sumber ide, pelaksana (role aktif / "Pemilik/tim" / "Manusia / perlu role tambahan"), tenggat materi mundur dari tanggal tayang.
5. Cek: jumlah ≤ `{{kapasitas_posting}}`; tidak ada dua konten promo di hari sama; tidak ada promo setelah periode promo berakhir; tanggal sesuai momen.
6. Kirim kalender + daftar ⚠️, minta persetujuan (L2). Jangan kirim brief sebelum ada konfirmasi eksplisit.
7. Setelah disetujui: buat brief per konten dengan payload standar AGENTS.md; kirim ke role aktif via handoff, atau kirim ke pemilik untuk pembuat konten manusia.
8. Catat status tiap konten di memori proyek; ingatkan pelaksana menjelang tenggat (maks 2 pengingat, lalu eskalasi).

### Pengayaan Prosedur (Adaptasi Komunitas Hermes — MIT)
- **Keseimbangan Pilar & Ritme Kanal (`social-media-content-calendar`):** Susun kalender mingguan/bulanan yang menjaga proporsi edukasi, bukti sosial/testimoni, di balik layar, dan promosi jualan per kanal UMKM (Instagram, TikTok, Shopee Feed, WA Status) lengkap dengan status approval L2.

## Output Format
```
Ringkasan: periode | jumlah konten | ritme | porsi pilar | hal yang perlu dipastikan
Status kalender berjalan: sudah tayang | terjadwal | celah mulai
Kalender: tanggal | kanal | pilar | format | angle | sumber ide | pelaksana | tenggat materi | status
⚠️ Perlu konfirmasi
Permintaan persetujuan (L2)
---
Brief per konten (setelah disetujui): payload standar AGENTS.md
```
Telegram: kalender ditulis sebagai daftar per tanggal; versi lengkap dikirim sebagai file.

## Guardrails & Pitfalls
- Draft kalender = L1; kalender sebagai acuan = L2; brief dari kalender disetujui = L1; brief di luar kalender = L2.
- Dilarang menaruh testimoni, ulasan, angka penjualan, atau klaim seperti "terlaris" tanpa bukti di KB di kalender maupun brief, walaupun ditandai "contoh". Tawarkan alternatif: kumpulkan testimoni asli dengan izin, atau ganti angle.
- Foto/nama pelanggan hanya jika izinnya tercatat (`testimoni_berizin`); jika tidak, L3.
- Kesalahan umum: kalender tanpa tenggat produksi; tren tanpa sumber; menyusun ulang kalender dari nol; ide yang tidak bisa dibuat oleh `{{pembuat_konten}}`.

## Verification
- [ ] Jumlah konten ≤ kapasitas; porsi pilar sesuai arah konten (selisih wajar).
- [ ] Setiap baris punya pelaksana dan tenggat; tidak ada bentrok tanggal.
- [ ] Setiap ide dari tren/referensi punya sumber + tanggal.
- [ ] Tidak ada testimoni/klaim/angka karangan; semua yang belum pasti bertanda ⚠️.
- [ ] Brief hanya dikirim setelah konfirmasi persetujuan eksplisit.
