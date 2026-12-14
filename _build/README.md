# 510(k) database site (pSEO) — rebuild steps

Needs an environment that can reach download.open.fda.gov (added to "growth tools" 2026-11-26).

1. Download (≈250 MB zip, 1 min):
   curl -O https://download.open.fda.gov/device/510k/device-510k-0001-of-0001.json.zip
   curl -O https://download.open.fda.gov/device/classification/device-classification-0001-of-0001.json.zip
   unzip both into RAW/
2. python3 scripts/extract.py RAW data          -> data/k510.json.gz, data/classification.json.gz
3. python3 scripts/build_site.py data site --site-url https://DOMAIN [--since 2010] [--gtm-id GTM-XXX]
   (≈45 s, ~70k pages, ~540 MB)

Pages: / (search), /k/<k>/ (clearances since --since), /company/<slug>/, /product-code/<code>/,
/specialty/<slug>/, /year/<yyyy>/, /about/, sitemap.xml (+ sitemap-N.xml), robots.txt.
Search = client-side over /search-index.json (companies + product codes); K numbers jump directly.

## Blog (/blog/) — long-tail guides

Articles: `_build/blog/<slug>.html` = `<!--meta {json} -->` header (title, description, h1, published,
updated, status draft|published, cta, faq, related) + HTML body. Then, from the repo root:

    python3 _build/build_blog.py

Builds /blog/ and /blog/<slug>/ (Article + FAQ schema, sidebar lead form = same Web3Forms/kLead as data
pages, hidden field device="blog: <slug>"), sitemap-blog.xml (added to sitemap.xml), a "510(k) guides"
block on home/glossary/about/product-code/specialty index pages, and a Guides section in llms.txt.
Run it again after a full build_site.py rebuild (the rebuild overwrites sitemap.xml and the hub pages).
Rule: every number must come from the FDA data (data/k510.json.gz) or an official FDA source.

## K-page index policy (2026-12-12)
After the December 2026 Google spam update demoted the whole site, only K pages listed in
`_build/k_index_keep.txt` (K numbers Google had shown in search, Nov 28 - Dec 11) are indexable.
All other K pages carry `<meta name="robots" content="noindex">` and are left out of the sitemap;
they stay live for visitors and their links are still followed. `build_site.py` applies this on a
full build; `python3 _build/apply_k_noindex.py .` applies it to the built site without a rebuild.
To undo: delete `k_index_keep.txt` and rebuild (or empty the noindex tags and restore the sitemap).
