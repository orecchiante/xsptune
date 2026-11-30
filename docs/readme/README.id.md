# <img src="../../src/xsptune/gui/resources/xsptune.png" alt="" width="48" height="48" align="top"> XSPtune

[![Checks](https://github.com/orecchiante/xsptune/actions/workflows/checks.yml/badge.svg)](https://github.com/orecchiante/xsptune/actions/workflows/checks.yml)
[![Rilis terbaru](https://img.shields.io/github/v/release/orecchiante/xsptune)](https://github.com/orecchiante/xsptune/releases/latest)
[![Lisensi: MIT](https://img.shields.io/badge/license-MIT-blue)](../../LICENSE)

Sesuaikan nada pemberitahuan, nama Bluetooth, dan ekualizer speaker Xiaomi Sound Pocket.

[English](../../README.md) · [简体中文](README.zh.md) · [हिन्दी](README.hi.md) · [Español](README.es.md) · [العربية](README.ar.md) · [Français](README.fr.md) · [বাংলা](README.bn.md) · [Português](README.pt.md) · [Русский](README.ru.md) · **Bahasa Indonesia**

![Tangkapan layar halaman Nada XSPtune: satu suara dan tingkat untuk semua nada pemberitahuan, serta daftar setiap nada dengan suara, tingkat, dan tombol putar.](../images/xsptune-tones-id.png)

XSPtune adalah aplikasi desktop dan alat baris perintah untuk speaker Xiaomi Sound Pocket (MDZ-37-DB). XSPtune mengubah nada pemberitahuan (bunyi singkat yang diputar speaker saat dinyalakan, tersambung, atau baterainya hampir habis), nama Bluetooth, dan ekualizer. Pengaturan ini tersimpan di memori flash speaker. Karena itu, sebelum perubahan pertama, XSPtune membuat cadangan lengkap, memeriksa setiap penulisan terhadap cadangan tersebut, dan dapat mengembalikan semua nilai seperti semula.

> [!WARNING]
> XSPtune menulis ke memori flash speaker. XSPtune memeriksa setiap langkah dan hanya mengubah nada pemberitahuan, nama, dan ekualizer, tetapi penggunaan aplikasi menjadi tanggung jawab Anda. Baca [Keamanan dan pemulihan](../safety.md) terlebih dahulu (dalam bahasa Inggris). XSPtune tidak berafiliasi dengan Xiaomi atau JieLi.

## Daftar isi

- [Fitur](#fitur)
- [Persyaratan](#persyaratan)
- [Instalasi](#instalasi)
- [Penggunaan](#penggunaan)
- [Set suara](#set-suara)
- [Bahasa](#bahasa)
- [Datamu](#datamu)
- [Speaker lain](#speaker-lain)
- [Cara kerja](#cara-kerja)
- [Dukungan](#dukungan)
- [Berkontribusi](#berkontribusi)
- [Kredit](#kredit)
- [Lisensi](#lisensi)

## Fitur

| Fitur | Status pada speaker acuan |
|---|---|
| Mengurangi nada pemberitahuan satu per satu atau semuanya, dengan langkah 1,5 dB | ✅ Terverifikasi (−12 dan −18 dB) |
| Mengganti nada pemberitahuan dengan set suara: salah satu dari empat set XSPtune atau set buatanmu | ✅ Terverifikasi (set Soft; set lain menggunakan langkah yang sama) |
| Mengubah nama Bluetooth | ✅ Terverifikasi |
| Menyesuaikan ekualizer (tingkat keseluruhan dan pita) | ✅ Terverifikasi |
| Mengembalikan salah satu nilai di atas ke nilai pada cadangan pertama | ✅ Terverifikasi |
| Cadangan lengkap memori flash 1 MiB sebelum perubahan pertama | ✅ Terverifikasi |
| Volume nada pemberitahuan, volume default, dan waktu mati otomatis | ❌ Tidak tersedia: firmware speaker mengabaikan pengaturan ini |

[Format file](../formats.md) (dalam bahasa Inggris) menjelaskan setiap item secara terperinci.

## Persyaratan

| Sistem | Status |
|---|---|
| macOS 12 atau lebih baru (Apple Silicon atau Intel) | Diuji dengan speaker pada Apple Silicon |
| Linux | Hanya pengujian otomatis |
| Windows 10 atau 11 | Eksperimental; hanya pengujian otomatis |

Kamu juga memerlukan kabel USB-C **untuk transfer data** (sebagian kabel hanya mengisi daya) dan, untuk membuat cadangan serta menulis ke speaker:

- **macOS:** [libusb](https://libusb.info) (melalui [Homebrew](https://brew.sh): `brew install libusb`) dan Command Line Tools dari Apple (`xcode-select --install`).
- **Linux:** `libusb-1.0-0` dan polkit (`pkexec`), atau [aturan udev](../platforms.md) (dalam bahasa Inggris).
- **Windows:** `libusb-1.0.dll` dan driver WinUSB, yang dipasang dengan [Zadig](https://zadig.akeo.ie).

Untuk membuat set suara sendiri, kamu juga memerlukan `ffmpeg` dan `lame`. Di aplikasi, **Bantuan → Persyaratan…** memeriksa semua kebutuhan ini dan membuka perintah pemasangan atau halaman resmi untuk komponen yang belum tersedia.

## Instalasi

1. Unduh file untuk sistemmu dari [rilis terbaru](https://github.com/orecchiante/xsptune/releases/latest):
   - macOS: `XSPtune-X.Y.Z-macOS.zip`. Ekstrak file dan pindahkan **XSPtune.app** ke Applications.
   - Linux: `XSPtune-X.Y.Z-Linux.tar.gz`. Ekstrak file dan jalankan `xsptune/xsptune-launcher.sh`.
   - Windows: `XSPtune-X.Y.Z-Windows.zip`. Ekstrak file dan buka `XSPtune.exe` (`XSPtune.cmd` melakukan hal
     yang sama dalam bentuk skrip sederhana yang bisa kamu baca).
2. Buka aplikasinya. Saat pertama kali dijalankan, sebuah jendela terminal menjelaskan apa yang akan
   dipasang dan menunggu kamu menekan Enter. Setelah itu, Launcher memasang
   [uv](https://docs.astral.sh/uv/) (alat pemasang Python dari Astral, jika belum tersedia) dan XSPtune,
   yang sudah disertakan dalam unduhan; uv mengunduh Python dan Qt dari sumber resmi masing-masing.
   Semuanya dipasang ke folder pengguna tanpa hak administrator. Unduhan awal sekitar 200 MB, hanya sekali.
   Pada penggunaan berikutnya, XSPtune langsung terbuka.

Launcher memuat XSPtune (sekitar 0,6 MB), tetapi tidak memuat perangkat lunak pihak ketiga, sehingga Python,
Qt, dan libusb tetap diperbarui. Launcher tidak ditandatangani, jadi sistem akan menampilkan peringatan saat
pertama kali dijalankan:

- **macOS:** buka XSPtune.app sekali, lalu pilih Pengaturan Sistem → Privasi & Keamanan → **Tetap Buka**.
- **Windows:** pada pesan SmartScreen, pilih **Info lebih lanjut** → **Tetap jalankan**.

Untuk menghapus aplikasi, pilih **Bantuan → Hapus XSPtune…** di aplikasi. XSPtune akan ditutup, lalu jendela
terminal akan menghapus aplikasi beserta pintasannya (di macOS, XSPtune.app dipindahkan ke Tong Sampah).
Setelah itu, kamu akan ditanya apakah ingin menghapus cadanganmu; secara bawaan, cadangan tetap tersimpan di
`~/.xsptune`. uv tetap terpasang karena program lain mungkin menggunakannya. Cara menghapusnya dijelaskan
di [dokumentasi uv](https://docs.astral.sh/uv/getting-started/installation/#uninstallation) (dalam bahasa Inggris).

<details>
<summary>Instal dari kode sumber</summary>

Dengan Python 3.11 atau yang lebih baru (diuji pada 3.11 dan 3.15), jalankan dari salinan repositori ini:

```sh
uv tool install '.[gui]'
```

`pipx install '.[gui]'` dan `pip install '.[gui]'` juga dapat digunakan. `xsptune` adalah alat baris perintah dan `xsptune-gui` adalah aplikasinya.

</details>

## Penggunaan

### Aplikasi

1. Sambungkan speaker dengan kabel USB untuk transfer data, lalu nyalakan.
2. Pada **Beranda**, pilih **Buat cadangan pertama**. XSPtune menyimpan cadangan itu sebagai acuan pabrik.
3. Ubah nada pemberitahuan pada **Nada**, ekualizer pada **Ekualizer**, atau nama Bluetooth pada **Nama**. Belum ada perubahan yang dikirim ke speaker; tombol ▶ memutar setiap nada seperti bunyinya nanti.
4. Pilih **Tinjau dan tulis…**, periksa daftar perubahan, lalu tuliskan ke speaker.
5. Lepaskan kabel, tunggu sekitar 10 detik, lalu nyalakan speaker dengan tombol dayanya.

Pencadangan dan penulisan memerlukan hak administrator hanya untuk pembantu USB kecil milik XSPtune. Di macOS, jendela Terminal meminta kata sandimu sehingga XSPtune tidak pernah melihatnya; di Linux, sistem yang meminta kata sandi. Aplikasi, file, dan catatannya tetap berada di akun pengguna. [Hak administrator](../platforms.md#administrator-rights) (dalam bahasa Inggris) menjelaskan detailnya.

![Tangkapan layar halaman Ekualizer XSPtune: kurva respons frekuensi di atas penggeser tingkat keseluruhan dan sepuluh penggeser pita.](../images/xsptune-equalizer-id.png)

**Bantuan** di bilah samping menjawab masalah yang umum.

### Baris perintah

Jalankan `xsptune` tanpa argumen untuk melihat status speaker dan langkah berikutnya.

```sh
xsptune backup                  # cadangan lengkap; cadangan pertama menjadi acuan pabrik
xsptune show                    # nada pemberitahuan, nama Bluetooth, dan ekualizer saat ini
xsptune tones -12               # semua nada pemberitahuan 12 dB di bawah nilai aslinya
xsptune name "Speaker dapur"    # nama Bluetooth baru
xsptune apply                   # menampilkan perubahan, meminta konfirmasi, menulis, lalu memeriksa
```

`backup` dan `apply` mengalihkan speaker ke mode pemeliharaan (mode untuk membaca dan menulis memori) dan meminta kata sandi untuk pembantu USB. Jangan jalankan `xsptune` dengan `sudo`. Untuk membatalkan semua perubahan, jalankan `xsptune reset all`, lalu `xsptune apply`.

<details>
<summary>Semua perintah</summary>

| Perintah | Perlu | Keterangan |
|---|---|---|
| *(tanpa perintah)* | — | Menampilkan status speaker, cadangan, dan langkah berikutnya |
| `doctor` | — | Memeriksa Python, libusb, izin, dan sambungan, serta menjelaskan cara mengatasi masalah |
| `status` | Speaker tersambung | Mendeteksi speaker dan menampilkan informasi firmware |
| `maintenance` | Mode normal | Beralih ke USB loader (`backup` dan `apply` melakukannya sendiri) |
| `backup` | Speaker tersambung, kata sandi | Membaca seluruh memori flash; cadangan pertama disimpan sebagai `original.bin` |
| `show [tones\|config\|eq] [--json]` | — | Menampilkan nilai saat ini, termasuk perubahan yang belum diterapkan |
| `tones DB [--only NAME…]` | — | Menetapkan tingkat relatif terhadap tingkat penuh (≤ 0, kelipatan 1,5) |
| `sounds SOUND [--only NAME…]` | — | Menetapkan suara: `original` atau set suara (`xsptune sets list`); tingkat tetap dipertahankan |
| `sets list\|guide\|folder` | — | Menampilkan daftar set suara, panduan pembuatan, atau folder set |
| `sets design RECIPE` / `sets convert --name N TONE=FILE…` | lame, ffmpeg | Membuat set suara dari resep atau file audio |
| `sets import [PATH]` / `sets remove KEY` | — | Mengimpor set suara (tanpa jalur: set baru di folder set) atau menghapusnya |
| `name TEXT` | — | Menetapkan nama Bluetooth baru (1–31 byte) |
| `eq {main,eq2,post} [--global DB] [--band N:DB]` | — | Menetapkan nilai ekualizer |
| `reset {all,tones,name,eq}` | — | Mengembalikan nilai ke acuan pabrik |
| `plan` | — | Menampilkan perubahan tertunda, sektor yang akan ditulis, dan status checksum |
| `apply [--yes]` | Speaker tersambung, kata sandi | Menampilkan rencana, meminta konfirmasi, menulis, lalu memeriksa (`--yes` melewati pertanyaan) |
| `discard` | — | Membuang perubahan tertunda |
| `gui` | GUI terpasang | Membuka aplikasi |
| `language [CODE\|auto]` | — | Menampilkan atau mengubah bahasa |
| `adopt-original FILE` | — | Menggunakan cadangan lengkap yang lebih lama sebagai acuan pabrik |

</details>

## Set suara

Set suara mengganti nada pemberitahuan speaker. XSPtune menyertakan empat set orisinal (Soft, Classic, Crystal, dan Minimal) yang disintesis untuk speaker ini dan dikalibrasi agar setiap nada terdengar sama keras. Pilih salah satunya pada **Nada** atau jalankan `xsptune sounds soft`.

Kamu juga dapat membuat set sendiri dari deskripsi atau file audio milikmu, sendiri atau dengan bantuan agen AI. **Nada → Set → Buat dengan AI…** menyalin instruksi yang siap digunakan, sedangkan `xsptune sets guide` menampilkan panduan lengkap ([Set suara khusus](../custom-sets.md), dalam bahasa Inggris). Set dibuat di `~/Documents/XSPtune/Sets`, dan XSPtune menawarkan untuk mengimpor set baru yang ditemukan di sana. Sebelum digunakan, XSPtune memastikan ukuran dan format setiap nada sama persis dengan file pabrik yang digantikannya.

Nada untuk panggilan masuk dan angka menggunakan format lain, sehingga belum dapat diganti.

## Bahasa

XSPtune mengikuti bahasa sistem dan tersedia dalam English, 中文 (简体), हिन्दी, Español, العربية, Français, বাংলা, Português, Русский, dan Bahasa Indonesia.

```sh
xsptune language fr      # gunakan bahasa Prancis mulai sekarang
xsptune language auto    # kembali mengikuti bahasa sistem
```

Bahasa Inggris dan Spanyol ditinjau oleh para pengelola proyek. Terjemahan lainnya disusun dengan bantuan AI; koreksi dari penutur asli dipersilakan (lihat [Berkontribusi](../../CONTRIBUTING.md), dalam bahasa Inggris).

## Datamu

Cadangan dan pengaturan tersimpan di `~/.xsptune/` (gunakan `XSPTUNE_HOME` untuk menentukan folder lain). Cadangan berisi firmware pabrikan dan data pribadi seperti pemasangan Bluetooth dan alamat MAC. **Jangan bagikan cadangan**, termasuk saat melaporkan masalah.

## Speaker lain

Sound Pocket menggunakan chip JieLi JL701N (BR28), dan XSPtune bekerja dengan chip tersebut, bukan dengan sesuatu yang khusus dari Xiaomi. Speaker lain dengan chip dan tata letak SDK yang sama mungkin dapat digunakan, tetapi hanya Sound Pocket yang sudah diuji. XSPtune selalu membuat cadangan lengkap terlebih dahulu dan menolak menulis jika tidak mengenali tata letak memori atau firmware. Baca [Perangkat lain](../platforms.md#other-devices) untuk detailnya (dalam bahasa Inggris).

## Cara kerja

Dalam mode normal, speaker menyediakan protokol konfigurasi JieLi melalui USB serial; dalam mode pemeliharaan, speaker menyediakan USB loader yang tersimpan di ROM. XSPtune membaca dan menulis memori flash melalui loader, sehingga setiap penulisan langsung diperiksa. Perubahan disiapkan pada salinan memori yang didekripsi, checksum dihitung ulang, dan hanya sektor 4 KiB yang berubah yang ditulis. [Protokol](../protocol.md) dan [Format file](../formats.md) (dalam bahasa Inggris) menjelaskan setiap langkah.

## Dukungan

- Masalah umum: **Bantuan** pada bilah samping aplikasi.
- Pertanyaan dan laporan bug: [issues GitHub](https://github.com/orecchiante/xsptune/issues). Sertakan tindakan yang kamu lakukan, sistem yang digunakan, dan versi XSPtune (tertera di bawah bilah samping), tetapi jangan sertakan cadangan.
- Masalah keamanan: lihat [Kebijakan keamanan](../../SECURITY.md) (dalam bahasa Inggris).

## Berkontribusi

Kami menerima terjemahan, pengujian di Linux dan Windows, serta laporan dari speaker JL701N lain. [Panduan kontribusi](../../CONTRIBUTING.md) (dalam bahasa Inggris) menjelaskan cara menjalankan pengujian dan apa yang tidak boleh dilampirkan pada laporan; [AGENTS.md](../../AGENTS.md) menjelaskan kode dan aturan keamanannya.

## Kredit

- [kagaimiq/jl-uboot-tool](https://github.com/kagaimiq/jl-uboot-tool) dan [kagaimiq/jielie](https://kagaimiq.github.io/jielie/), untuk protokol loader dan dokumentasi chip.
- SDK publik JieLi untuk JL701N, untuk format file.

Set suara XSPtune disintesis dari awal dengan `tools/tone_sets.py`; set tersebut tidak menggunakan sampel ataupun audio pabrik. Nada pabrik speaker tidak disertakan. Loader JieLi diunduh dari jl-uboot-tool pada commit tetap dan diperiksa dengan SHA-256; loader tidak didistribusikan bersama XSPtune.

## Lisensi

[MIT](../../LICENSE) © para kontributor XSPtune.
