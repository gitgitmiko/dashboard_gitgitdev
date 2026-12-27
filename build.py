#!/usr/bin/env python3
"""Builds the GitgitDev developer site into dist/ (Python standard library only).

    python3 build.py

Inputs:  site.json, products/<slug>/product.json (+ assets/, pages/), articles/*.html, pages/*.html, static/
Outputs: dist/static/theme.css, dist/.well-known/security.txt, dist/index.html, dist/<slug>/index.html, dist/<slug>/privacy/index.html, dist/<slug>/<page>/index.html,
         dist/privacy/index.html, dist/artikel/index.html, dist/artikel/<slug>/index.html, dist/<page>/index.html,
         dist/app-ads.txt, dist/ads.txt, dist/robots.txt, dist/sitemap.xml, dist/404.html
"""
import datetime
import hashlib
import html
import json
import os
import re
import shutil
import sys
import urllib.parse

ROOT = os.path.dirname(os.path.abspath(__file__))
DIST = os.path.join(ROOT, "dist")
KIND_LABEL = {"game": "Game", "app": "Aplikasi", "tool": "Alat web"}
STATUS_LABEL = {"live": "Tersedia di Google Play", "coming_soon": "Segera di Google Play", "testing": "Uji coba tertutup",
                "internal": "Alat internal GitgitDev", "web": "Gratis di web", "pro": "Untuk pelanggan Pro", "extension": "Gratis untuk Chrome"}
STATUS_SHORT = {"live": "Tersedia", "coming_soon": "Segera hadir", "testing": "Uji coba tertutup", "internal": "Alat internal", "web": "Gratis", "pro": "Langganan Pro", "extension": "Ekstensi gratis"}
HEX_COLOR = re.compile(r"#[0-9a-fA-F]{6}")
WA_NUMBER = re.compile(r"08\d{8,11}")
WA_ICON = ('<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><path fill="none" stroke="currentColor" stroke-width="2" '
           'stroke-linecap="round" stroke-linejoin="round" d="M3 21l1.6-4.7A8.8 8.8 0 1 1 8 19.6L3 21zM8.5 9.5c.3 3 3 5.7 6 6l1.3-1.5-2-1.2-1 .7a5 5 0 0 1-2.3-2.3l.7-1-1.2-2z"/></svg>')
MONTHS = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus", "September", "Oktober", "November", "Desember"]


def fmt_date(iso):
    d = datetime.date.fromisoformat(iso)
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


def read_fragment(path, required):
    """An HTML fragment whose first lines are <!-- key: value --> comments; returns (meta, body)."""
    with open(path, encoding="utf-8") as handle:
        text = handle.read()
    meta, rest = {}, text
    while True:
        match = re.match(r"\s*<!--\s*([a-z_]+):\s*(.*?)\s*-->", rest)
        if not match:
            break
        meta[match.group(1)] = match.group(2)
        rest = rest[match.end():]
    for key in required:
        if not meta.get(key):
            sys.exit(f"{os.path.relpath(path, ROOT)}: baris <!-- {key}: ... --> wajib ada di atas")
    return meta, rest


def load_articles(products):
    """articles/<slug>.html -> /artikel/<slug>/, newest first. product: is the slug of the product it is about."""
    folder = os.path.join(ROOT, "articles")
    known = {p["slug"] for p in products}
    articles = []
    for filename in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        slug, ext = os.path.splitext(filename)
        if ext != ".html":
            continue
        meta, body = read_fragment(os.path.join(folder, filename), ("title", "description", "date"))
        fmt_date(meta["date"])  # fails early on a bad date
        if meta.get("product") and meta["product"] not in known:
            sys.exit(f"articles/{filename}: product '{meta['product']}' tidak ada")
        words = len(re.sub(r"<[^>]+>", " ", body).split())
        articles.append({**meta, "slug": slug, "body": body, "minutes": max(1, round(words / 200))})
    articles.sort(key=lambda a: (a["date"], a["slug"]), reverse=True)
    return articles


def esc(value):
    return html.escape(str(value), quote=True)


