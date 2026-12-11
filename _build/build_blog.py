#!/usr/bin/env python3
"""Build the /blog/ section of 510kdb.com without rebuilding the 70k data pages.

Usage (from the repo root):  python3 _build/build_blog.py [--site .]

Articles live in _build/blog/<slug>.html. Each file starts with a JSON header inside
<!--meta ... --> (title, description, h1, published, updated, status, cta, faq, related),
followed by the article body as HTML. Only status "published" is built.

Writes: blog/index.html, blog/<slug>/index.html, sitemap-blog.xml, adds sitemap-blog.xml to
sitemap.xml, and refreshes a "510(k) guides" block (between <!--blog--> markers) on the home,
glossary, about, product-code and specialty index pages. Safe to run again.
"""
import argparse, glob, html, json, os, re

ap = argparse.ArgumentParser()
ap.add_argument('--site', default='.')
ap.add_argument('--site-url', default='https://510kdb.com')
ap.add_argument('--gtm-id', default='GTM-TGT64XRL')
A = ap.parse_args()
SITE, OUT = A.site_url.rstrip('/'), A.site
SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'blog')
esc = lambda s: html.escape(str(s or ''), quote=True)

# Reuse the live header/footer from an existing generated page so the blog matches the site.
about = open(os.path.join(OUT, 'about', 'index.html')).read()
HEADER = about[about.index('<header>'):about.index('<main class="wrap">')]
FOOTER = about[about.index('</main>') + len('</main>'):about.index('</body>')]
HEADER = HEADER.replace('<a href="/product-code/">Product codes</a>', '<a href="/product-code/">Product codes</a><a href="/blog/">Guides</a><a href="/blog/find-a-510k-consultant/"><b>Find a consultant</b></a>')


def gtm():
    if not A.gtm_id: return '', ''
    head = ("<script>(function(w,d,s,l,i){w[l]=w[l]||[];w[l].push({'gtm.start':new Date().getTime(),event:'gtm.js'});"
            "var f=d.getElementsByTagName(s)[0],j=d.createElement(s),dl=l!='dataLayer'?'&l='+l:'';j.async=true;"
            f"j.src='https://www.googletagmanager.com/gtm.js?id='+i+dl;f.parentNode.insertBefore(j,f);}})(window,document,'script','dataLayer','{A.gtm_id}');</script>")
    body = f'<noscript><iframe src="https://www.googletagmanager.com/ns.html?id={A.gtm_id}" height="0" width="0" style="display:none;visibility:hidden"></iframe></noscript>'
    return head, body


def lead_form(source, heading='Need help with your 510(k) submission?',
              text='Get matched with an experienced FDA regulatory consultant for predicate research, 510(k) preparation, De Novo or FDA questions. Free, no obligation.'):
    # Same markup and handler (window.kLead in /s.js) as the data pages, so GTM lead events keep working.
    return f"""<div class="lf" id="help"><h2>{esc(heading)}</h2><p class="muted" style="margin:0">{esc(text)}</p>
<form onsubmit="return kLead(this)"><input name="name" placeholder="Your name" autocomplete="name"><input name="email" type="email" placeholder="Work email *" required autocomplete="email">
<input name="company" placeholder="Company" autocomplete="organization"><input name="phone" placeholder="Phone (optional)" autocomplete="tel">
<input name="device_type" placeholder="Device type or product code (optional)" style="grid-column:1/-1">
<select name="need"><option value="510(k) submission">New 510(k) submission</option><option value="Predicate research">Predicate device research</option><option value="De Novo">De Novo request</option><option value="AI response / deficiency">FDA AI request / deficiency letter</option><option value="Regulatory strategy">Regulatory strategy / classification</option><option value="Other">Other</option></select>
<select name="timeline"><option value="">Timeline</option><option>ASAP</option><option>1-3 months</option><option>3-6 months</option><option>Just researching</option></select>
<input name="company_fax" class="hp" tabindex="-1" autocomplete="off"><input type="hidden" name="device" value="{esc(source)}"><button type="submit">Get matched with a consultant</button><p class="msg"></p></form></div>"""


