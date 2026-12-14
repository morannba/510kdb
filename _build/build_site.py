"""Build the static 510(k) database site.

usage: python3 build_site.py DATA_DIR OUT_DIR --site-url https://example.com [--since 2010] [--gtm-id GTM-XXX] [--name "510k DB"]

DATA_DIR holds k510.json.gz + classification.json.gz from extract.py.
Pages:
  /                         home (search + hubs)
  /k/<k>/                   one page per clearance decided in or after --since
  /company/<slug>/          applicants with >=1 clearance since --since (full history listed)
  /product-code/<code>/     product codes with >=1 clearance
  /specialty/<slug>/        review panels
  /year/<yyyy>/             clearances per decision year (since --since)
  /about/, /search-index.json, sitemap*.xml, robots.txt
"""
import argparse, gzip, json, os, re, html, statistics, collections, datetime, shutil

ap = argparse.ArgumentParser()
ap.add_argument('data'); ap.add_argument('out')
ap.add_argument('--site-url', default='https://510kdb.com')
ap.add_argument('--since', default='2010')
ap.add_argument('--gtm-id', default='GTM-TGT64XRL')
ap.add_argument('--name', default='510k Database')
ap.add_argument('--limit', type=int, default=0, help='debug: cap number of K pages')
A = ap.parse_args()
SITE = A.site_url.rstrip('/')
NAME = A.name
TODAY = datetime.date.today().isoformat()

K = json.load(gzip.open(os.path.join(A.data, 'k510.json.gz'), 'rt'))
C = {c['product_code']: c for c in json.load(gzip.open(os.path.join(A.data, 'classification.json.gz'), 'rt'))}
esc = lambda s: html.escape(str(s or ''), quote=True)
DECISION = {
    'SESE': 'Substantially Equivalent', 'SESD': 'Substantially Equivalent with Drug', 'SESK': 'Substantially Equivalent - Kit',
    'SEKD': 'Substantially Equivalent - Kit with Drugs', 'SESU': 'Substantially Equivalent with Limitations',
    'SESP': 'Substantially Equivalent - Postmarket Surveillance Required', 'SN': 'Substantially Equivalent for Some Indications',
    'ST': 'Substantially Equivalent - Subject to Tracking Reg.', 'PT': 'Substantially Equivalent - Subject to Tracking & PMS',
    'SI': 'Substantially Equivalent - Market after Inspection', 'DENG': 'De Novo Granted'}
for r in K:
    if r.get('decision_code') in DECISION and (r.get('decision_description') or 'Unknown') == 'Unknown':
        r['decision_description'] = DECISION[r['decision_code']]
SUBMISSION = {'1': '510(k) premarket notification', '2': 'Premarket Approval (PMA)', '4': '510(k) exempt'}

# ---------- normalisation ----------
SUFFIX = re.compile(r'\b(inc|incorporated|llc|l\.l\.c|ltd|limited|corp|corporation|co|company|gmbh|ag|sa|s\.a|srl|s\.r\.l|spa|s\.p\.a|bv|b\.v|nv|plc|pty|kg|ab|oy|as|a/s|lp|l\.p|pte|sas|s\.a\.s|kk|co\.,? ?ltd)\b\.?', re.I)
def norm_company(n):
    s = (n or '').lower().replace('&', ' and ')
    s = re.sub(r'[\.,]', ' ', s)
    s = SUFFIX.sub(' ', s)
    s = re.sub(r'[^a-z0-9]+', ' ', s).strip()
    return s
def slugify(s):
    return re.sub(r'[^a-z0-9]+', '-', (s or '').lower()).strip('-')[:80] or 'x'

def title_case(s):
    s = (s or '').strip().translate({0x93: '"', 0x94: '"', 0x92: "'", 0x91: "'", 0x96: '-', 0x97: '-'})
    if not s: return s
    if s.isupper() or s.islower():
        small = {'and','or','of','for','the','with','to','in','on','a','an','by'}
        words = s.lower().split()
        out = []
        for i, w in enumerate(words):
            if i and w in small: out.append(w)
            elif re.fullmatch(r'[a-z]{1,3}\d*|.*\d.*', w) and len(w) <= 4 and w not in small and not w.isalpha(): out.append(w.upper())
            else: out.append(w[:1].upper() + w[1:])
        return ' '.join(out)
    return s

def friendly_device(name):
    """'Lamp, Infrared, Therapeutic Heating' -> 'Therapeutic Heating Infrared Lamp' (best effort)."""
    parts = [p.strip() for p in (name or '').split(',') if p.strip()]
    if len(parts) >= 2 and len(parts) <= 4 and all(len(p.split()) <= 5 for p in parts):
        return title_case(' '.join(reversed(parts)))
    return title_case(name)

def fmt_date(d):
    try: return datetime.date.fromisoformat(d).strftime('%B %-d, %Y')
    except Exception: return d or ''
def short_date(d):
    try: return datetime.date.fromisoformat(d).strftime('%b %-d, %Y')
    except Exception: return d or ''
def clip(t, n):
    t = re.sub(r'\s+,', ',', t or '')
    return t if len(t) <= n else t[:n - 1].rsplit(' ', 1)[0].rstrip(' ,;-(') + '…'
def days_between(a, b):
    try: return (datetime.date.fromisoformat(b) - datetime.date.fromisoformat(a)).days
    except Exception: return None

def plural(n, w): return f'{n} {w}' + ('' if n == 1 else 's')
def short(s, n=110): return s if len(s) <= n else s[:n].rsplit(' ', 1)[0] + '…'

def pdf_url(k):
    m = re.match(r'K(\d{2})(\d+)', k)
    if not m: return ''
    yy = int(m.group(1))
    if 2 <= yy <= 60:  # summaries online from FY2002
        return f'https://www.accessdata.fda.gov/cdrh_docs/pdf{yy}/{k}.pdf'
    return ''
def fda_url(k): return f'https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfpmn/pmn.cfm?ID={k}'

COUNTRY = {'US':'United States','CN':'China','DE':'Germany','JP':'Japan','KR':'South Korea','TW':'Taiwan','IL':'Israel',
 'GB':'United Kingdom','FR':'France','IT':'Italy','CH':'Switzerland','CA':'Canada','SE':'Sweden','NL':'Netherlands',
 'IE':'Ireland','DK':'Denmark','IN':'India','AU':'Australia','BE':'Belgium','ES':'Spain','AT':'Austria','FI':'Finland',
 'BR':'Brazil','SG':'Singapore','MX':'Mexico','NO':'Norway','HK':'Hong Kong','TR':'Turkey','PK':'Pakistan','MY':'Malaysia',
 'TH':'Thailand','NZ':'New Zealand','CZ':'Czechia','PL':'Poland','HU':'Hungary','PR':'Puerto Rico','VN':'Vietnam'}

# ---------- indexes ----------
CTRL = re.compile(r'[\x00-\x1f\x7f-\x9f]')
for r in K:
    for f in ('device_name', 'applicant', 'contact', 'city'):
        r[f] = re.sub(r'\s+', ' ', CTRL.sub('', r[f] or '')).strip()
    r['days'] = days_between(r['date_received'], r['decision_date'])
    r['ckey'] = norm_company(r['applicant'])