def load_json(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def load_products():
    products = []
    folder = os.path.join(ROOT, "products")
    for slug in sorted(os.listdir(folder)):
        path = os.path.join(folder, slug, "product.json")
        if not os.path.isfile(path):
            continue
        product = load_json(path)
        product["slug"] = slug
        for key in ("name", "kind", "status", "tagline"):
            if not product.get(key):
                sys.exit(f"products/{slug}/product.json: '{key}' wajib diisi")
        for key in ("accent", "accent_2"):
            if key in product and not HEX_COLOR.fullmatch(product[key]):
                sys.exit(f"products/{slug}/product.json: '{key}' harus warna hex #rrggbb")
        if product.get("play_url") and not product["play_url"].startswith("https://play.google.com/"):
            sys.exit(f"products/{slug}/product.json: 'play_url' harus link https://play.google.com/")
        if product.get("hidden"):
            continue
        products.append(product)
    products.sort(key=lambda p: (p.get("order", 999), p["name"]))
    return products


def on_color(hex_color):
    """Text color that stays readable on top of an accent color."""
    r, g, b = (int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return "#111216" if 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.55 else "#ffffff"


def theme_css(site, products):
    """static/theme.css: accent colors per product as classes, so pages need no inline styles (strict CSP)."""
    rules = []
    for selector, accent, accent_2 in [(":root", site["accent"], site["accent_2"])] + [
            (f'.theme-{p["slug"]}', p.get("accent", site["accent"]), p.get("accent_2", site["accent_2"])) for p in products]:
        rules.append(f"{selector} {{ --accent: {accent}; --accent-2: {accent_2}; --on-accent: {on_color(accent)}; }}")
    for name, items in (("case", site["cases"]), ("need", site["needs"])):  # tabs(): show only the chosen panel
        rules += [f"body:has(#{name}-{i}:checked) .{name}:not(.{name}-{i}) {{ display: none; }}" for i in range(len(items))]
    return "\n".join(rules) + "\n"


def nav_link(href, label, active):
    current = ' aria-current="page"' if active else ""
    return f'<a href="{esc(href)}"{current}>{esc(label)}</a>'


def page(site, title, description, body, path, theme=None, image=None, active=None):
    # <!--email_off--> stops Cloudflare Email Obfuscation: it rewrites addresses to "[email protected]" and needs
    # a script to decode them, which the site's CSP (no scripts) blocks, so mailto: links would break.
    home = site["base_url"].rstrip("/")
    url = path if path.startswith("https://") else home + path
    og_image = f'<meta property="og:image" content="{esc(site["base_url"].rstrip("/") + (image or "/static/og-image.jpg"))}">'
    year = datetime.date.today().year
    foot_products = "".join(f'<li><a href="{esc(href)}">{esc(name)}</a></li>' for name, href in site.get("_products", []))
    # AdSense ownership check by meta tag: keeps the site free of scripts (strict CSP).
    adsense_meta = f'<meta name="google-adsense-account" content="{esc(site["adsense_client"])}">\n' if site.get("adsense_client") else ""
    nav = (nav_link(home + "/", "Beranda", active == "home") + nav_link(home + "/#layanan", "Layanan", False) + nav_link(home + "/#produk", "Produk", active == "product")
           + nav_link(home + "/artikel/", "Artikel", active == "article") + nav_link(home + "/tentang/", "Tentang", active == "tentang")
           + nav_link(home + "/kontak/", "Kontak", active == "kontak"))
    return f"""<!doctype html>
<html lang="id">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
{adsense_meta}<link rel="canonical" href="{esc(url)}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:url" content="{esc(url)}">
<meta property="og:type" content="website">
{og_image}
<link rel="icon" href="/static/logo.svg" type="image/svg+xml">
<link rel="icon" href="/static/favicon.ico" sizes="48x48">
<link rel="icon" href="/static/favicon-32.png" type="image/png" sizes="32x32">
<link rel="apple-touch-icon" href="/static/apple-touch-icon.png">
<meta name="theme-color" content="#0e0f12">
<meta name="referrer" content="strict-origin-when-cross-origin">
<link rel="stylesheet" href="/static/style.css?v={site["_css_version"]}">
<link rel="stylesheet" href="/static/theme.css?v={site["_css_version"]}">
</head>
<body class="{esc("theme-" + theme) if theme else ""}">
<!--email_off-->
<a class="skip" href="#main">Lewati ke konten</a>
<header class="top">
  <div class="top-inner">
    <a class="brand" href="{home}/"><img src="/static/logo.svg" alt="" width="34" height="34"><span>{esc(site["name"])}</span></a>
    <nav class="pills" aria-label="Navigasi utama">{nav}</nav>
  </div>
</header>
<main id="main">
{body}
</main>
<footer class="foot">
  <div class="foot-grid">
    <div class="foot-about">
      <a class="brand" href="{home}/"><img src="/static/logo.svg" alt="" width="28" height="28" loading="lazy"><span>{esc(site["name"])}</span></a>
      <p>{esc(site["tagline"])}.{f' Dibuat oleh seorang {esc(site["builder_title"])} asal Indonesia.' if site.get("builder_title") else ""}</p>
    </div>
    <nav aria-label="Produk"><h2>Produk</h2><ul>{foot_products}</ul></nav>
    <nav aria-label="Situs"><h2>Situs</h2><ul><li><a href="{home}/tentang/">Tentang</a></li><li><a href="{home}/artikel/">Artikel</a></li><li><a href="{home}/kontak/">Kontak</a></li><li><a href="{home}/privacy/">Privasi</a></li></ul></nav>
    <div><h2>Kontak</h2><p><a href="mailto:{esc(site["contact_email"])}">{esc(site["contact_email"])}</a></p></div>
  </div>
  <div class="foot-bottom">
    <p>&copy; {year} {esc(site["name"])}</p>
    <p class="small">Google Play dan logo Google Play adalah merek dagang Google LLC.</p>
  </div>
</footer>
{wa_button(site, "Chat WhatsApp", "layanan otomasi AI", " wa-float") if active in ("home", "tentang", "kontak") else ""}
<!--/email_off-->
</body>
</html>
"""


def email_link(site, subject=""):
    query = "?subject=" + urllib.parse.quote(subject) if subject else ""
    return f'<a href="mailto:{esc(site["contact_email"])}{esc(query)}">{esc(site["contact_email"])}</a>'


def wa_url(site, ask=""):
    """wa.me link (62... format) with an optional prefilled message."""
    return ("https://wa.me/62" + site["whatsapp"][1:]
            + ("?text=" + urllib.parse.quote(ask_message(site, ask)) if ask else ""))


def ask_message(site, ask):
    return f'Halo {site["name"]}, saya tertarik dengan {ask}. Boleh konsultasi?'


def wa_button(site, label, ask, cls=""):
    return f'<a class="btn wa{cls}" href="{esc(wa_url(site, ask))}" target="_blank" rel="noopener noreferrer">{WA_ICON}<span>{esc(label)}</span></a>'


def mail_url(site, ask):
    return (f'mailto:{site["contact_email"]}?subject=' + urllib.parse.quote(f"Konsultasi: {ask}")
            + "&body=" + urllib.parse.quote(ask_message(site, ask)))


def tabs(name, label, options):
    """Radio buttons styled as tabs; theme_css() writes the rules that show the matching .{name}-<i> panel (no scripts, strict CSP)."""
    return f'<div class="{name}-tabs" role="radiogroup" aria-label="{esc(label)}">' + "".join(
        f'<input type="radio" name="{name}" id="{name}-{i}"{" checked" if i == 0 else ""}><label for="{name}-{i}">{text}</label>'
        for i, text in enumerate(options)) + "</div>"


def cases_section(site):
    panels = []
    for i, c in enumerate(site["cases"]):
        steps = "".join(f'<li><span>{n}</span>{esc(t)}</li>' for n, t in enumerate(c["steps"], 1))
        results = "".join(f"<div><dt>{esc(label)}</dt><dd>{esc(value)}</dd></div>" for value, label in c["results"])
        tools = "".join(f"<li>{esc(t)}</li>" for t in c["tools"])
        media = (f'<a class="case-media" href="{esc(c["link"])}" target="_blank" rel="noopener noreferrer">'
                 f'<img src="/static/{esc(c["image"])}" alt="{esc(c["image_alt"])}" width="540" height="960" loading="lazy">'
                 f'<span>{esc(c["link_label"])}</span></a>') if c.get("image") else ""
        panels.append(f"""
    <article class="case case-{i}{' has-media' if media else ''}">
      <div>
        <h3>{esc(c["title"])}</h3>
        <p class="case-problem">{esc(c["problem"])}</p>
        <h4>Alur otomatisnya</h4>
        <ol class="flow">{steps}</ol>
        <dl class="results">{results}</dl>
        <ul class="tools" aria-label="Alat yang dipakai">{tools}</ul>
        <div class="actions">{wa_button(site, "Saya mau yang seperti ini", c["ask"])}</div>
      </div>{media}
    </article>""")
    options = [f'<strong>{esc(c["tab"])}</strong><small>{esc(c["metric"])}</small>' for c in site["cases"]]
    return f"""
<section id="layanan" class="section">
  <div class="section-head reveal">
    <p class="eyebrow">Bukti, bukan janji</p>
    <h2>Sistem yang sudah kami bangun dan jalankan</h2>
    <p class="note">Pilih satu untuk melihat cara kerjanya.</p>
  </div>
  <div class="cases">{tabs("case", "Pilih studi kasus", options)}
    <div class="case-panels">{''.join(panels)}
    </div>
  </div>
  <p class="note small">{esc(site["cases_note"])}</p>
</section>"""


def contact_section(site):
    """Need picker: each choice shows a ready-made message with its own WhatsApp and email links."""
    panels = "".join(f"""
      <div class="need need-{i}">
        <p class="bubble">{esc(ask_message(site, ask))}</p>
        <div class="actions">{wa_button(site, "Kirim lewat WhatsApp", ask)}<a class="btn ghost" href="{esc(mail_url(site, ask))}">Kirim lewat email</a></div>
      </div>""" for i, (_, ask) in enumerate(site["needs"]))
    return f"""
<section id="kontak" class="section">
  <div class="cta consult reveal">
    <div>
      <p class="eyebrow">Konsultasi</p>
      <h2>Apa yang ingin Anda otomatiskan?</h2>
      <p>Pilih kebutuhan Anda, pesannya sudah kami siapkan. Tinggal kirim.</p>
      {tabs("need", "Pilih kebutuhan", [esc(label) for label, _ in site["needs"]])}
    </div>
    <div class="need-panels">{panels}
      <p class="direct">WhatsApp <a href="{esc(wa_url(site))}" target="_blank" rel="noopener noreferrer">{esc(wa_display(site))}</a><br>Email {email_link(site)}</p>
    </div>
  </div>
</section>"""


def wa_display(site):
    n = site["whatsapp"]
    return f"{n[:4]}-{n[4:8]}-{n[8:]}"


def play_button(product):
    label = STATUS_LABEL.get(product["status"], STATUS_LABEL["coming_soon"])
    if product.get("web_url"):  # public web tool on its own site: button opens it
        return (f'<a class="btn store" href="{esc(product["web_url"])}" rel="noopener">'
                f'<span><small>{esc(label)}</small>Buka {esc(product["name"])}</span></a>')
    if product.get("download"):  # file in the product's assets/, served by this site
        return (f'<a class="btn store" href="{esc(asset(product, product["download"]))}" download="{esc(product["download"])}">'
                f'<span><small>{esc(label)}</small>Unduh ekstensi</span></a>')
    if product["status"] == "internal":  # own use, not distributed: no store button
        return f'<span class="btn store disabled"><span><small>Tidak dibagikan</small>{esc(label)}</span></span>'
    if product.get("play_url") and product["status"] == "live":
        return (f'<a class="btn store" href="{esc(product["play_url"])}" rel="noopener noreferrer">{play_icon()}'
                f'<span><small>Download di</small>Google Play</span></a>')
    return f'<span class="btn store disabled">{play_icon()}<span><small>Google Play</small>{esc(label)}</span></span>'


def play_icon():
    return ('<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true">'
            '<path fill="currentColor" d="M4 2.8v18.4c0 .7.8 1.1 1.4.7l15.4-9.2c.6-.3.6-1.1 0-1.4L5.4 2.1C4.8 1.7 4 2.1 4 2.8z"/></svg>')


def purl(site, p, rest=""):
    """Public URL of a product page: https://<subdomain>.<domain>/<rest> when it has a subdomain, else /<slug>/<rest>."""
    if p.get("subdomain"):
        return f'https://{p["subdomain"]}.{urllib.parse.urlsplit(site["base_url"]).netloc}/{rest}'
    return f'/{p["slug"]}/{rest}'


def privacy_href(site, p):
    """A product with its own site links to that site's policy instead of the generated one."""
    return p.get("privacy_url") or purl(site, p, "privacy/")


def asset(product, name):
    # ?v=<hash isi file> supaya cache browser/Cloudflare langsung pindah ke gambar baru saat file diganti.
    path = os.path.join(ROOT, "products", product["slug"], "assets", name)
    url = f"/{product['slug']}/assets/{name}"
    if os.path.isfile(path):
        with open(path, "rb") as handle:
            url += "?v=" + hashlib.sha256(handle.read()).hexdigest()[:10]
    return url


def article_cards(site, articles, products, limit=None):
    by_slug = {p["slug"]: p for p in products}
    cards = []
    for a in articles[:limit]:
        p = by_slug.get(a.get("product"))
        icon = asset(p, "icon.png") if p else "/static/logo.svg"
        kicker = f'{esc(p["name"]) if p else esc(site["name"])} <span class="dot">&middot;</span> {esc(fmt_date(a["date"]))}'
        cards.append(f"""
  <a class="card reveal{' theme-' + esc(p["slug"]) if p else ''}" href="/artikel/{esc(a["slug"])}/">
    <img class="icon" src="{esc(icon)}" alt="" width="96" height="96" loading="lazy">
    <div>
      <p class="kicker">{kicker}</p>
      <h3>{esc(a["title"])}</h3>
      <p>{esc(a["description"])}</p>
    </div>
    <span class="arrow" aria-hidden="true">&rarr;</span>
  </a>""")
    return "".join(cards)


def home(site, products, articles=()):
    kinds = [k for k in KIND_LABEL if any(p["kind"] == k for p in products)]
    cards = []
    for p in products:
        has = lambda name: os.path.isfile(os.path.join(ROOT, "products", p["slug"], "assets", name))
        icon = asset(p, "icon.png") if has("icon.png") else "/static/logo.svg"
        art = (f'<div class="pcard-art"><img src="{esc(asset(p, "feature.webp"))}" alt="" width="1024" height="500" loading="lazy"></div>'
               if has("feature.webp") else '<div class="pcard-art empty"></div>')
        cards.append(f"""
    <a class="pcard reveal theme-{esc(p["slug"])} kind-{esc(p["kind"])}" href="{esc(purl(site, p))}">
      {art}
      <div class="pcard-body">
        <img class="icon" src="{esc(icon)}" alt="" width="96" height="96" loading="lazy">
        <div>
          <p class="kicker">{esc(KIND_LABEL.get(p["kind"], p["kind"]))} <span class="dot">&middot;</span> {esc(STATUS_SHORT.get(p["status"], ""))}</p>
          <h3>{esc(p["name"])}</h3>
          <p>{esc(p["tagline"])}</p>
        </div>
      </div>
      <span class="pcard-cta">Lihat detail <span aria-hidden="true">&rarr;</span></span>
    </a>""")
    # Product filter without scripts (strict CSP): radio buttons + :has() in style.css hide the other kinds.
    filters = ""
    if len(kinds) > 1:
        options = [("all", "Semua", len(products))] + [(k, KIND_LABEL[k], sum(p["kind"] == k for p in products)) for k in kinds]
        filters = '<div class="filter" role="radiogroup" aria-label="Saring produk">' + "".join(
            f'<input type="radio" name="jenis" id="f-{k}"{" checked" if k == "all" else ""}>'
            f'<label for="f-{k}">{esc(label)} <span class="count">{n}</span></label>' for k, label, n in options) + "</div>"
    stats_html = "".join(f'<div><dt>{esc(label)}</dt><dd>{esc(value)}</dd></div>' for value, label in site["stats"])
    principles = "".join(
        f'<li class="reveal"><span class="num">{i:02d}</span><strong>{esc(title)}</strong><span>{esc(text)}</span></li>'
        for i, (title, text) in enumerate(site.get("principles", []), 1))
    principles_html = f"""
<section id="cara-kerja" class="section">
  <div class="section-head reveal">
    <p class="eyebrow">Cara kami bekerja</p>
    <h2>Prinsip di balik setiap produk</h2>
  </div>
  <ul class="features principles">{principles}</ul>
</section>""" if principles else ""
    body = f"""
<section class="hero home-hero">
  <div class="hero-bg" aria-hidden="true"><span class="orb orb-1"></span><span class="orb orb-2"></span><span class="orb orb-3"></span></div>
  <img class="hero-mark" src="/static/logo.svg" alt="{esc(site["name"])}" width="96" height="96">
  {f'<p class="eyebrow">{esc(site["builder_title"])} <span class="dot">&middot;</span> Indonesia</p>' if site.get("builder_title") else ""}
  <h1><span class="shine">{esc(site["hero_title"])}</span></h1>
  <p class="lead">{esc(site["hero_lead"])}</p>
  <div class="actions center">{wa_button(site, "Konsultasi via WhatsApp", "layanan otomasi AI")}<a class="btn ghost" href="#layanan">Lihat hasil kerja</a></div>
  <dl class="stats">{stats_html}</dl>
  <a class="scroll-hint" href="#layanan" aria-label="Gulir ke hasil kerja"><span></span></a>
</section>
{cases_section(site)}
<section id="produk" class="section">
  <div class="section-head reveal">
    <p class="eyebrow">Contoh yang sudah dibangun</p>
    <h2>Produk</h2>
    {filters}
  </div>
  <div class="showcase">{''.join(cards)}
  </div>
</section>
{principles_html}
{f"""<section id="artikel" class="section">
  <div class="section-head reveal">
    <p class="eyebrow">Panduan &amp; catatan</p>
    <h2>Artikel terbaru</h2>
  </div>
  <div class="cards">{article_cards(site, articles, products, 4)}
  </div>
  <div class="actions center"><a class="btn ghost" href="/artikel/">Semua artikel</a></div>
</section>""" if articles else ""}
{contact_section(site)}"""
    return page(site, f'{site["name"]} — {site["home_title"]}', site["hero_lead"], body, "/", active="home")


def load_pages(site, p):
    """Hand-written pages from products/<slug>/pages/<name>.html, served at /<slug>/<name>/.

    Each file is an HTML fragment whose first line is <!-- title: ... -->; {{contact_email}} is replaced.
    A pages/privacy.html replaces the generated privacy policy.
    """
    folder = os.path.join(ROOT, "products", p["slug"], "pages")
    pages = []
    if not os.path.isdir(folder):
        return pages
    for filename in sorted(os.listdir(folder)):
        name, ext = os.path.splitext(filename)
        if ext != ".html":
            continue
        with open(os.path.join(folder, filename), encoding="utf-8") as handle:
            text = handle.read()
        match = re.match(r"\s*<!--\s*title:\s*(.*?)\s*-->", text)
        if not match:
            sys.exit(f"products/{p['slug']}/pages/{filename}: baris pertama harus <!-- title: ... -->")
        pages.append((name, match.group(1), text[match.end():].replace("{{contact_email}}", esc(site["contact_email"]))))
    return pages


def custom_page(site, p, name, title, body):
    return page(site, f'{title} — {p["name"]}', f'{title} {p["name"]}.', legal_wrap(site, p, body),
                purl(site, p, f"{name}/"), p["slug"], active="product")


def legal_wrap(site, p, body):
    return (f'<nav class="crumbs" aria-label="Breadcrumb"><a href="{esc(site["base_url"].rstrip("/"))}/">Beranda</a><span aria-hidden="true">/</span>'
            f'<a href="{esc(purl(site, p))}">{esc(p["name"])}</a></nav>'
            f'<article class="section narrow legal">{body}</article>')


def product_page(site, p, pages=(), articles=()):
    portrait = p.get("screenshot_orientation") == "portrait"
    width, height = (720, 1280) if portrait else (1280, 720)
    shots = "".join(
        f'<figure><img src="{esc(asset(p, "screenshots/" + name))}" alt="{esc(caption)}" loading="lazy" width="{width}" height="{height}"><figcaption>{esc(caption)}</figcaption></figure>'
        for name, caption in p.get("screenshots", []))
    features = "".join(f'<li class="reveal"><span class="num">{i:02d}</span><strong>{esc(title)}</strong><span>{esc(text)}</span></li>'
                       for i, (title, text) in enumerate(p.get("features", []), 1))
    description = "".join(f"<p>{esc(text)}</p>" for text in p.get("description", []))
    feature_img = ""
    if os.path.isfile(os.path.join(ROOT, "products", p["slug"], "assets", "feature.webp")):
        feature_img = f'<img class="hero-art" src="{esc(asset(p, "feature.webp"))}" alt="" width="1024" height="500">'
    extra_links = "".join(f'<a class="btn ghost" href="{esc(purl(site, p, name + "/"))}">{esc(title)}</a>'
                          for name, title, _ in pages if name != "privacy")
    shots_html = f'''
<section class="section">
  <p class="eyebrow">Galeri</p>
  <h2>Tangkapan layar</h2>
  <div class="shots{' portrait' if portrait else ''}" tabindex="0" aria-label="Tangkapan layar, geser ke samping">{shots}</div>
</section>''' if shots else ""
    facts = [("Jenis", p.get("genre", KIND_LABEL.get(p["kind"], ""))), ("Platform", p.get("platform", "Android")), ("Paket", p.get("package", ""))]
    facts_html = "".join(f"<div><dt>{esc(k)}</dt><dd>{esc(v)}</dd></div>" for k, v in facts if v)
    body = f"""
<section class="hero product-hero">
  <div class="hero-bg" aria-hidden="true">{feature_img}</div>
  <img class="icon big" src="{esc(asset(p, "icon.png"))}" alt="" width="128" height="128">
  <p class="eyebrow">{esc(KIND_LABEL.get(p["kind"], p["kind"]))} <span class="dot">&middot;</span> {esc(STATUS_SHORT.get(p["status"], ""))}</p>
  <h1>{esc(p["name"])}</h1>
  <p class="lead">{esc(p["tagline"])}</p>
  <div class="actions center">{play_button(p)}{extra_links if p.get("download") else ""}<a class="btn ghost" href="{esc(privacy_href(site, p))}">Kebijakan privasi</a></div>
</section>
<section class="section narrow about">{description}</section>
<section class="section">
  <p class="eyebrow">Fitur</p>
  <h2>Semua yang ada di {esc(p["name"])}</h2>
  <ul class="features">{features}</ul>
</section>
{shots_html}
{f"""<section class="section">
  <p class="eyebrow">Panduan</p>
  <h2>Artikel tentang {esc(p["name"])}</h2>
  <div class="cards">{"".join(f'<a class="card" href="{esc(site["base_url"].rstrip("/"))}/artikel/{esc(a["slug"])}/"><div><p class="kicker">{esc(fmt_date(a["date"]))} <span class="dot">&middot;</span> {a["minutes"]} menit baca</p><h3>{esc(a["title"])}</h3><p>{esc(a["description"])}</p></div><span class="arrow" aria-hidden="true">&rarr;</span></a>' for a in articles)}</div>
</section>""" if articles else ""}
<section class="section narrow panel">
  <h2>Info aplikasi</h2>
  <dl class="facts">{facts_html}</dl>
  <div class="actions"><a class="btn ghost" href="{esc(privacy_href(site, p))}">Kebijakan privasi</a>{extra_links}</div>
  <p>Bantuan dan laporan bug: {email_link(site, p["name"])}</p>
</section>"""
    image = asset(p, "feature.webp") if feature_img else None
    return page(site, f'{p["name"]} — {site["name"]}', p["tagline"], body, purl(site, p),
                p["slug"], image, active="product")


def privacy_page(site, p):
    pv = p.get("privacy", {})
    name = esc(p["name"])
    email = esc(site["contact_email"])
    ads_id = ads_en = ""
    if pv.get("ads_admob"):
        moment = pv.get("ads_moment", "di dalam aplikasi")
        moment_en = pv.get("ads_moment_en", "inside the app")
        ads_id = f"""<h2>Iklan</h2>
<p>{name} menampilkan iklan dari Google AdMob, misalnya {moment}. Google dapat mengumpulkan dan memproses data seperti ID iklan perangkat, alamat IP, informasi perangkat, dan interaksi dengan iklan untuk menampilkan iklan, mengukur performa, dan mencegah penipuan. Pengolahan tersebut tunduk pada <a href="https://policies.google.com/privacy">Kebijakan Privasi Google</a> dan <a href="https://policies.google.com/technologies/partner-sites">cara Google memakai data dari aplikasi mitra</a>. Anda dapat mereset atau menghapus ID iklan, atau memilih tidak menerima iklan yang dipersonalisasi, melalui Setelan &gt; Privasi &gt; Iklan di perangkat Android. Pengguna di wilayah yang mewajibkannya (misalnya EEA dan Inggris) diminta persetujuan sebelum iklan yang dipersonalisasi ditampilkan.</p>"""
        ads_en = f"""<p><strong>Ads.</strong> {name} shows ads from Google AdMob, for example {moment_en}. Google may collect and process data such as the device advertising ID, IP address, device information and ad interactions to serve ads, measure performance and prevent fraud, under the <a href="https://policies.google.com/privacy">Google Privacy Policy</a> and <a href="https://policies.google.com/technologies/partner-sites">how Google uses information from partner apps</a>. You can reset or delete your advertising ID, or opt out of personalised ads, in Settings &gt; Privacy &gt; Ads on your Android device. Users in regions that require it (such as the EEA and UK) are asked for consent before personalised ads are shown.</p>"""
    local = esc(pv.get("local_save", "Data aplikasi"))
    local_en = esc(pv.get("local_save_en", "App data"))
    account_id = "tidak meminta akun, " if not pv.get("account") else ""
    account_en = "requires no account, " if not pv.get("account") else ""
    age = int(pv.get("min_age", 13))
    body = f"""
<h1>Kebijakan Privasi {name}</h1>
<p>Berlaku sejak {esc(pv.get("effective", ""))}. Pengembang: {esc(site["name"])}. Kontak: <a href="mailto:{email}">{email}</a>.</p>
<h2>Data yang kami kumpulkan</h2>
<p>{name} {account_id}tidak meminta izin lokasi, kamera, mikrofon, kontak, atau penyimpanan, dan tidak mengirim data pribadi ke server kami. {local} hanya disimpan di perangkat Anda dan terhapus jika aplikasi dihapus.</p>
{ads_id}
<h2>Anak-anak</h2>
<p>{name} ditujukan untuk pengguna berusia {age} tahun ke atas. Kami tidak dengan sengaja mengumpulkan data pribadi anak-anak.</p>
<h2>Perubahan</h2>
<p>Kebijakan ini dapat diperbarui. Versi terbaru selalu tersedia di halaman ini.</p>
<div class="en">
<h1>{name} Privacy Policy (English)</h1>
<p>Effective {esc(pv.get("effective", ""))}. Developer: {esc(site["name"])}. Contact: <a href="mailto:{email}">{email}</a>.</p>
<p><strong>Data we collect.</strong> {name} {account_en}asks for no location, camera, microphone, contacts or storage permission, and sends no personal data to our servers. {local_en} is stored only on your device and is removed when the app is uninstalled.</p>
{ads_en}
<p><strong>Children.</strong> {name} is intended for users aged {age} and over. We do not knowingly collect personal data from children.</p>
<p><strong>Changes.</strong> This policy may be updated; the latest version is always on this page.</p>
</div>"""
    return page(site, f'Kebijakan Privasi — {p["name"]}', f'Kebijakan privasi {p["name"]}.', legal_wrap(site, p, body),
                purl(site, p, "privacy/"), p["slug"], active="privacy")


def privacy_index(site, products):
    items = "".join(f'<li><a href="{esc(privacy_href(site, p))}">{esc(p["name"])}</a></li>' for p in products)
    body = f"""
<article class="section narrow legal">
<h1>Privasi</h1>
<p>Setiap produk {esc(site["name"])} punya kebijakan privasinya sendiri:</p>
<ul>{items}</ul>
<p>Situs ini tidak memakai cookie pelacak atau analitik. Pertanyaan: <a href="mailto:{esc(site["contact_email"])}">{esc(site["contact_email"])}</a>.</p>
</article>"""
    return page(site, f'Privasi — {site["name"]}', "Kebijakan privasi produk GitgitDev.", body, "/privacy/", active="privacy")


def article_page(site, a, products, articles):
    home_url = site["base_url"].rstrip("/")
    p = next((x for x in products if x["slug"] == a.get("product")), None)
    cta = ""
    if p:
        cta = f"""
<aside class="section narrow panel theme-{esc(p["slug"])}">
  <h2>{esc(p["name"])}</h2>
  <p>{esc(p["tagline"])}</p>
  <div class="actions">{play_button(p)}<a class="btn ghost" href="{esc(purl(site, p))}">Halaman {esc(p["name"])}</a></div>
</aside>"""
    others = [x for x in articles if x["slug"] != a["slug"]][:3]
    more = f"""
<section class="section narrow">
  <h2>Artikel lainnya</h2>
  <ul class="article-list">{"".join(f'<li><a href="/artikel/{esc(x["slug"])}/">{esc(x["title"])}</a><span>{esc(fmt_date(x["date"]))}</span></li>' for x in others)}</ul>
</section>""" if others else ""
    updated = f' &middot; diperbarui {esc(fmt_date(a["updated"]))}' if a.get("updated") else ""
    body = f"""
<nav class="crumbs" aria-label="Breadcrumb"><a href="{home_url}/">Beranda</a><span aria-hidden="true">/</span><a href="{home_url}/artikel/">Artikel</a></nav>
<article class="section narrow legal article">
<h1>{esc(a["title"])}</h1>
<p class="byline">Tim {esc(site["name"])} &middot; {esc(fmt_date(a["date"]))}{updated} &middot; {a["minutes"]} menit baca</p>
{a["body"].replace("{{contact_email}}", esc(site["contact_email"]))}
</article>{cta}{more}"""
    return page(site, f'{a["title"]} — {site["name"]}', a["description"], body, f'/artikel/{a["slug"]}/',
                p["slug"] if p else None, active="article")


def article_index(site, articles, products):
    body = f"""
<section class="section">
  <p class="eyebrow">Panduan &amp; catatan</p>
  <h1>Artikel</h1>
  <p class="lead">Panduan bermain, tips memakai aplikasi, dan catatan dari studio {esc(site["name"])}.</p>
  <div class="cards">{article_cards(site, articles, products)}
  </div>
</section>"""
    return page(site, f'Artikel — {site["name"]}', f'Panduan dan artikel dari {site["name"]}.', body, "/artikel/", active="article")


def load_root_pages(site, products):
    """pages/<name>.html -> /<name>/ (Tentang, Kontak ...); {{contact_email}}, {{products}}, {{capabilities}}, {{builder_title}} and {{whatsapp}} are filled in."""
    folder = os.path.join(ROOT, "pages")
    out = []
    taken = {p["slug"] for p in products} | {"artikel", "privacy", "static"}
    for filename in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        name, ext = os.path.splitext(filename)
        if ext != ".html":
            continue
        if name in taken:
            sys.exit(f"pages/{filename}: nama '{name}' sudah dipakai")
        meta, body = read_fragment(os.path.join(folder, filename), ("title", "description"))
        items = "".join(f'<li><a href="{esc(purl(site, p))}">{esc(p["name"])}</a> &mdash; {esc(p["tagline"])}</li>' for p in products)
        caps = "".join(f"<li><strong>{esc(t)}:</strong> {esc(x)}</li>" for t, x in site.get("capabilities", []))
        body = (body.replace("{{contact_email}}", email_link(site)).replace("{{products}}", f"<ul>{items}</ul>")
                .replace("{{capabilities}}", f"<ul>{caps}</ul>").replace("{{builder_title}}", esc(site.get("builder_title", "")))
                .replace("{{whatsapp}}", f'<a href="{esc(wa_url(site, "layanan otomasi AI"))}" target="_blank" rel="noopener noreferrer">{esc(wa_display(site))}</a>'))
        out.append((name, meta, body))
    return out


def root_page(site, name, meta, body):
    wrapped = f'<article class="section narrow legal">\n<h1>{esc(meta["title"])}</h1>\n{body}\n</article>'
    return page(site, f'{meta["title"]} — {site["name"]}', meta["description"], wrapped, f"/{name}/", active=name)


def not_found(site):
    body = """
<section class="hero"><div class="hero-bg" aria-hidden="true"></div><p class="eyebrow">404</p><h1>Halaman tidak ditemukan</h1><p class="lead">Alamat ini tidak ada.</p><a class="btn" href="/">Ke beranda</a></section>"""
    return page(site, f'404 — {site["name"]}', "Halaman tidak ditemukan.", body, "/404.html")


def write(path, text):
    full = os.path.join(DIST, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8") as handle:
        handle.write(text)


def main():
    site = load_json(os.path.join(ROOT, "site.json"))
    for key in ("accent", "accent_2"):
        if not HEX_COLOR.fullmatch(site[key]):
            sys.exit(f"site.json: '{key}' harus warna hex #rrggbb")
    if not WA_NUMBER.fullmatch(site["whatsapp"]):
        sys.exit("site.json: 'whatsapp' harus nomor HP Indonesia tanpa spasi, mis. 081234567890")
    products = load_products()
    site["_products"] = [(p["name"], purl(site, p) if p.get("subdomain") else site["base_url"].rstrip("/") + purl(site, p)) for p in products]
    css = theme_css(site, products)
    with open(os.path.join(ROOT, "static", "style.css"), "rb") as handle:
        # Cache-busting query for the stylesheets (they are cached for a day).
        site["_css_version"] = hashlib.sha256(handle.read() + css.encode()).hexdigest()[:10]
    if os.path.isdir(DIST):
        shutil.rmtree(DIST)
    shutil.copytree(os.path.join(ROOT, "static"), os.path.join(DIST, "static"))
    # browsers and Googlebot ask for /favicon.ico at the root (serve.py maps it for the product subdomains too)
    shutil.copy(os.path.join(ROOT, "static", "favicon.ico"), os.path.join(DIST, "favicon.ico"))
    write("static/theme.css", css)
    articles = load_articles(products)
    write("index.html", home(site, products, articles))
    write("privacy/index.html", privacy_index(site, products))
    write("404.html", not_found(site))
    urls = ["/", "/privacy/"]
    lastmod = {}
    if articles:
        write("artikel/index.html", article_index(site, articles, products))
        urls.append("/artikel/")
        lastmod["/artikel/"] = articles[0]["date"]
        for a in articles:
            write(f'artikel/{a["slug"]}/index.html', article_page(site, a, products, articles))
            urls.append(f'/artikel/{a["slug"]}/')
            lastmod[f'/artikel/{a["slug"]}/'] = a.get("updated") or a["date"]
    for name, meta, body in load_root_pages(site, products):
        write(f"{name}/index.html", root_page(site, name, meta, body))
        urls.append(f"/{name}/")
    for p in products:
        assets = os.path.join(ROOT, "products", p["slug"], "assets")
        if os.path.isdir(assets):
            shutil.copytree(assets, os.path.join(DIST, p["slug"], "assets"))
        pages = load_pages(site, p)
        write(f'{p["slug"]}/index.html', product_page(site, p, pages, [a for a in articles if a.get("product") == p["slug"]]))
        urls.append(purl(site, p))
        if not p.get("privacy_url") and not any(name == "privacy" for name, _, _ in pages):
            write(f'{p["slug"]}/privacy/index.html', privacy_page(site, p))
            urls.append(purl(site, p, "privacy/"))
        for name, title, body in pages:
            write(f'{p["slug"]}/{name}/index.html', custom_page(site, p, name, title, body))
            urls.append(purl(site, p, f"{name}/"))
    write("app-ads.txt", "\n".join(site.get("app_ads_txt", [])) + "\n")
    if site.get("adsense_client"):  # same Google seller line covers AdSense on the web
        write("ads.txt", f"google.com, {site['adsense_client'].removeprefix('ca-')}, DIRECT, f08c47fec0942fa0\n")
    # <sub>.gitgitdev.my.id -> product folder, read by serve.py ("subdomain" in product.json)
    write("subdomains.json", json.dumps({p["subdomain"]: p["slug"] for p in products if p.get("subdomain")}))
    base = site["base_url"].rstrip("/")
    expires = (datetime.date.today() + datetime.timedelta(days=365)).isoformat()
    write(".well-known/security.txt", f"Contact: mailto:{site['contact_email']}\nExpires: {expires}T00:00:00Z\n"
          f"Preferred-Languages: id, en\nCanonical: {base}/.well-known/security.txt\n")
    write("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {base}/sitemap.xml\n")
    write("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
          # product subdomains are listed too: the Search Console domain property covers every subdomain
          + "".join(f"  <url><loc>{esc(u if u.startswith('https://') else base + u)}</loc>"
                    + (f"<lastmod>{lastmod[u]}</lastmod>" if u in lastmod else "") + "</url>\n" for u in urls) + "</urlset>\n")
    print(f"SITE_BUILD_OK {len(products)} produk, {len(articles)} artikel -> {DIST}")


if __name__ == "__main__":
    main()
