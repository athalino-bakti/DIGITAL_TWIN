# Kuesioner System Usability Scale (DIG-212)

Kuesioner ini mengukur interaction capability (ISO/IEC 25010:2023) aplikasi J&C. Kuesioner diisi setiap peserta UAT segera setelah menyelesaikan skenario di [UAT.md](UAT.md), sebelum wawancara penutup, agar penilaian tidak terpengaruh diskusi.

SUS terdiri atas sepuluh pernyataan dengan skala lima tingkat (Brooke, 1996). Pernyataan bernomor ganjil bernada positif dan bernomor genap bernada negatif. Kalimat di bawah memakai terjemahan bahasa Indonesia yang sudah diuji validitas dan reliabilitasnya oleh Sharfina dan Santoso (2016), dengan kata "sistem" diganti "aplikasi J&C".

## Formulir

**Identitas peserta**

- Peran di PuTI: ☐ Kaur/Asman ☐ System Analyst ☐ Anggota tim pengembang ☐ Lainnya: ________
- Peran yang dipakai saat UAT: ________
- Tanggal pengisian: ________

Nama tidak perlu ditulis. Jawaban hanya dipakai untuk menghitung skor kemudahan penggunaan.

**Petunjuk.** Beri tanda pada satu angka di setiap baris sesuai pengalaman Anda saat menjalankan skenario UAT. Jawab semua pernyataan. Bila ragu, pilih angka 3.

1 = Sangat tidak setuju · 2 = Tidak setuju · 3 = Netral · 4 = Setuju · 5 = Sangat setuju

| No | Pernyataan | 1 | 2 | 3 | 4 | 5 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Saya berpikir akan menggunakan aplikasi J&C ini lagi. | ☐ | ☐ | ☐ | ☐ | ☐ |
| 2 | Saya merasa aplikasi J&C ini rumit untuk digunakan. | ☐ | ☐ | ☐ | ☐ | ☐ |
| 3 | Saya merasa aplikasi J&C ini mudah digunakan. | ☐ | ☐ | ☐ | ☐ | ☐ |
| 4 | Saya membutuhkan bantuan dari orang lain atau teknisi dalam menggunakan aplikasi J&C ini. | ☐ | ☐ | ☐ | ☐ | ☐ |
| 5 | Saya merasa fitur-fitur aplikasi J&C ini berjalan dengan semestinya. | ☐ | ☐ | ☐ | ☐ | ☐ |
| 6 | Saya merasa ada banyak hal yang tidak konsisten (tidak serasi) pada aplikasi J&C ini. | ☐ | ☐ | ☐ | ☐ | ☐ |
| 7 | Saya merasa orang lain akan memahami cara menggunakan aplikasi J&C ini dengan cepat. | ☐ | ☐ | ☐ | ☐ | ☐ |
| 8 | Saya merasa aplikasi J&C ini membingungkan. | ☐ | ☐ | ☐ | ☐ | ☐ |
| 9 | Saya merasa tidak ada hambatan dalam menggunakan aplikasi J&C ini. | ☐ | ☐ | ☐ | ☐ | ☐ |
| 10 | Saya perlu membiasakan diri terlebih dahulu sebelum menggunakan aplikasi J&C ini. | ☐ | ☐ | ☐ | ☐ | ☐ |

**Saran (opsional).** Bagian aplikasi yang paling menyulitkan atau perlu diperbaiki:

________________________________________________________________

________________________________________________________________

## Pengisian lewat Google Form

Bila kuesioner dibagikan secara daring, buat satu pertanyaan *Linear scale* 1 sampai 5 untuk setiap pernyataan, dengan label 1 "Sangat tidak setuju" dan 5 "Sangat setuju". Tandai semua pertanyaan sebagai wajib, jangan acak urutannya, dan jangan mengubah kalimat pernyataan, karena perubahan kalimat atau urutan membuat skor tidak bisa dibandingkan dengan acuan.

## Cara menghitung skor

Untuk setiap responden:

1. Pernyataan ganjil (1, 3, 5, 7, 9): kontribusi = jawaban − 1.
2. Pernyataan genap (2, 4, 6, 8, 10): kontribusi = 5 − jawaban.
3. Jumlahkan kesepuluh kontribusi (rentang 0 sampai 40), lalu kalikan 2,5. Hasilnya skor SUS responden, rentang 0 sampai 100.

Skor aplikasi adalah rata-rata skor SUS seluruh responden. Skor SUS bukan persentase, jadi skor 70 tidak berarti 70% pengguna puas.

Contoh satu responden dengan jawaban 4, 2, 4, 2, 4, 2, 4, 2, 4, 3:

| No | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | Jumlah |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Jawaban | 4 | 2 | 4 | 2 | 4 | 2 | 4 | 2 | 4 | 3 | |
| Kontribusi | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 2 | 29 |

Skor SUS = 29 × 2,5 = 72,5.

Rumus Excel atau Google Sheets bila jawaban butir 1 sampai 10 ada di kolom B sampai K:

```text
=((B2-1)+(5-C2)+(D2-1)+(5-E2)+(F2-1)+(5-G2)+(H2-1)+(5-I2)+(J2-1)+(5-K2))*2.5
```

## Kriteria dan pelaporan

- Aplikasi dinyatakan memenuhi kriteria kemudahan penggunaan bila skor SUS rata-rata minimal 68, yaitu rata-rata skor SUS pada berbagai studi (Sauro & Lewis, 2016). Kriteria ini adalah kriteria penerimaan ketiga di [UAT.md](UAT.md).
- Laporkan jumlah responden, skor tiap responden, rata-rata, dan skor terendah serta tertinggi. Dengan responden sedikit, rata-rata mudah bergeser oleh satu jawaban, jadi skor tiap responden tetap dicantumkan.
- Pernyataan yang kontribusinya rendah pada sebagian besar responden, misalnya butir 4 dan 10 (kebutuhan bantuan dan waktu belajar), dibahas bersama saran tertulis pada wawancara penutup.
- Pengolahan hasil dikerjakan di DIG-214.

## Rujukan

- Brooke, J. (1996). SUS: A "quick and dirty" usability scale. Dalam P. W. Jordan, B. Thomas, B. A. Weerdmeester, & I. L. McClelland (Ed.), *Usability Evaluation in Industry* (hlm. 189–194). Taylor & Francis.
- Sharfina, Z., & Santoso, H. B. (2016). An Indonesian adaptation of the System Usability Scale (SUS). *2016 International Conference on Advanced Computer Science and Information Systems (ICACSIS)*.
- Sauro, J., & Lewis, J. R. (2016). *Quantifying the User Experience: Practical Statistics for User Research* (2nd ed.). Morgan Kaufmann.