BLOG_CSS = ('<style>.post{max-width:760px}.post h2{font-size:22px;margin:32px 0 10px}.post h3{font-size:17px;margin:20px 0 6px}'
            '.post p,.post li{color:#24333e}.post li{margin:4px 0}.post table{margin:10px 0 18px;background:#fff}'
            '.post .note{background:#fff8e6;border:1px solid #f0dca8;border-radius:10px;padding:12px 16px;font-size:15px}'
            '.post .note a[href="#help"]{display:inline-block;margin-top:6px;padding:6px 12px;border-radius:6px;background:var(--brand);color:#fff;font-weight:600;text-decoration:none}'
            '.post .tldr{background:#fff;border-left:4px solid var(--brand);padding:12px 16px;border-radius:6px;margin:14px 0}'
            '.meta{color:var(--mute);font-size:13px;margin:0 0 6px}.posts a{display:block;background:#fff;border:1px solid var(--line);border-radius:10px;padding:14px 16px;margin:10px 0;color:var(--ink)}'
            '.posts a b{display:block;font-size:17px;color:var(--brand)}.posts a small{color:var(--mute)}</style>')


def render(path, title, desc, body, crumbs, jsonld=(), og_type='website'):
    url = SITE + path
    items = [{"@type": "ListItem", "position": i + 1, "name": t, **({"item": SITE + u} if u else {})} for i, (t, u) in enumerate(crumbs)]
    lds = list(jsonld) + [{"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": items}]
    ld = ''.join(f'<script type="application/ld+json">{json.dumps(j, separators=(",", ":"))}</script>' for j in lds)
    cr = '<div class="crumbs">' + ' › '.join(f'<a href="{u}">{esc(t)}</a>' if u else esc(t) for t, u in crumbs) + '</div>'
    gh, gb = gtm()
    h = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title><meta name="description" content="{esc(desc)}"><link rel="canonical" href="{url}">
