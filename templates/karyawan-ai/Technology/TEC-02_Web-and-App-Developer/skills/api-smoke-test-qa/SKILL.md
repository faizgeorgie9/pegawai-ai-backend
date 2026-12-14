---
name: api-smoke-test-qa
description: Menyusun dan menjalankan protokol uji cepat (smoke test) endpoint API/webhook (penegakan autentikasi, jalur sukses/happy path, penanganan error, latensi) serta uji eksplorasi alur pengguna end-to-end (dogfooding) sebelum rilis atau setelah perubahan kode. Pakai saat ada endpoint/webhook/dashboard baru atau diubah dan butuh bukti uji terstruktur sebelum serah terima.
version: 1.0.0
metadata:
  hermes:
    tags: [engineering, api-testing, qa, smoke-test, dogfooding]
    related_skills: [build-test-package, error-troubleshoot-report, release-handover-doc]
  pegawai_ai:
    role: TEC-02
    reusable_by: [TEC-01]
    source: "Diadaptasi dari megandmartin/agent-skills-repo/skills/builder-dev/api-endpoint-tester dan NousResearch/hermes-agent/skills/software-development/dogfood (MIT; lihat THIRD_PARTY_NOTICES.md)"
---

# Smoke Test API/Webhook & Uji Alur End-to-End

## When to Use
- Fitur frontend/backend, dashboard, webhook, atau integrasi API baru selesai dibuat atau diperbarui di environment staging/dev.
- Pemilik atau tim ingin memastikan endpoint tidak bocor (terproteksi auth), error ditangani rapi, dan alur pengguna nyata berfungsi mulus sebelum rilis.

**Jangan dipakai:**
- Menguji langsung aksi tulis/hapus/transaksi pada server produksi dengan data pelanggan nyata (selalu uji di staging/test mode!).
- Merancang arsitektur dari nol -> `system-solution-plan`.

## Inputs
- Daftar endpoint/URL staging, metode HTTP, aturan autentikasi (`{{ENV:...}}`, jangan tempel token asli di log), dan skenario alur pengguna utama.
- Ekspektasi status HTTP dan format respons untuk kasus valid maupun tidak valid.

## Procedure
1. **Verifikasi Environment Aman:** Pastikan target pengujian adalah environment `staging/dev` atau `test-mode` (bukan database produksi). Jika hanya ada URL produksi, batasi hanya pada pengujian `GET` baca-saja dengan izin pemilik.
2. **4 Dimensi Smoke Test per Endpoint (`curl` / `python3` atau skenario uji):**
   - **Penegakan Auth:** Panggil tanpa token/token salah -> wajib ditolak (`401`/`403`), bukan bocor data.
   - **Happy Path:** Payload valid -> status `2xx` dan skema respons sesuai kontrak.
   - **Error Cases:** Payload kosong/format salah/ID tidak ada -> wajib `4xx` dengan pesan rapi (bukan `500` crash/stack trace bocor).
   - **Latensi & Idempotency:** Catat waktu respons; untuk webhook, cek apakah kiriman ganda tidak membuat data duplikat.
3. **Uji Eksplorasi Pengguna (Dogfooding):** Jalani alur pengguna dari awal sampai akhir (login -> input -> simpan -> refresh -> cek tampilan mobile/desktop) dan catat setiap gesekan UX, broken link, atau error console.
4. **Susun Tabel Hasil Uji Berbukti:** Ringkas hasil `PASS / FAIL` per kasus uji beserta bukti status HTTP/tangkapan masalah, lalu buat daftar perbaikan prioritas (`Blocker`, `High`, `Minor`) sebelum diteruskan ke `release-handover-doc`.

## Output Format
```
LAPORAN SMOKE TEST API & QA — [Nama Sistem/Fitur] | Env: [Staging/Dev] | Status: [SIAP RILIS / PERLU PERBAIKAN]
1. Tabel Hasil Uji Endpoint:
   Endpoint | Auth Check | Happy Path | Error Case | Latensi | Status
2. Temuan Uji Alur Pengguna (Dogfooding):
   No | Alur/Halaman | Severity (Blocker/High/Minor) | Bukti Masalah | Saran Perbaikan
3. Catatan Keamanan (0 token/secret tercetak; environment produksi tidak tersentuh)
```

## Guardrails & Pitfalls
- L1: menyusun rencana uji dan menjalankan uji baca/staging. L2/L3: menjalankan perubahan ke produksi, migrasi database, atau mengaktifkan webhook/integrasi live (wajib approval pemilik).
- Dilarang mencetak API key, bearer token, atau password ke dalam output laporan QA.
- Jangan mengklaim sistem "PASS" jika pengujian belum benar-benar dijalankan pada environment target; tandai jelas sebagai `Checklist Uji Siap Jalankan` jika belum ada akses eksekusi.

## Verification
- [ ] Keempat dimensi endpoint (Auth, Happy Path, Error Case, Latensi) tercakup.
- [ ] Tidak ada secret/token yang ikut tertulis pada log/laporan.
- [ ] Target uji terkonfirmasi staging/non-destruktif; temuan Blocker dipisahkan jelas.