K.sort(key=lambda r: r['decision_date'], reverse=True)
built = [r for r in K if r['decision_date'][:4] >= A.since]
if A.limit: built = built[:A.limit]
BUILT = {r['k_number'] for r in built}

by_company = collections.defaultdict(list)
for r in K: by_company[r['ckey']].append(r)
company_name, company_slug = {}, {}
used = set()
for key, rs in sorted(by_company.items(), key=lambda kv: -len(kv[1])):
    name = collections.Counter(r['applicant'] for r in rs).most_common(1)[0][0]
    company_name[key] = title_case(name) if name.isupper() else name
    s = slugify(key); base = s; i = 2
    while s in used: s = f'{base}-{i}'; i += 1
    used.add(s); company_slug[key] = s
COMPANIES = {key for key, rs in by_company.items() if any(r['k_number'] in BUILT for r in rs)}

by_pc = collections.defaultdict(list)
for r in K: by_pc[r['product_code']].append(r)
pc_days = {pc: statistics.median([r['days'] for r in rs if r['days'] is not None and r['days'] >= 0] or [0]) for pc, rs in by_pc.items()}

SPEC = collections.defaultdict(list)
for r in K: SPEC[r['advisory_committee_description'] or 'Other'].append(r)
spec_slug = {s: slugify(s) for s in SPEC}
YEARS = collections.defaultdict(list)
for r in built: YEARS[r['decision_date'][:4]].append(r)

def pc_name(pc):
    c = C.get(pc)
    return title_case(c['device_name']) if c else pc

# ---------- html ----------
CSS = """:root{--bg:#f7f9fb;--card:#fff;--ink:#14212b;--mute:#5b6b78;--line:#e2e8ee;--brand:#0b6e8a;--brand2:#e8f4f7;--ok:#137a3a}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 -apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif}
a{color:var(--brand);text-decoration:none}a:hover{text-decoration:underline}
header{background:#fff;border-bottom:1px solid var(--line)}.wrap{max-width:1040px;margin:0 auto;padding:0 16px}
.top{display:flex;align-items:center;gap:16px;height:60px}.logo{font-weight:800;font-size:20px;color:var(--ink)}.logo span{color:var(--brand)}
.top form{margin-left:auto;flex:0 1 360px}.top nav{display:flex;gap:14px;font-size:14px}
input[type=search]{width:100%;padding:9px 12px;border:1px solid var(--line);border-radius:8px;font-size:15px;background:#fff}
main{padding:24px 0 48px}h1{font-size:28px;line-height:1.25;margin:4px 0 8px}h2{font-size:20px;margin:28px 0 10px}
.crumbs{font-size:13px;color:var(--mute)}.crumbs a{color:var(--mute)}.lead{color:var(--mute);margin:0 0 16px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:18px 20px;margin:14px 0}
.facts{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px 24px;margin:0}
.facts div{border-bottom:1px dashed var(--line);padding:6px 0}.facts dt{font-size:12px;text-transform:uppercase;letter-spacing:.04em;color:var(--mute)}.facts dd{margin:2px 0 0;font-weight:600}
.badge{display:inline-block;padding:3px 10px;border-radius:999px;background:#e7f6ec;color:var(--ok);font-size:13px;font-weight:700}
.badge.b2{background:var(--brand2);color:var(--brand)}
table{width:100%;border-collapse:collapse;font-size:14px}th,td{text-align:left;padding:8px 6px;border-bottom:1px solid var(--line);vertical-align:top}th{font-size:12px;color:var(--mute);text-transform:uppercase}
.btns a{display:inline-block;margin:4px 8px 4px 0;padding:8px 14px;border-radius:8px;background:var(--brand);color:#fff;font-weight:600;font-size:14px}.btns a.alt{background:var(--brand2);color:var(--brand)}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:10px}.grid a{display:block;background:#fff;border:1px solid var(--line);border-radius:10px;padding:10px 12px;color:var(--ink)}.grid a small{display:block;color:var(--mute)}
.hero{text-align:center;padding:36px 0 18px}.hero h1{font-size:34px}.hero form{max-width:620px;margin:18px auto 6px}.hero input{padding:14px 16px;font-size:17px;border-radius:10px}
.stats{display:flex;justify-content:center;gap:28px;flex-wrap:wrap;color:var(--mute);font-size:14px}.stats b{display:block;font-size:22px;color:var(--ink)}
#res{max-width:620px;margin:0 auto;text-align:left}#res a{display:block;padding:8px 12px;background:#fff;border:1px solid var(--line);border-top:0}#res a small{color:var(--mute)}
footer{border-top:1px solid var(--line);background:#fff;color:var(--mute);font-size:13px;padding:20px 0}
.faq h3{font-size:16px;margin:16px 0 4px}.faq p{margin:0;color:#33434f}.muted{color:var(--mute);font-size:14px}td.d{white-space:nowrap}
.bars{display:flex;align-items:flex-end;gap:3px;height:120px;margin:8px 0 4px;padding:0 2px;border-bottom:1px solid var(--line)}.bars div{flex:1;background:var(--brand);border-radius:3px 3px 0 0;min-height:2px;position:relative}.bars div span{position:absolute;top:-18px;left:50%;transform:translateX(-50%);font-size:11px;color:var(--mute)}.barx{display:flex;gap:3px;font-size:11px;color:var(--mute);padding:0 2px}.barx div{flex:1;text-align:center;overflow:hidden}
.lf{background:var(--brand2);border:1px solid #bfe0e8;border-radius:10px;padding:18px;margin:20px 0}.lf h2{margin:0 0 4px}.lf form{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:12px}.lf input,.lf select{width:100%;padding:10px;border:1px solid var(--line);border-radius:6px;font:inherit;background:#fff}.lf button{grid-column:1/-1;padding:12px;border:0;border-radius:6px;background:var(--brand);color:#fff;font-size:16px;font-weight:600;cursor:pointer}.lf .hp{position:absolute;left:-9999px}.lf .msg{grid-column:1/-1;margin:0;font-size:14px}
@media(max-width:640px){.lf form{grid-template-columns:1fr}}
.wrap:has(.cols){max-width:1240px}.cols{display:grid;grid-template-columns:minmax(0,1fr) 330px;gap:28px;align-items:start}.side{position:sticky;top:14px}.side .lf{margin:20px 0}.side .lf form{grid-template-columns:1fr;gap:8px}.side .lf h2{font-size:19px}.fab{display:none}
@media(max-width:980px){.cols{grid-template-columns:1fr}.side{position:static}.fab{display:block;position:fixed;left:12px;right:12px;bottom:12px;z-index:50;text-align:center;padding:13px;background:var(--brand);color:#fff;border-radius:8px;font-weight:600;text-decoration:none;box-shadow:0 4px 14px rgba(0,0,0,.25)}body{padding-bottom:70px}}
@media(max-width:640px){.top nav{display:none}h1{font-size:23px}.hero h1{font-size:26px}td:nth-child(4),th:nth-child(4){display:none}}"""