<link rel="stylesheet" href="/s.css">{BLOG_CSS}<meta property="og:type" content="{og_type}"><meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(desc)}"><meta property="og:url" content="{url}">{ld}{gh}</head><body>{gb}
{HEADER}<main class="wrap">{cr}{body}</main>{FOOTER}</body></html>"""
    d = os.path.join(OUT, path.strip('/'))
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, 'index.html'), 'w').write(h)


def load():
    posts = []
    for fn in sorted(glob.glob(os.path.join(SRC, '*.html'))):
        raw = open(fn).read()
        m = re.match(r'\s*<!--meta\s*(\{.*?\})\s*-->', raw, re.S)
        if not m: raise SystemExit(f'{fn}: missing <!--meta {{...}} --> header')
        meta = json.loads(m.group(1))
        meta['slug'] = os.path.basename(fn)[:-5]
        meta['body'] = raw[m.end():].strip()
        if meta.get('status', 'draft') == 'published': posts.append(meta)
    posts.sort(key=lambda p: (bool(p.get('pin')), p['published']), reverse=True)
    return posts


def fmt(d):
    import datetime
    return datetime.date.fromisoformat(d).strftime('%B %-d, %Y')


posts = load()
by_slug = {p['slug']: p for p in posts}

for p in posts:
    path = f"/blog/{p['slug']}/"
    faq = p.get('faq', [])
    faq_html = ''
    if faq:
        faq_html = '<h2>FAQ</h2><div class="faq">' + ''.join(f'<h3>{esc(q)}</h3><p>{a}</p>' for q, a in faq) + '</div>'
    rel = [by_slug[s] for s in p.get('related', []) if s in by_slug] or [x for x in posts if x['slug'] != p['slug']][:3]
    rel_html = '<h2>More 510(k) guides</h2><div class="posts">' + ''.join(
        f'<a href="/blog/{r["slug"]}/"><b>{esc(r["h1"])}</b><small>{esc(r["description"])}</small></a>' for r in rel) + '</div>'
    cta = p.get('cta', {})
    form = lead_form(f"blog: {p['slug']}", cta.get('heading', 'Need help with your 510(k) submission?'),
                     cta.get('text', 'Get matched with an experienced FDA regulatory consultant for predicate research, 510(k) preparation, De Novo or FDA questions. Free, no obligation.'))
    meta_line = f'<p class="meta">Published {fmt(p["published"])}' + (f' · Updated {fmt(p["updated"])}' if p.get('updated') and p['updated'] != p['published'] else '') + ' · 510k Database</p>'
    art = f'<article class="post"><h1>{esc(p["h1"])}</h1>{meta_line}{p["body"]}{faq_html}</article>'
    if p.get('form_top'):
        # Lead-first page: form right under the short answer, single column, no sidebar duplicate.
        art = art.replace('<!--form-->', form, 1)
        body = (f'<div class="post" style="max-width:820px">{art}{rel_html}</div>'
                f'<a class="fab" href="#help">Get matched with a 510(k) consultant</a>'
                '<script>(function(){var f=document.querySelector(".fab"),l=document.getElementById("help");if(f&&l&&"IntersectionObserver" in window)new IntersectionObserver(function(e){f.style.display=e[0].isIntersecting?"none":""}).observe(l)})()</script>')
    else:
        body = (f'<div class="cols"><div class="main">{art}{rel_html}</div>'
                f'<aside class="side">{form}</aside></div><a class="fab" href="#help">Need 510(k) help? Get matched with a consultant</a>')
    ld = [{"@context": "https://schema.org", "@type": "Article", "headline": p['h1'], "description": p['description'],
           "datePublished": p['published'], "dateModified": p.get('updated') or p['published'], "mainEntityOfPage": SITE + path,
           "author": {"@type": "Organization", "name": "510k Database", "url": SITE + '/about/'},
           "publisher": {"@type": "Organization", "name": "510k Database", "url": SITE + '/'}}]
    if faq:
        ld.append({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": re.sub('<[^>]+>', '', a)}} for q, a in faq]})
    render(path, p['title'], p['description'], body, [('Home', '/'), ('Guides', '/blog/'), (p['h1'], None)], ld, 'article')

idx = ('<h1>510(k) guides</h1><p class="lead">Practical, data-backed guides to the FDA 510(k) process: review times, costs, predicates and pathways. '
       'Every number comes from the FDA 510(k) database behind this site or from an official FDA source.</p><div class="posts">'
       + ''.join(f'<a href="/blog/{p["slug"]}/"><b>{esc(p["h1"])}</b><small>{esc(p["description"])}</small></a>' for p in posts) + '</div>')
render('/blog/', '510(k) Guides: FDA Clearance Process, Costs and Review Times | 510k Database',
       'Data-backed guides to the FDA 510(k) process: review times, user fees, predicate devices, K number lookup and 510(k) vs De Novo vs PMA.',
       f'<div class="post" style="max-width:none">{idx}</div>{lead_form("blog: index")}', [('Home', '/'), ('Guides', None)])

# ---- sitemap ----
urls = [(SITE + '/blog/', max([p.get('updated') or p['published'] for p in posts] or ['']))] + \
       [(SITE + f'/blog/{p["slug"]}/', p.get('updated') or p['published']) for p in posts]
open(os.path.join(OUT, 'sitemap-blog.xml'), 'w').write(
    '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
    + ''.join(f'<url><loc>{u}</loc><lastmod>{d}</lastmod></url>' for u, d in urls) + '</urlset>')
smi = os.path.join(OUT, 'sitemap.xml')
s = open(smi).read()
s = re.sub(r'<sitemap><loc>[^<]*/sitemap-blog\.xml</loc>.*?</sitemap>', '', s)
s = s.replace('</sitemapindex>', f'<sitemap><loc>{SITE}/sitemap-blog.xml</loc><lastmod>{urls[0][1]}</lastmod></sitemap></sitemapindex>')
open(smi, 'w').write(s)

# ---- links from hub pages ----
block = ('<!--blog--><div class="card"><h2 style="margin-top:0">510(k) guides</h2><ul>'
         + ''.join(f'<li><a href="/blog/{p["slug"]}/">{esc(p["h1"])}</a></li>' for p in posts[:6])
         + '</ul><p class="muted" style="margin:0"><a href="/blog/">All guides</a></p></div><!--/blog-->')
for hub in ('index.html', 'glossary/index.html', 'about/index.html', 'product-code/index.html', 'specialty/index.html'):
    f = os.path.join(OUT, hub)
    if not os.path.exists(f): continue
    t = open(f).read()
    t = re.sub(r'<!--blog-->.*?<!--/blog-->', '', t, flags=re.S)
    t = t.replace('</main>', block + '</main>', 1)
    open(f, 'w').write(t)

# ---- llms.txt ----
lf = os.path.join(OUT, 'llms.txt')
if os.path.exists(lf):
    t = re.sub(r'\n## Guides\n.*?(?=\n## |\Z)', '', open(lf).read(), flags=re.S).rstrip('\n')
    t += '\n\n## Guides\n' + ''.join(f'- [{p["h1"]}]({SITE}/blog/{p["slug"]}/): {p["description"]}\n' for p in posts)
    open(lf, 'w').write(t)

print(f'built {len(posts)} posts')
