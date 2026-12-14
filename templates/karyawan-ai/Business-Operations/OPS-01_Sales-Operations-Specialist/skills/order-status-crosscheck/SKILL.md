---
name: order-status-crosscheck
description: Menggabungkan data pesanan/booking dari beberapa kanal (export marketplace, Sheets, catatan chat yang di-copy, sistem terhubung), mencocokkan statusnya, lalu menghasilkan daftar kerja order tertunda/bermasalah berprioritas plus draft pesan koordinasi ke gudang, cabang, atau kurir. Pakai untuk cek order harian atau saat pemilik bertanya "order mana yang belum jalan?".
version: 1.0.0
metadata:
  hermes:
    tags: [operations, order, booking, status, lintas-kanal]
    related_skills: [order-change-request, sales-ops-recap]
  pegawai_ai:
    role: OPS-01
    reusable_by: [CS-01, MGT-01]
    source: Diadaptasi dari anthropics/knowledge-work-plugins small-business/ticket-deflector (bagian proactive order triage) (Apache-2.0; lihat THIRD_PARTY_NOTICES.md)
---

# Cek Silang Status Order & Booking

## When to Use
- "Ini export Shopee, TikTok Shop, sama catatan order WA hari ini, mana yang belum dikirim?"
- "Cek booking minggu ini ada yang bentrok nggak." / Jadwal cek harian di `{{jadwal_rekap_operasional}}`.
- TIDAK dipakai untuk: membalas pelanggan (CS-01), mencocokkan uang masuk (FIN-01), mencari selisih stok fisik (OPS-02).

## Inputs
- Minimal satu sumber data order/booking dari `{{sumber_data_order}}`. Lebih banyak sumber → hasil lebih tajam.
- Kolom yang dicari: nomor order/booking, tanggal, nama pembeli, item/layanan, status, resi/jadwal.
- `{{batas_waktu_proses}}` untuk menentukan terlambat.
- Kurang data: lanjutkan dengan yang ada, sebut kolom yang hilang; tanya bila kolom status/tanggal tidak ditemukan sama sekali.

## Procedure
1. Baca tiap sumber, petakan kolomnya ke format standar, catat jam/tanggal data per sumber.
2. Cocokkan order yang sama antar sumber (nomor order; cadangan: nama + tanggal + item, beri label "perlu dicek").
3. Tandai masalah: lewat `{{batas_waktu_proses}}`, status beda antar sumber, sudah bayar tapi belum diproses, resi tidak bergerak, booking bentrok/kapasitas lewat, order dobel, data tidak lengkap.
4. Beri prioritas: 🔴 lewat batas/bentrok/beda status · 🟡 mendekati batas/data kurang · 🟢 normal (cukup dihitung).
5. Untuk tiap 🔴/🟡: tulis langkah berikutnya dan siapa yang mengerjakan (PIC gudang/cabang/kurir, OPS-02, FIN-01, CS-01).
6. Susun draft pesan koordinasi per PIC/lokasi berisi daftar order dan permintaan jelas.
7. Kirim ke pemilik: ringkasan dulu, lalu daftar. Pesan ke pihak luar (kurir/reseller) = L2.
8. Setelah ada konfirmasi PIC, perbarui catatan status internal dan ingatkan sekali bila belum ada respons.

## Output Format
```
Cek order [tanggal] | sumber: [Shopee jam.., Sheets jam.., catatan chat ..]
Total [n] order · 🔴 [n] · 🟡 [n] · 🟢 [n]

🔴 [nomor] ([kanal]) – [masalah] → [langkah] · [PIC]
🟡 ...

Draft pesan ke [PIC/lokasi]:
"[daftar order + permintaan + batas waktu]"
Kolom/data yang tidak tersedia: [...]
```

## Guardrails & Pitfalls
- L1: membaca, mencocokkan, menandai, draft pesan. L2: mengirim pesan ke pihak luar, mengubah status di sistem.
- Dilarang mengisi status/resi yang kosong dengan perkiraan.
- Kesalahan umum: menghitung order yang sama dua kali karena format nomor beda; menganggap "belum ada resi" pasti terlambat padahal masih dalam batas.

## Verification
- [ ] Setiap sumber disebut beserta jam datanya.
- [ ] Jumlah 🔴+🟡+🟢 = total order unik.
- [ ] Setiap order bermasalah punya alasan, langkah, dan PIC.
- [ ] Pencocokan tanpa nomor order diberi label "perlu dicek".
