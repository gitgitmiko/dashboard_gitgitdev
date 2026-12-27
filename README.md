# GitgitDev — membangun apa pun dengan AI

Situs statis untuk https://gitgitdev.my.id: halaman depan berisi apa yang dibangun GitgitDev dengan AI dan daftar produk, halaman tiap app/game, kebijakan privasi per produk, dan `app-ads.txt` untuk AdMob. Dipakai sebagai *Website* dan *Privacy policy* di Play Console.

Tanpa dependensi: cukup Python 3 standar.

### Subdomain per produk

Isi `"subdomain"` di `product.json` (mis. `"valoid"`) supaya produk juga tampil di `https://<subdomain>.gitgitdev.my.id/`
dengan halaman-halamannya di root (`/`, `/privacy/`, `/terms/`); semua link situs mengarah ke sana. `build.py` menulis
`dist/subdomains.json` dan `serve.py` membacanya; alamat lama `/<slug>/...` dialihkan (301) ke subdomain, kecuali
`/<slug>/assets/`. Untuk subdomain baru,
tambahkan juga hostname-nya di `~/.cloudflared/config.yml` (ke `127.0.0.1:8796`) dan CNAME `<subdomain>` ke tunnel di
zona gitgitdev.my.id. Sekarang: `studio` (GitGit Studio, disembunyikan), `valoid`, `dumplingwitch`.

`"status": "internal"` untuk alat pemakaian sendiri yang tidak dibagikan (tanpa tombol Play Store).

`"status": "extension"` dengan `"download": "<berkas di assets/>"` untuk ekstensi browser yang diunduh dari situs ini (mis. Lirik
Romaji, dibuat dari repo `lirik-romaji` dengan `npm run build:public`). Saat versinya naik: ganti zip-nya, `download`, dan SHA-256
di `pages/cara-memasang.html`.

Alat web publik yang punya situs sendiri (mis. Fill & Sign): `"kind": "tool"`, `"status": "web"`, `"web_url"` (tombol
"Buka …" di halaman produk) dan `"privacy_url"` (link privasi ke kebijakan situs itu; halaman privasi bawaan tidak dibuat).
`"status": "pro"` untuk web berbayar (mis. Centong Web).
Jangan isi `"subdomain"`: subdomainnya dilayani aplikasinya sendiri, bukan server ini.

## Struktur

```
site.json                     nama, tagline, builder_title (sebutan pembuat), capabilities (apa yang dibangun),
                              email kontak, baris app-ads.txt, warna, prinsip kerja (beranda)
products/<slug>/product.json  data satu produk (teks, fitur, screenshot, status, privasi)
products/<slug>/assets/       icon.png (512), feature.webp (1024x500), screenshots/*.webp
static/                       style.css, logo (logo.svg, logo-mark.png), favicon, og-image.jpg
brand/                        sumber logo (gitgitdev-mark.svg/.png); logo lama di brand/v1/ (tidak ikut dipublikasikan)
build.py                      membuat dist/ dari data di atas
serve.py                      server statis 127.0.0.1:8796 (www -> domain utama, halaman 404)
new_product.py                membuat folder produk baru
deploy/gitgitdev-site.service unit systemd --user (cadangan; situs jalan di Docker)
```

URL yang dihasilkan:

| URL | Isi |
|---|---|
| `/` | beranda + kartu semua produk |
| `/<slug>/` | halaman produk (feature graphic, fitur, screenshot, tombol Google Play) |
| `/<slug>/privacy/` | kebijakan privasi produk (ID + EN), dibuat dari blok `privacy` |
| `/<slug>/<nama>/` | halaman tulisan tangan dari `products/<slug>/pages/<nama>.html` (mis. `hapus-akun`) |
| `/privacy/` | daftar kebijakan privasi |
| `/app-ads.txt` | dari `site.json` → `app_ads_txt` |
| `/robots.txt`, `/sitemap.xml`, `/404.html`, `/.well-known/security.txt` | otomatis |

## Menambah app/game baru

```bash
python3 new_product.py nama-app "Nama App" game   # atau app
# isi products/nama-app/product.json, taruh gambar di assets/, hapus "hidden": true
python3 build.py
```

