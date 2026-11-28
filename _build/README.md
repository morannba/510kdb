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