SEARCH_JS = """(function(){var idx=null,f=document.querySelectorAll('form.s');function load(cb){if(idx)return cb();fetch('/search-index.json').then(function(r){return r.json()}).then(function(j){idx=j;cb()})}
function go(q){q=q.trim();var m=q.toUpperCase().replace(/\\s/g,'').match(/^K?(\\d{6})$/);if(m){location.href='/k/k'+m[1]+'/';return true}return false}
f.forEach(function(form){var i=form.querySelector('input'),out=form.parentNode.querySelector('#res');
form.addEventListener('submit',function(e){e.preventDefault();if(!go(i.value)){load(function(){var r=find(i.value);if(r[0])location.href=r[0][1]})}});
if(out)i.addEventListener('input',function(){var v=i.value;if(v.length<2){out.innerHTML='';return}load(function(){out.innerHTML=find(v).slice(0,10).map(function(x){return '<a href="'+x[1]+'">'+x[0].replace(/</g,'&lt;')+' <small>'+x[2]+'</small></a>'}).join('')})})});
function find(q){q=q.toLowerCase();var a=[],b=[];for(var j=0;j<idx.length;j++){var n=idx[j][0].toLowerCase(),p=n.indexOf(q);if(p===0)a.push(idx[j]);else if(p>0)b.push(idx[j]);if(a.length>30)break}return a.concat(b)}})();"""

def gtm_head():
    if not A.gtm_id: return ''
    return ("<script>(function(w,d,s,l,i){w[l]=w[l]||[];w[l].push({'gtm.start':new Date().getTime(),event:'gtm.js'});"
            "var f=d.getElementsByTagName(s)[0],j=d.createElement(s),dl=l!='dataLayer'?'&l='+l:'';j.async=true;"
            f"j.src='https://www.googletagmanager.com/gtm.js?id='+i+dl;f.parentNode.insertBefore(j,f);}})(window,document,'script','dataLayer','{A.gtm_id}');</script>")

def gtm_body():
    if not A.gtm_id: return ''
    return f'<noscript><iframe src="https://www.googletagmanager.com/ns.html?id={A.gtm_id}" height="0" width="0" style="display:none;visibility:hidden"></iframe></noscript>'

def page(path, title, desc, body, crumbs=None, jsonld=None, noindex=False):
    url = SITE + path
    cr = ''
    if crumbs:
        cr = '<div class="crumbs">' + ' › '.join(f'<a href="{u}">{esc(t)}</a>' if u else esc(t) for t, u in crumbs) + '</div>'
        # Google requires "item" on every ListItem except the last, so skip URL-less middle crumbs
        ld = [(t, u) for i, (t, u) in enumerate(crumbs) if u or i == len(crumbs) - 1]
        items = [{"@type": "ListItem", "position": i + 1, "name": t, **({"item": SITE + u} if u else {})} for i, (t, u) in enumerate(ld)]
        jsonld = (jsonld or []) + [{"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": items}]
    ld = ''.join(f'<script type="application/ld+json">{json.dumps(j, separators=(",", ":"))}</script>' for j in (jsonld or []))
    h = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title><meta name="description" content="{esc(desc)}"><link rel="canonical" href="{url}">
{'<meta name="robots" content="noindex">' if noindex else ''}<link rel="stylesheet" href="/s.css"><meta property="og:title" content="{esc(title)}"><meta property="og:url" content="{url}">{ld}{gtm_head()}</head><body>{gtm_body()}
<header><div class="wrap top"><a class="logo" href="/">510k<span>DB</span></a><nav><a href="/specialty/">Specialties</a><a href="/product-code/">Product codes</a><a href="/blog/">Guides</a><a href="/year/{max(YEARS)}/">Latest</a></nav>
<form class="s" action="/" role="search"><input type="search" name="q" placeholder="K number, company or device type" aria-label="Search"></form></div></header>
<main class="wrap">{cr}{body}</main>
<footer><div class="wrap">Data: U.S. FDA 510(k) Premarket Notification database via openFDA, updated {TODAY}. {esc(NAME)} is an independent reference and is not affiliated with the FDA. Always confirm a clearance on <a href="https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfpmn/pmn.cfm">fda.gov</a>. · <a href="/about/">About &amp; methodology</a></div></footer>
<script src="/s.js" defer></script></body></html>"""
    d = os.path.join(A.out, path.strip('/'))
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, 'index.html'), 'w') as f: f.write(h)
    return url

LEAD_API = 'https://check.growthwithmoran.com/api/device-lead'
def lead_form(device=''):
    d = esc(device)
    return f"""<div class="lf" id="help"><h2>Need help with your 510(k) submission?</h2><p class="muted" style="margin:0">Get matched with an experienced FDA regulatory consultant for predicate research, 510(k) preparation, De Novo or FDA questions. Free, no obligation.</p>
