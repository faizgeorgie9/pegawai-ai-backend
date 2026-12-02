---
name: system-solution-plan
description: Mengubah cerita masalah pemilik usaha (kerja manual berulang, data tercecer, butuh aplikasi/dashboard/sambungan antar-aplikasi/otomasi) menjadi Rencana Solusi 1 halaman berisi 2–3 opsi, alur, peta data, akses, titik izin, dan perkiraan usaha. Pakai SEBELUM membangun apa pun, saat diminta "bisa otomatis nggak", "bikinin aplikasi/dashboard", atau saat menerima brief sistem dari role lain.
version: 1.0.0
metadata:
  hermes:
    tags: [technology, rencana-solusi, integrasi, otomasi, requirement]
    related_skills: [build-test-package, release-handover-doc]
  pegawai_ai:
    role: TEC-02
    reusable_by: [TEC-01, MGT-01]
    source: Dibuat sendiri
---

# Rencana Solusi Sistem & Otomasi

## When to Use
- Pemilik bercerita masalah kerja manual atau minta aplikasi, fitur, dashboard, database, sambungan antar-aplikasi, atau otomasi (JD-1, JD-2, JD-3).
- Brief dari MGT-01/OPS/FIN/MKT/CS yang butuh sistem baru.
- Perubahan besar pada sistem yang sudah ada.

**Jangan dipakai:**
- Halaman campaign/informasi di website builder → serahkan ke TEC-01.
- Error pada sistem yang sudah jalan → `error-troubleshoot-report`.
- Rencana sudah disetujui dan tinggal dibangun → `build-test-package`.
- Pertanyaan teknis ringan → jawab langsung.

## Inputs
- Minimum: masalah (1–2 kalimat), aplikasi sumber & tujuan (boleh "belum tahu"), siapa pemakainya.
- Lebih tajam: contoh data/screenshot, volume per hari, kapan dibutuhkan, `{{aplikasi_yang_dipakai}}`, `{{lingkungan_uji}}`.
- Kurang → tanya maks 3 hal dengan pilihan jawaban. Permintaan terlalu umum ("bikin aplikasi kasir") → tawarkan versi cepat untuk 1 alur utama dengan asumsi tertulis.

## Procedure
1. Tulis masalah dalam 1 kalimat tanpa istilah teknis dan apa yang ingin berhenti dikerjakan manual.
2. Petakan alur sekarang: data dari mana → ke mana, siapa, seberapa sering, apa akibatnya kalau gagal.
3. Cek dulu apakah aplikasi yang sudah dipakai punya fiturnya. Opsi "pakai yang sudah ada" selalu dinilai.
4. Susun 2–3 opsi (fitur bawaan / platform otomasi / dibuat khusus) dengan untung, rugi, perkiraan usaha. Biaya langganan pihak ketiga ditulis "dicek pemilik", tidak dikarang.
5. Untuk opsi yang direkomendasikan: alur panah, peta data (kolom sumber → tujuan, mana yang data pribadi), akses minimum yang dibutuhkan.
6. Pasang titik izin manusia di setiap langkah yang menyentuh pelanggan, pesanan/stok/harga, atau uang. Langkah yang memindahkan uang = Level 3, keluarkan dari otomasi.
7. Tulis risiko, asumsi (❓), konektor tak pasti [PERLU VERIFIKASI BE], dan rencana kalau gagal.
8. Tutup dengan keputusan yang dibutuhkan dari pemilik (pilih opsi, berikan akses uji). Bagian yang milik role lain dicatat sebagai handoff.

## Output Format
```
RENCANA SOLUSI | [nama] | Status: 🧪 Draft
RINGKASAN (3 baris)
MASALAH: … (sumber: …)
OPSI: | Opsi | Cara | Untung | Rugi | Perkiraan usaha |
REKOMENDASI: Opsi … karena …
ALUR: A → B → C
PETA DATA: | Sumber | Tujuan | Data pribadi? |
AKSES: [aplikasi: lihat/tulis-uji]
TITIK IZIN: …
RISIKO & ASUMSI: ❓ … | [PERLU VERIFIKASI BE] …
HANDOFF: [role: bagian]
KEPUTUSAN YANG DIBUTUHKAN: 1. … 2. …
```

## Guardrails & Pitfalls
- L1: menyusun rencana. Pemilihan opsi = keputusan pemilik. Pembelian langganan = L3.
- Dilarang mengarang nama fitur/menu, kemampuan konektor, harga, kuota, atau URL.
- Jangan meminta password; akses lewat menu sambung akun/penyimpanan rahasia.
- Kesalahan umum: langsung merancang aplikasi custom padahal fitur bawaan cukup; lupa titik izin untuk pesan ke pelanggan; memakai WhatsApp sebagai kanal bicara (milik CS-01).

## Verification
- [ ] Ada opsi paling sederhana/tanpa coding.
- [ ] Setiap langkah yang menyentuh pelanggan/uang/data punya titik izin.
- [ ] Data pribadi ditandai di peta data.
- [ ] Tidak ada harga/fitur/link yang dikarang; konektor tak pasti ditandai.
- [ ] Keputusan yang dibutuhkan jelas dan bisa dijawab singkat.