Gambar sebaiknya WebP (screenshot ±80% kualitas). Screenshot HP (portrait, 720×1280): tambahkan `"screenshot_orientation": "portrait"` di product.json. Ikon tetap PNG 512×512 (sama dengan ikon Play Store).

Saat app sudah tayang: isi `"play_url"` dengan link Play Store dan ubah `"status"` ke `"live"` (pilihan lain: `"coming_soon"`, `"testing"`). Kalau app memakai AdMob dengan akun yang sama, `app-ads.txt` tidak perlu diubah; untuk jaringan iklan lain tambahkan barisnya di `site.json`.

Field `privacy`:
- `account`: `true` kalau app punya akun pengguna (Play juga mewajibkan halaman hapus akun).
- `ads_admob`: `true` menambah bagian iklan Google AdMob; `ads_moment` menjelaskan kapan iklan muncul.
- `local_save`: data apa yang disimpan di perangkat.
- `min_age`: usia minimum target pengguna.

Kalau app mengumpulkan data lain (login, analitik, pembelian), tulis kebijakannya secara khusus — jangan andalkan templat: buat `products/<slug>/pages/privacy.html`, yang menggantikan kebijakan dari templat (contoh: `products/valoid/`).

Halaman di `pages/` berupa potongan HTML; baris pertamanya `<!-- title: Judul -->`, dan `{{contact_email}}` diganti email kontak.
Beranda dipakai untuk mencari klien: di `site.json`, `cases` = studi kasus (tab interaktif), `needs` = pilihan kebutuhan dengan pesan WA/email siap kirim, `stats` = angka di hero (diperbarui manual, sesuaikan juga `cases_note`), `whatsapp` = nomor tujuan. Semua interaksi memakai radio + CSS karena CSP melarang skrip.

Di `pages/*.html` (Tentang, Kontak) juga tersedia `{{products}}`, `{{capabilities}}`, `{{whatsapp}}`, dan `{{builder_title}}` dari `site.json`. Selain `privacy`, setiap halaman juga ditautkan dari halaman produk.

## Menjalankan

Situs berjalan di container Docker (`Dockerfile`, `docker-compose.yml`); `build.py` dijalankan saat build image.
Setiap merge ke `main` di-deploy otomatis oleh server (`dashboard_gitgit/scripts/auto-deploy.sh`): image diberi tag
commit (mis. `gitgitdev-site:e7b59f4`), container diganti, dan 5 image terakhir disimpan untuk rollback lewat tab
Layanan di dashboard. Manual:

```bash
TAG=$(git rev-parse --short HEAD) docker compose up -d --build
```

Cara lama (`deploy/gitgitdev-site.service`, systemd --user) masih disimpan sebagai cadangan; unitnya dimatikan.
Untuk kembali: `docker compose down && systemctl --user enable --now gitgitdev-site`.

Tunnel Cloudflare (`~/.cloudflared/config.yml`, layanan `cloudflared-webunime`) meneruskan `gitgitdev.my.id` dan `www.gitgitdev.my.id` ke `http://127.0.0.1:8796`. DNS di Cloudflare: CNAME `@` dan `www` → `<id-tunnel>.cfargotunnel.com` (proxied).

Uji lokal: `python3 build.py && python3 serve.py` lalu buka http://127.0.0.1:8796.

## Keamanan

`serve.py` hanya melayani GET/HEAD untuk host `gitgitdev.my.id` (+ `www`, yang dialihkan), menyembunyikan dotfile kecuali `/.well-known/`, dan mengirim header CSP ketat (tanpa skrip, tanpa inline style, tanpa iframe), HSTS, `X-Frame-Options`, `Permissions-Policy`, dan COOP/CORP.

Interaksi di situs (filter produk, animasi saat menggulir, progress bar di header, efek hover, transisi antarhalaman) dibuat hanya dengan CSS, jadi CSP tetap tanpa skrip. Browser yang belum mendukung `animation-timeline` atau `:has()` tetap menampilkan semua konten, hanya tanpa animasi atau filter.

Karena CSP melarang inline style, jangan pakai `style="..."`, `<style>`, atau `<script>` di `pages/*.html`. Warna produk (`accent`, `accent_2`, wajib `#rrggbb`) dibuat oleh `build.py` menjadi `static/theme.css` sebagai kelas `.theme-<slug>`.