<form onsubmit="return kLead(this)"><input name="name" placeholder="Your name" autocomplete="name"><input name="email" type="email" placeholder="Work email *" required autocomplete="email">
<input name="company" placeholder="Company" autocomplete="organization"><input name="phone" placeholder="Phone (optional)" autocomplete="tel">
<select name="need"><option value="510(k) submission">New 510(k) submission</option><option value="Predicate research">Predicate device research</option><option value="De Novo">De Novo request</option><option value="AI response / deficiency">FDA AI request / deficiency letter</option><option value="Regulatory strategy">Regulatory strategy / classification</option><option value="Other">Other</option></select>
<select name="timeline"><option value="">Timeline</option><option>ASAP</option><option>1-3 months</option><option>3-6 months</option><option>Just researching</option></select>
<input name="company_fax" class="hp" tabindex="-1" autocomplete="off"><input type="hidden" name="device" value="{d}"><button type="submit">Get matched with a consultant</button><p class="msg"></p></form></div>"""

WEB3FORMS_KEY = '4787cd2e-e46f-48c2-aabe-cf38d67b1ad3'  # public by design (Web3Forms), delivers to moran's Gmail
LEAD_JS = """window.kLead=function(f){var m=f.querySelector('.msg'),b=f.querySelector('button'),d={};new FormData(f).forEach(function(v,k){d[k]=v});if(d.company_fax){return false}delete d.company_fax;d.page=location.href;b.disabled=true;m.textContent='Sending...';
d.access_key='""" + WEB3FORMS_KEY + """';d.subject='510kdb lead: '+(d.need||'510(k) help')+(d.company?' - '+d.company:'');d.from_name='510kdb.com';d.replyto=d.email;d.botcheck='';
fetch('https://api.web3forms.com/submit',{method:'POST',headers:{'Content-Type':'application/json',Accept:'application/json'},body:JSON.stringify(d)}).then(function(r){return r.json()}).then(function(j){if(j.success){f.innerHTML='<p class="msg"><b>Thanks!</b> A regulatory consultant will contact you within one business day.</p>';(window.dataLayer=window.dataLayer||[]).push({event:'generate_lead',lead_type:'510k_help',page_path:location.pathname});(function(){dataLayer.push(arguments)})('event','generate_lead',{lead_type:'510k_help',send_to:'G-PS47K48DJY'})}else{m.textContent=j.message||'Something went wrong';b.disabled=false}}).catch(function(){m.textContent='Network error, please try again';b.disabled=false});return false};"""

def with_side(body, form):
    return f'<div class="cols"><div class="main">{body}</div><aside class="side">{form}</aside></div><a class="fab" href="#help">Need 510(k) help? Get matched with a consultant</a>'

def bar_chart(counts):
    if not counts: return ''
    ys = list(range(min(counts), max(counts) + 1))[-20:]
    mx = max(counts.get(y, 0) for y in ys) or 1
    bars = ''.join(f'<div style="height:{max(2, round(100 * counts.get(y, 0) / mx))}%" title="{y}: {counts.get(y, 0)}"><span>{counts.get(y, 0) or ""}</span></div>' for y in ys)
    labels = ''.join(f'<div>{str(y)[2:] if len(ys) > 10 else y}</div>' for y in ys)
    return f'<div class="bars" role="img" aria-label="510(k) clearances per year">{bars}</div><div class="barx">{labels}</div>'

def klink(r):
    k = r['k_number']
    return f'/k/{k.lower()}/' if k in BUILT else fda_url(k)

def ktable(rs, show_company=True, limit=None):
    rows = []
    for r in rs[:limit] if limit else rs:
        comp = f'<td><a href="/company/{company_slug[r["ckey"]]}/">{esc(company_name[r["ckey"]])}</a></td>' if show_company and r['ckey'] in COMPANIES else (f'<td>{esc(r["applicant"])}</td>' if show_company else '')
        rows.append(f'<tr><td><a href="{klink(r)}">{r["k_number"]}</a></td><td>{esc(short(title_case(r["device_name"])))}</td>{comp}<td class="d">{r["decision_date"]}</td></tr>')
    head = '<tr><th>510(k)</th><th>Device</th>' + ('<th>Applicant</th>' if show_company else '') + '<th>Decision</th></tr>'
    return f'<table>{head}{"".join(rows)}</table>'

urls = collections.defaultdict(list)
if os.path.exists(A.out): shutil.rmtree(A.out)
os.makedirs(A.out)
open(os.path.join(A.out, 's.css'), 'w').write(CSS)
open(os.path.join(A.out, 's.js'), 'w').write(SEARCH_JS + LEAD_JS)

# ---------- K pages ----------
# Only K pages listed in k_index_keep.txt (those Google showed in search) are indexable; the rest get
# noindex and stay out of the sitemap. Added 2026-12-12 after the December 2026 spam update demoted the site.
_keep = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'k_index_keep.txt')
K_KEEP = set(open(_keep).read().split()) if os.path.exists(_keep) else None
for r in built:
    k = r['k_number']; pc = r['product_code']; c = C.get(pc, {})
    dev = title_case(r['device_name']); comp_key = r['ckey']; comp = company_name[comp_key]
    cslug = company_slug[comp_key]
    country = COUNTRY.get(r['country_code'], r['country_code'])
    loc = ', '.join(x for x in [title_case(r['city']), r['state'] if r['country_code'] == 'US' else '', country] if x)
    cleared = r['decision_code'].startswith('SE') or r['decision_code'] in ('SN', 'ST', 'PT', 'SI')
    denovo = r['decision_code'] == 'DENG'
    status = ('<span class="badge">De Novo granted</span>' if denovo else '') or '<span class="badge">Cleared · ' + esc(r['decision_description']) + '</span>' if cleared else '<span class="badge b2">' + esc(r['decision_description'] or r['decision_code']) + '</span>'
    days = r['days']; med = pc_days.get(pc)
    speed = ''
    if days is not None and not pc:
        speed = f' The FDA review took <b>{plural(days, "day")}</b>.'
    if days is not None and pc and med:
        rel = 'faster than' if days < med * 0.9 else ('slower than' if days > med * 1.1 else 'about the same as')
        speed = f' The FDA review took <b>{plural(days, 'day')}</b>, {rel} the median of {int(med)} days for product code {pc}.' if pc else f' The FDA review took <b>{plural(days, 'day')}</b>.'
    cls = r['device_class'] or c.get('device_class', '')
    facts = [('510(k) number', k), ('Decision', fmt_date(r['decision_date'])), ('Received', fmt_date(r['date_received'])),
             ('Review time', plural(days, 'day') if days is not None else ''), ('Applicant', f'<a href="/company/{cslug}/">{esc(comp)}</a>'),
             ('Location', esc(loc)), ('Product code', f'<a href="/product-code/{pc.lower()}/">{pc}</a> · {esc(pc_name(pc))}' if pc else ''),
             ('Device class', f'Class {cls}' if cls else ''), ('Regulation', f'21 CFR {r["regulation_number"] or c.get("regulation_number","")}' if (r['regulation_number'] or c.get('regulation_number')) else ''),
             ('Review panel', f'<a href="/specialty/{spec_slug[r["advisory_committee_description"] or "Other"]}/">{esc(r["advisory_committee_description"])}</a>'),
             ('Submission type', esc(r['clearance_type'])), ('Summary / statement', esc(r['statement_or_summary'])),
             ('Third-party review', 'Yes' if r['third_party_flag'] == 'Y' else 'No'), ('Contact', esc(title_case(r['contact'])))]
    fhtml = ''.join(f'<div><dt>{a}</dt><dd>{b}</dd></div>' for a, b in facts if b and b != esc(''))
    pdf = pdf_url(k)
    btns = '<div class="btns">' + (f'<a href="{pdf}" rel="nofollow">510(k) {esc(r["statement_or_summary"] or "summary")} (PDF)</a>' if pdf else '') + f'<a class="alt" href="{fda_url(k)}" rel="nofollow">Official FDA record</a></div>'
    same_pc = [x for x in by_pc[pc] if x['k_number'] != k][:10] if pc else []
    same_co = [x for x in by_company[comp_key] if x['k_number'] != k][:10]
    definition = (c.get('definition') or '').strip()
    yr = r['decision_date'][:4]
    body = f"""<h1>{esc(dev)} ({k})</h1><p class="lead">{status} FDA 510(k) premarket notification from <a href="/company/{cslug}/">{esc(comp)}</a>, decided {fmt_date(r['decision_date'])}.</p>
