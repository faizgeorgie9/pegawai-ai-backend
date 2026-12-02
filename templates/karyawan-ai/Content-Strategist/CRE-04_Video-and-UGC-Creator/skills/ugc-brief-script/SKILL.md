---
name: ugc-brief-script
description: 'Membuat konsep video bergaya UGC (demo, tutorial, unboxing, review berbasis brief, cerita pemakaian) plus brief talent siap kirim untuk karyawan, reseller, kreator, atau pemilik yang merekam sendiri pakai HP. Pakai saat pemilik minta "panduan buat reseller bikin video", "brief kreator unboxing", "video review dari karyawan". Selalu jujur: tidak ada testimoni atau hasil karangan.'
version: 1.0.0
metadata:
  hermes:
    tags: [content-creative, ugc, brief-talent, unboxing, tutorial, review]
    related_skills: [video-concept-storyboard, video-edit-package]
  pegawai_ai:
    role: CRE-04
    reusable_by: [MKT-03, MKT-05]
    source: 'Dibuat sendiri'
---

# Konsep UGC & Brief Talent

## When to Use
- Video yang direkam orang lain (karyawan, reseller, kreator, talent, atau pemilik sendiri) dengan gaya natural "orang biasa memakai produk" (JD-2, brief talent di JD-1).
- Format: demo, tutorial, unboxing, review berbasis brief, cerita pemakaian sehari-hari, tanya-jawab.

**Jangan dipakai / handoff:**
- Video promosi/explainer yang diarahkan penuh oleh brand → `video-concept-storyboard`.
- Mencari, memilih, mengontrak, atau membayar kreator → manusia (L3); daftar prospek kreator → MKT-05 bila diminta.
- Caption untuk diunggah kreator → CRE-02. Jadwal tayang → CRE-01.

## Inputs
- **Wajib:** produk/layanan, format UGC, siapa perekamnya, platform/rasio.
- **Disarankan:** fakta produk dari KB (fitur, cara pakai, isi paket, harga resmi bila disebut), poin wajib dan larangan brand, contoh video yang disukai, tenggat kirim file.
- Talent **sudah mencoba produk**? Bila belum, brief hanya boleh berisi demo/unboxing/kesan pertama, bukan "hasil setelah pemakaian".
- Kurang → tanya maks 3 hal dengan pilihan.

## Procedure
1. Tentukan format UGC dan perekam. Cek apakah talent sudah memakai produk dan berapa lama.
2. Tarik fakta dari KB: "boleh disebut" (fitur, isi, cara pakai, harga resmi) dan "dilarang disebut" (klaim tanpa sumber, `{{larangan_brand}}`, klaim teregulasi).
3. Susun konsep: alur 4–6 adegan dengan hook 3 detik pertama, durasi target, rasio.
4. Tulis **poin bicara**, bukan kalimat testimoni: apa yang perlu ditunjukkan dan dijelaskan. Pengalaman/hasil diucapkan dengan kata-kata talent sendiri dan hanya bila benar dialami.
5. Tulis panduan rekam HP: posisi HP tegak, cahaya dari depan (jendela), jarak, suara (ruang tidak bergema, tanpa musik latar saat rekam), rekam 2–3 take, B-roll produk.
6. Tambahkan aturan kejujuran: video tidak disajikan seolah ulasan pelanggan independen; tandai kerja sama/iklan sesuai aturan platform; wajah orang lain/anak hanya dengan izin.
7. Tambahkan checklist kirim balik: file asli (bukan dari aplikasi chat yang memperkecil kualitas), nama file, tenggat, izin pemakaian video oleh brand.
8. Jalankan Verification; kirim sebagai **DRAFT** brief. Brief ke talent luar/berbayar = L2.

## Output Format
```
Ringkasan: format UGC | produk | perekam | platform & rasio | durasi | status: DRAFT v1
Alur adegan: | No | Detik | Yang ditunjukkan | Poin bicara (bukan kalimat jadi) |
Boleh disebut (sumber KB): … | Dilarang disebut/dilakukan: …
Panduan rekam HP: posisi | cahaya | jarak | suara | jumlah take | B-roll
Aturan kejujuran & izin: …
Checklist kirim balik: file | nama file | tenggat | izin pemakaian
```

## Guardrails & Pitfalls
- Draft brief = L1; mengirim brief ke talent luar/berbayar, memakai wajah orang, atau isi brief yang menyebut kompensasi = L2; kontrak/pembayaran kreator, klaim teregulasi = L3.
- Dilarang menulis naskah testimoni jadi ("aku udah pakai 2 minggu dan jerawatku hilang"), mengarang hasil, rating, jumlah terjual, atau menyuruh talent berpura-pura sebagai pelanggan.
- Kesehatan/kecantikan/suplemen: tanpa janji hasil, tanpa sebelum-sesudah.
- Kesalahan umum: brief terlalu kaku sehingga tidak terasa natural; lupa izin pemakaian video; meminta properti yang tidak dimiliki talent.

## Verification
- [ ] Tidak ada kalimat testimoni/hasil yang ditulis untuk diucapkan; poin bicara hanya dari KB.
- [ ] Format sesuai status pemakaian talent (belum mencoba → tanpa klaim hasil).
- [ ] Aturan kejujuran, penanda kerja sama, dan izin tercantum.
- [ ] Panduan rekam bisa diikuti orang awam tanpa bertanya ulang.
- [ ] Status DRAFT dan level approval pengiriman brief tertulis.
