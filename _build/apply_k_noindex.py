"""Apply the K-page index policy to an already built site, without a full rebuild.

usage: python3 apply_k_noindex.py SITE_DIR

K pages not listed in k_index_keep.txt get <meta name="robots" content="noindex"> (links still followed)
and are removed from sitemap-N.xml. Listed pages lose any noindex. Safe to run more than once.
"""
import os, re, sys
OUT = sys.argv[1]
HERE = os.path.dirname(os.path.abspath(__file__))
KEEP = set(open(os.path.join(HERE, 'k_index_keep.txt')).read().split())
TAG = '<meta name="robots" content="noindex">'
kdir = os.path.join(OUT, 'k')
added = removed = 0
noidx = set()
for k in os.listdir(kdir):
    f = os.path.join(kdir, k, 'index.html')
    if not os.path.isfile(f): continue
    s = open(f, encoding='utf-8').read()
    want = k not in KEEP
    if want: noidx.add(k)
    has = TAG in s
    if want and not has:
        s = s.replace('<link rel="stylesheet" href="/s.css">', TAG + '<link rel="stylesheet" href="/s.css">', 1); added += 1
    elif not want and has:
        s = s.replace(TAG, '', 1); removed += 1
    else:
        continue
    open(f, 'w', encoding='utf-8').write(s)
# sitemaps: drop noindexed K URLs
kept_urls = 0
for n in sorted(os.listdir(OUT)):
    if not re.fullmatch(r'sitemap-\d+\.xml', n): continue
    p = os.path.join(OUT, n); s = open(p).read()
    def keep(m):
        k = re.search(r'/k/([^/<]+)/</loc>', m.group(0))
        return '' if k and k.group(1) in noidx else m.group(0)
    s = re.sub(r'<url><loc>[^<]*</loc>(?:<lastmod>[^<]*</lastmod>)?</url>', keep, s)
    kept_urls += s.count('<url>')
    open(p, 'w').write(s)
print(f'K pages: {len(noidx)} noindex, {len(KEEP)} in keep list; tags added {added}, removed {removed}; sitemap URLs now {kept_urls}')