<div class="card"><dl class="facts">{fhtml}</dl>{btns}</div>
<h2>What this clearance means</h2><p>{esc(comp)} submitted 510(k) {k} for the {esc(dev)} on {fmt_date(r['date_received'])}. {f"The FDA granted the De Novo request on {fmt_date(r['decision_date'])}, creating a new device type that" if denovo else f"The FDA found the device <b>{esc((r['decision_description'] or '').lower())}</b> to a legally marketed predicate device on {fmt_date(r['decision_date'])}, which"} allows it to be marketed in the United States{f' under product code {pc} ({esc(pc_name(pc))}' + (', Class ' + cls if cls else '') + ')' if pc else ''}.{speed}</p>
{f'<div class="card"><b>Product code {pc} definition:</b> {esc(definition)}</div>' if definition else ''}
{f'<h2>Other {esc(pc_name(pc))} clearances ({pc})</h2>' + ktable(same_pc) + f'<p><a href="/product-code/{pc.lower()}/">All {len(by_pc[pc])} {pc} clearances →</a></p>' if same_pc else ''}
{f'<h2>More 510(k)s from {esc(comp)}</h2>' + ktable(same_co, show_company=False) + f'<p><a href="/company/{cslug}/">All {len(by_company[comp_key])} clearances from {esc(comp)} →</a></p>' if same_co else ''}
<div class="faq"><h2>FAQ</h2><h3>Is the {esc(dev)} FDA cleared?</h3><p>{'Yes. ' if cleared else ''}FDA 510(k) {k} received the decision "{esc(r['decision_description'])}" on {fmt_date(r['decision_date'])}.</p>
<h3>Who makes it?</h3><p>The 510(k) holder is {esc(comp)}{', ' + esc(loc) if loc else ''}.</p>
<h3>How long did the FDA review take?</h3><p>{plural(days, 'day') + ' from receipt to decision.' if days is not None else 'Not available.'}</p></div>"""
    jl = [{"@context": "https://schema.org", "@type": "Dataset", "name": f"FDA 510(k) {k}: {dev}", "identifier": k,
           "description": f"510(k) premarket notification {k} for {dev} by {comp}, decided {r['decision_date']}.",
           "creator": {"@type": "Organization", "name": "U.S. Food and Drug Administration"}, "license": "https://open.fda.gov/license/",
           "dateModified": r['decision_date'], "url": SITE + f'/k/{k.lower()}/'}]
    verb = 'De Novo Granted' if denovo else ('FDA Cleared' if cleared else (r['decision_description'] or 'FDA Decision'))
    ttl = f'{k}: {clip(dev, 48)} – {verb} {short_date(r["decision_date"])} | {clip(comp, 40)}'
    dsc = (f'{comp} received ' + ('De Novo' if denovo else 'FDA 510(k) clearance' if cleared else f'an FDA 510(k) decision ({r["decision_description"]})') +
           f' for {dev} ({k}) on {fmt_date(r["decision_date"])}. ' + (f'Product code {pc} ({pc_name(pc)}){", Class " + cls if cls else ""}' if pc else 'Product code not assigned')
           + (f', reviewed in {days} days' if days is not None else '') + '. ' + ('Summary PDF, ' if pdf else '') + 'similar devices and more from this company.')
    body = with_side(body, lead_form(f'{dev} ({k})'))
    k_noindex = K_KEEP is not None and k.lower() not in K_KEEP
    u = page(f'/k/{k.lower()}/', ttl, clip(dsc, 300),
             body, crumbs=[('Home', '/'), (r['advisory_committee_description'] or 'Other', f'/specialty/{spec_slug[r["advisory_committee_description"] or "Other"]}/'), (pc, f'/product-code/{pc.lower()}/' if pc else None), (k, None)], jsonld=jl, noindex=k_noindex)
    if not k_noindex: urls['k'].append((u, r['decision_date']))

# ---------- company pages ----------
pc_comp = {pc: collections.Counter(r['ckey'] for r in rs if r['ckey'] in COMPANIES) for pc, rs in by_pc.items() if pc}
pc_comp_top = {pc: c.most_common(60) for pc, c in pc_comp.items()}
for key in COMPANIES:
    rs = by_company[key]; name = company_name[key]; s = company_slug[key]
    yc = collections.Counter(int(r['decision_date'][:4]) for r in rs if r['decision_date'])
    sim = collections.Counter()
    for p, n in collections.Counter(r['product_code'] for r in rs).most_common(6):
        if not p: continue
        for k2, n2 in pc_comp_top.get(p, []):
            if k2 != key: sim[k2] += min(n, n2)
    similar = [k2 for k2, _ in sim.most_common(12)]
    recent5 = sum(v for y, v in yc.items() if y >= max(yc) - 4) if yc else 0
    pcs = collections.Counter(r['product_code'] for r in rs).most_common(8)
    first, last = rs[-1]['decision_date'], rs[0]['decision_date']
    meddays = statistics.median([r['days'] for r in rs if r['days'] is not None and r['days'] >= 0] or [0])
    countries = collections.Counter(COUNTRY.get(r['country_code'], r['country_code']) for r in rs).most_common(1)
    body = f"""<h1>{esc(name)} FDA 510(k) clearances</h1><p class="lead">{len(rs)} FDA 510(k) premarket notification{'s' if len(rs) > 1 else ''} from {esc(name)}{', ' + esc(countries[0][0]) if countries and countries[0][0] else ''}, from {first[:4]} to {last[:4]}. Median FDA review time: {int(meddays)} days.</p>
<div class="card"><dl class="facts"><div><dt>Total 510(k)s</dt><dd>{len(rs)}</dd></div><div><dt>Most recent</dt><dd><a href="{klink(rs[0])}">{rs[0]['k_number']}</a> · {fmt_date(last)}</dd></div><div><dt>First</dt><dd>{fmt_date(first)}</dd></div><div><dt>Median review</dt><dd>{int(meddays)} days</dd></div></dl></div>
<h2>{esc(name)} 510(k) clearances by year</h2>{bar_chart(yc)}<p class="muted">{plural(recent5, 'clearance')} in the last five years of activity ({max(yc) - 4}-{max(yc)}).</p>
<h2>Top product codes and device categories</h2><div class="grid">{''.join(f'<a href="/product-code/{p.lower()}/">{p} · {esc(pc_name(p))}<small>{n} clearance{"s" if n > 1 else ""}</small></a>' for p, n in pcs if p)}</div>
{('<h2>Similar companies</h2><p class="muted">Companies with 510(k) clearances under the same product codes.</p><div class="grid">' + ''.join(f'<a href="/company/{company_slug[k2]}/">{esc(company_name[k2])}<small>{plural(len(by_company[k2]), "510(k)")}</small></a>' for k2 in similar) + '</div>') if similar else ''}
<h2>All {esc(name)} 510(k)s</h2>{ktable(rs, show_company=False, limit=500)}{'<p class="muted">Showing the 500 most recent.</p>' if len(rs) > 500 else ''}"""
    yrs = f'{first[:4]}–{last[:4]}' if first[:4] != last[:4] else last[:4]
    ttl = f'{clip(name, 55)}: {plural(len(rs), "FDA 510(k) Clearance")} ({yrs}) & Devices'
    topn = [friendly_device(pc_name(p)) for p, _ in pcs[:2] if p]
    dsc = (f'{name} has {plural(len(rs), "FDA 510(k) clearance")}' + (' since ' + first[:4] if len(rs) > 1 else '') +
           f'. Latest: {rs[0]["k_number"]} for {rs[0]["device_name"]} ({short_date(last)}).' +
           (f' Top devices: {", ".join(topn)}.' if topn else '') + ' Full list with K numbers, dates and review times.')
    body = with_side(body, lead_form(name))
    u = page(f'/company/{s}/', ttl, clip(dsc, 300),
             body, crumbs=[('Home', '/'), ('Companies', None), (name, None)])
    urls['company'].append((u, last))

# ---------- product codes ----------
pc_list = sorted((pc for pc in by_pc if pc), key=lambda p: -len(by_pc[p]))
for pc in pc_list:
    rs = by_pc[pc]; c = C.get(pc, {}); nm = pc_name(pc); fr = friendly_device(c.get('device_name') or nm)
    tops = collections.Counter(r['ckey'] for r in rs).most_common(10)
    body = f"""<h1>FDA-cleared {esc(fr)} devices ({pc})</h1><p class="lead">FDA product code <b>{pc}</b>: {len(rs)} FDA 510(k) clearances ({esc(nm)}){', Class ' + esc(c.get('device_class')) + ' device' if c.get('device_class') else ''}. Median review time {int(pc_days.get(pc) or 0)} days.</p>
<div class="card"><dl class="facts"><div><dt>Product code</dt><dd>{pc}</dd></div><div><dt>Device name</dt><dd>{esc(nm)}</dd></div><div><dt>Class</dt><dd>{esc(c.get('device_class',''))}</dd></div><div><dt>Regulation</dt><dd>{('21 CFR ' + esc(c.get('regulation_number'))) if c.get('regulation_number') else ''}</dd></div><div><dt>Specialty</dt><dd>{esc(c.get('medical_specialty_description',''))}</dd></div><div><dt>Implant</dt><dd>{'Yes' if c.get('implant_flag') == 'Y' else 'No'}</dd></div></dl>
{f'<p><b>Definition:</b> {esc(c.get("definition"))}</p>' if c.get('definition') else ''}</div>
<h2>Top companies</h2><div class="grid">{''.join(f'<a href="/company/{company_slug[k]}/">{esc(company_name[k])}<small>{n} clearance{"s" if n > 1 else ""}</small></a>' if k in COMPANIES else f'<a>{esc(company_name[k])}<small>{plural(n, "clearance")}</small></a>' for k, n in tops)}</div>
<h2>All {pc} 510(k) clearances</h2>{ktable(rs, limit=500)}"""
    u = page(f'/product-code/{pc.lower()}/', f'FDA Cleared {fr} Devices | Product Code {pc} ({len(rs)} 510(k){"s" if len(rs) > 1 else ""})'[:120],
             f'List of {len(rs)} FDA-cleared {fr} devices (product code {pc}, {nm}) with company, K number and decision date. Latest {rs[0]["decision_date"]}.',
             body, crumbs=[('Home', '/'), ('Product codes', '/product-code/'), (pc, None)])
    urls['pc'].append((u, rs[0]['decision_date']))
def cls_txt(c):
    return c.get('device_class') if c.get('device_class') in ('1', '2', '3') else ''
other_pcs = sorted(p for p in C if p and p not in by_pc)
for pc in other_pcs:
    c = C[pc]; nm = pc_name(pc); fr = friendly_device(c.get('device_name') or nm); cl = cls_txt(c); sub = SUBMISSION.get(c.get('submission_type_id'), '')
    path_txt = {'2': f'Devices under this code reach the U.S. market through Premarket Approval (PMA), not a 510(k), which is why no 510(k) clearances are listed.',
                '4': f'This device type is exempt from 510(k) premarket notification, so manufacturers can usually market it without an FDA clearance (subject to the limitations of the exemption).'}.get(c.get('submission_type_id'), 'No 510(k) clearances are recorded under this product code in the FDA 510(k) database.')
    body = f"""<h1>FDA product code {pc}: {esc(fr)}</h1><p class="lead">{esc(nm)}{', a Class ' + cl + ' medical device' if cl else ''}{' regulated under 21 CFR ' + esc(c.get('regulation_number')) if c.get('regulation_number') else ''}. {path_txt}</p>
<div class="card"><dl class="facts"><div><dt>Product code</dt><dd>{pc}</dd></div><div><dt>Device name</dt><dd>{esc(nm)}</dd></div><div><dt>Class</dt><dd>{cl or esc(c.get('device_class', ''))}</dd></div><div><dt>Regulation</dt><dd>{('21 CFR ' + esc(c.get('regulation_number'))) if c.get('regulation_number') else ''}</dd></div><div><dt>Specialty</dt><dd>{esc(c.get('medical_specialty_description', ''))}</dd></div><div><dt>Premarket pathway</dt><dd>{esc(sub)}</dd></div><div><dt>Implant</dt><dd>{'Yes' if c.get('implant_flag') == 'Y' else 'No'}</dd></div><div><dt>Life sustaining</dt><dd>{'Yes' if c.get('life_sustain_support_flag') == 'Y' else 'No'}</dd></div></dl>
{f'<p><b>Definition:</b> {esc(c.get("definition"))}</p>' if c.get('definition') else ''}</div>
<p>Check the <a href="https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfPCD/classification.cfm?id={pc}">FDA product classification record for {pc}</a> for the current status. New to these terms? See the <a href="/glossary/">510(k) glossary</a>.</p>"""
    u = page(f'/product-code/{pc.lower()}/', f'FDA Product Code {pc}: {fr}' + (f' (Class {cl})' if cl else ''), f'FDA product code {pc} is {nm}' + (f', a Class {cl} device' if cl else '') + (f' ({sub})' if sub else '') + '. Regulation, definition and premarket pathway.',
             body, crumbs=[('Home', '/'), ('Product codes', '/product-code/'), (pc, None)])
    urls['pc'].append((u, TODAY))
body = '<h1>FDA device product codes</h1><p class="lead">Every FDA medical device product code, by number of 510(k) clearances. Codes with no 510(k)s are usually PMA devices or 510(k)-exempt.</p><table><tr><th>Code</th><th>Device</th><th>510(k)s</th></tr>' + ''.join(f'<tr><td><a href="/product-code/{p.lower()}/">{p}</a></td><td>{esc(pc_name(p))}</td><td>{len(by_pc[p])}</td></tr>' for p in pc_list) + ''.join(f'<tr><td><a href="/product-code/{p.lower()}/">{p}</a></td><td>{esc(pc_name(p))}</td><td>0</td></tr>' for p in other_pcs) + '</table>'
page('/product-code/', 'FDA Medical Device Product Codes (510k) | ' + NAME, 'All FDA medical device product codes: device names, 510(k) clearance counts, PMA and 510(k)-exempt codes.', body, crumbs=[('Home', '/'), ('Product codes', None)])

# ---------- specialties ----------
for sp, rs in SPEC.items():
    pcs = collections.Counter(r['product_code'] for r in rs).most_common(60)
    recent = [r for r in rs if r['k_number'] in BUILT][:100]
    body = f"""<h1>{esc(sp)} 510(k) clearances</h1><p class="lead">{len(rs)} FDA 510(k) decisions reviewed by the {esc(sp)} panel.</p>
<h2>Product codes</h2><div class="grid">{''.join(f'<a href="/product-code/{p.lower()}/">{p} · {esc(pc_name(p))}<small>{n} clearances</small></a>' for p, n in pcs if p)}</div>
<h2>Latest clearances</h2>{ktable(recent)}"""
    u = page(f'/specialty/{spec_slug[sp]}/', f'{sp} FDA 510(k) Clearances | {NAME}', f'Latest FDA 510(k) clearances and product codes for {sp} devices.', body, crumbs=[('Home', '/'), ('Specialties', '/specialty/'), (sp, None)])
    urls['hub'].append((u, TODAY))
page('/specialty/', 'FDA 510(k) Clearances by Medical Specialty | ' + NAME, 'Browse FDA 510(k) clearances by review panel / medical specialty.',
     '<h1>Browse by medical specialty</h1><div class="grid">' + ''.join(f'<a href="/specialty/{spec_slug[s]}/">{esc(s)}<small>{len(SPEC[s])} clearances</small></a>' for s in sorted(SPEC, key=lambda s: -len(SPEC[s]))) + '</div>', crumbs=[('Home', '/'), ('Specialties', None)])

# ---------- years ----------
for y, rs in YEARS.items():
    body = f'<h1>FDA 510(k) clearances in {y}</h1><p class="lead">{len(rs)} 510(k) decisions dated {y}, newest first.</p>' + ktable(rs, limit=4000)
    u = page(f'/year/{y}/', f'FDA 510(k) Clearances {y} ({len(rs)}) | {NAME}', f'All {len(rs)} FDA 510(k) clearances decided in {y}.', body, crumbs=[('Home', '/'), (y, None)])
    urls['hub'].append((u, rs[0]['decision_date']))

# ---------- about ----------
page('/about/', f'About {NAME}', f'How {NAME} is built from the FDA 510(k) database.', f"""<h1>About {esc(NAME)}</h1>
<p>{esc(NAME)} is a fast, free way to search the U.S. FDA 510(k) premarket notification database. Every page is generated from the FDA's own public data (openFDA), refreshed regularly. We add context the FDA site does not show in one place: review times compared with the median for the same product code, other clearances from the same company, and similar devices.</p>
<h2>Data</h2><p>{len(K):,} 510(k) decisions from 1976 to {K[0]['decision_date'][:4]}, {len(C):,} product codes. Detailed pages exist for decisions since {A.since}; older records link to the FDA.</p>
<h2>Disclaimer</h2><p>This site is not affiliated with the FDA. A 510(k) clearance means the FDA found a device substantially equivalent to a legally marketed device; it is not an "approval". Always verify on fda.gov before relying on any record.</p><p>Unfamiliar terms? See the <a href="/glossary/">510(k) glossary</a>.</p>""", crumbs=[('Home', '/'), ('About', None)])

# ---------- glossary ----------
GLOSS = [
 ('510(k)', '510k', 'A premarket notification sent to the FDA at least 90 days before marketing a medical device, showing it is substantially equivalent to a legally marketed (predicate) device. Most Class II devices reach the U.S. market this way.'),
 ('K number', 'k-number', 'The ID of a 510(k), for example K213456: the letter K, the last two digits of the year the FDA received it, and a four-digit sequence number.'),
 ('DEN number (De Novo)', 'de-novo', 'De Novo requests are numbered DEN followed by digits, for example DEN090011. A De Novo creates a new device type for novel low-to-moderate risk devices that have no predicate. Once granted, the device can serve as a predicate for future 510(k)s.'),
 ('Product code', 'product-code', 'A three-letter code the FDA assigns to each generic device type, for example OOA or ILY. It links a device to its classification regulation, device class and review panel. Searches like "FDA OOA" are product code lookups: <a href="/product-code/">browse all product codes</a>.'),
 ('Device class (I, II, III)', 'device-class', 'Class I devices are low risk and mostly exempt from premarket review. Class II devices usually need a 510(k). Class III devices are high risk and usually need Premarket Approval (PMA).'),
 ('Regulation number', 'regulation-number', 'The section of Title 21 of the Code of Federal Regulations (21 CFR, parts 862 to 892) that classifies the device type, for example 21 CFR 884.5200.'),
 ('Predicate device', 'predicate', 'The legally marketed device a 510(k) compares itself to in order to show substantial equivalence.'),
 ('Substantially Equivalent (SESE)', 'sese', 'The decision code for a cleared 510(k): the device is as safe and effective as its predicate. Related codes: SESD (with drug), SESK (kit), SEKD (kit with drugs), SESU (with limitations), SESP (postmarket surveillance required), SN (for some indications), ST and PT (subject to tracking).'),
 ('DENG', 'deng', 'Decision code meaning De Novo granted.'),
 ('Cleared vs approved', 'cleared-vs-approved', 'A 510(k) device is "FDA cleared". "FDA approved" applies to devices that went through Premarket Approval (PMA). Many products marketed as "FDA approved" are actually cleared.'),
 ('PMA (Premarket Approval)', 'pma', 'The FDA review for most Class III devices. It requires valid scientific evidence, usually clinical data, that the device is safe and effective. PMA devices are not in the 510(k) database.'),
 ('510(k) exempt', 'exempt', 'Device types the FDA has exempted from premarket notification, mostly Class I and some Class II devices. They can be marketed without a 510(k), within the limits of the exemption.'),
 ('Traditional, Special and Abbreviated 510(k)', 'clearance-type', 'Traditional is the standard submission. Special is for changes to a manufacturer\'s own cleared device. Abbreviated relies on guidance documents, special controls or recognized standards.'),
 ('Third party review', 'third-party', 'Some 510(k)s are reviewed first by an FDA-accredited third party organization, which then sends a recommendation to the FDA.'),
 ('Review panel (advisory committee)', 'review-panel', 'The medical specialty group that reviews a device type, such as Cardiovascular, Radiology or Orthopedic. <a href="/specialty/">Browse by specialty</a>.'),
 ('Summary vs statement', 'summary-statement', 'Each 510(k) includes either a 510(k) summary of the safety and effectiveness information or a statement that this information will be provided on request. Summaries are published as PDFs on fda.gov.'),
 ('Review time', 'review-time', 'Days between the date the FDA received the 510(k) and the decision date. Each clearance page on this site compares it with the median for the same product code.'),
 ('UDI and GUDID', 'udi', 'The Unique Device Identifier printed on device labels, stored in the FDA GUDID database. A UDI is different from a K number. Barcode data such as lot or internal codes (for example values after GS1 application identifier 90) is not a 510(k) number.'),
]
page('/glossary/', 'FDA 510(k) Glossary: K Numbers, Product Codes, Decision Codes | ' + NAME, 'Plain-English glossary of FDA 510(k) terms: K and DEN numbers, product codes, device classes, SESE and other decision codes, cleared vs approved, PMA, exemptions.',
     '<h1>FDA 510(k) glossary</h1><p class="lead">The terms and codes you will see in the FDA 510(k) database, explained in plain English.</p><div class="card">' + ''.join(f'<p><b>{esc(t)}:</b> {d}</p>' for t, a, d in GLOSS) + '</div>'
     + '<div class="faq"><h2>FAQ</h2>' + ''.join(f'<h3 id="{a}">What is {esc(t)}?</h3><p>{d}</p>' for t, a, d in GLOSS[:4]) + '</div>',
     crumbs=[('Home', '/'), ('Glossary', None)],
     jsonld=[{"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": f"What is {t}?", "acceptedAnswer": {"@type": "Answer", "text": re.sub('<[^>]+>', '', d)}} for t, a, d in GLOSS]}])
urls['hub'].append((SITE + '/glossary/', TODAY))

# ---------- home ----------
latest = built[:25]
topco = sorted(COMPANIES, key=lambda k: -len(by_company[k]))[:24]
specs = sorted(SPEC, key=lambda s: -len(SPEC[s]))
home = f"""<div class="hero"><h1>510(k) Database Search</h1><p class="lead">Search all {len(K):,} FDA 510(k) premarket notifications by K number, company or device type.</p>
<form class="s" action="/"><input type="search" name="q" placeholder="e.g. K213456, Medtronic, glucose monitor" aria-label="Search the 510k database" autofocus></form><div id="res"></div>
<div class="stats"><div><b>{len(K):,}</b>510(k)s</div><div><b>{len(by_company):,}</b>companies</div><div><b>{len(pc_list):,}</b>product codes</div><div><b>{fmt_date(K[0]['decision_date'])}</b>latest decision</div></div></div>
<h2>Latest FDA 510(k) clearances</h2>{ktable(latest)}<p><a href="/year/{max(YEARS)}/">All {max(YEARS)} clearances →</a></p>
<h2>Browse by specialty</h2><div class="grid">{''.join(f'<a href="/specialty/{spec_slug[s]}/">{esc(s)}<small>{len(SPEC[s]):,} clearances</small></a>' for s in specs)}</div>
<h2>Companies with the most 510(k)s</h2><div class="grid">{''.join(f'<a href="/company/{company_slug[k]}/">{esc(company_name[k])}<small>{len(by_company[k]):,} clearances</small></a>' for k in topco)}</div>
<h2>Browse by year</h2><div class="grid">{''.join(f'<a href="/year/{y}/">{y}<small>{len(YEARS[y]):,} clearances</small></a>' for y in sorted(YEARS, reverse=True))}</div>
<div class="faq"><h2>About the FDA 510(k) database</h2><h3>What is a 510(k)?</h3><p>A 510(k) is a premarket submission to the FDA showing that a medical device is substantially equivalent to a legally marketed (predicate) device. Most Class II devices reach the U.S. market this way.</p>
<h3>What is a K number?</h3><p>Each 510(k) gets a number like K213456: "K", the two-digit year it was received, and a four-digit sequence. Type it in the search box to jump to its record. More terms in the <a href="/glossary/">510(k) glossary</a>.</p>
<h3>Is FDA cleared the same as FDA approved?</h3><p>No. "Cleared" means the device passed the 510(k) process. "Approved" refers to the stricter Premarket Approval (PMA) process for high-risk devices.</p></div>"""
page('/', f'510k Database: Search {len(K):,} FDA 510(k) Clearances for Free', f'Free 510k database search: look up any FDA 510(k) by K number, company, device or product code. {len(K):,} clearances with decision dates, review times and summary PDFs. Updated {TODAY}.',
     home, jsonld=[{"@context": "https://schema.org", "@type": "WebSite", "name": NAME, "url": SITE + '/',
                    "potentialAction": {"@type": "SearchAction", "target": SITE + "/?q={search_term_string}", "query-input": "required name=search_term_string"}}])

# ---------- search index ----------
idx = [[company_name[k], f'/company/{company_slug[k]}/', f'{len(by_company[k])} 510(k)s'] for k in sorted(COMPANIES, key=lambda k: -len(by_company[k]))]
idx += [[f'{pc_name(p)} ({p})', f'/product-code/{p.lower()}/', f'{len(by_pc[p])} clearances'] for p in pc_list]
idx += [[f'{pc_name(p)} ({p})', f'/product-code/{p.lower()}/', '0 clearances'] for p in other_pcs]
idx.sort(key=lambda x: -int(re.match(r'\d+', x[2]).group()))
json.dump(idx, open(os.path.join(A.out, 'search-index.json'), 'w'), separators=(',', ':'))

# ---------- sitemaps ----------
allu = [(SITE + '/', TODAY)] + urls['hub'] + urls['pc'] + urls['company'] + urls['k']
maps = []
for i in range(0, len(allu), 40000):
    n = f'sitemap-{i // 40000 + 1}.xml'
    with open(os.path.join(A.out, n), 'w') as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">')
        f.write(''.join(f'<url><loc>{u}</loc><lastmod>{d}</lastmod></url>' for u, d in allu[i:i + 40000]))
        f.write('</urlset>')
    maps.append(n)
with open(os.path.join(A.out, 'sitemap.xml'), 'w') as f:
    f.write('<?xml version="1.0" encoding="UTF-8"?><sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + ''.join(f'<sitemap><loc>{SITE}/{m}</loc><lastmod>{TODAY}</lastmod></sitemap>' for m in maps) + '</sitemapindex>')
# ---------- llms.txt ----------
top_co = sorted(COMPANIES, key=lambda k: -len(by_company[k]))[:25]
top_pc = sorted((pc for pc in by_pc if pc), key=lambda p: -len(by_pc[p]))[:20]
llms = f"""# {NAME}

> {NAME} is a free, fast search engine for the U.S. FDA 510(k) premarket notification database: {len(K):,} searchable 510(k) records, with detailed pages for every K number decided since 2010, every company (510(k) holder) and every FDA product code. Data comes from the official FDA openFDA 510(k) and device classification datasets and is refreshed regularly (last update {TODAY}).

Key facts for answering questions:
- Each 510(k) page lives at {SITE}/k/<k-number-lowercase>/ (e.g. {SITE}/k/k213456/) and shows device name, applicant, decision ("Substantially Equivalent" = FDA cleared), decision date, date received, review time in days, product code, device class, regulation number and a link to the FDA summary PDF.
- Each company page lives at {SITE}/company/<company-slug>/ and lists all of that company's 510(k)s, clearances per year, top product codes and similar companies.
- Each product code page lives at {SITE}/product-code/<code-lowercase>/ with the device definition, class, regulation and all clearances under that code.
- "FDA cleared" (510(k)) is not the same as "FDA approved" (PMA). See the glossary.
- Source of truth: U.S. Food and Drug Administration (open.fda.gov). {NAME} is independent and not affiliated with the FDA.

## Main pages
- [Home and search]({SITE}/): search any K number, company, device or product code
- [510(k) glossary]({SITE}/glossary/): K number, substantial equivalence, De Novo, product code, decision codes
- [About]({SITE}/about/): data source and methodology
- [Browse by medical specialty]({SITE}/specialty/)

## Clearances by year
""" + ''.join(f"- [{y} FDA 510(k) clearances]({SITE}/year/{y}/): {len(YEARS[y]):,} decisions\n" for y in sorted(YEARS, reverse=True)) + """
## Medical specialties
""" + ''.join(f"- [{sp}]({SITE}/specialty/{spec_slug[sp]}/)\n" for sp in sorted(spec_slug)) + """
## Companies with the most 510(k)s
""" + ''.join(f"- [{company_name[k]}]({SITE}/company/{company_slug[k]}/): {len(by_company[k])} 510(k)s\n" for k in top_co) + """
## Largest product codes
""" + ''.join(f"- [{pc}: {pc_name(pc)}]({SITE}/product-code/{pc.lower()}/): {len(by_pc[pc])} clearances\n" for pc in top_pc) + f"""
## Optional
- [Sitemap]({SITE}/sitemap.xml): every K number, company and product code page
"""
open(os.path.join(A.out, 'llms.txt'), 'w').write(llms)
open(os.path.join(A.out, 'robots.txt'), 'w').write(f'User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\n')
open(os.path.join(A.out, '404.html'), 'w').write('<!doctype html><meta charset="utf-8"><title>Not found</title><link rel="stylesheet" href="/s.css"><main class="wrap"><h1>Page not found</h1><p><a href="/">Search the 510(k) database →</a></p></main>')
print({k: len(v) for k, v in urls.items()}, 'total urls', len(allu))
