"""Compact the openFDA 510(k) + classification dumps into small JSON files.
usage: python3 extract.py RAW_DIR OUT_DIR
"""
import json, sys, os, gzip
raw, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
K = json.load(open(os.path.join(raw, 'device-510k-0001-of-0001.json')))['results']
keep = ['k_number','applicant','contact','device_name','decision_date','date_received','decision_code',
        'decision_description','product_code','advisory_committee','advisory_committee_description',
        'clearance_type','statement_or_summary','city','state','country_code','zip_code','third_party_flag',
        'expedited_review_flag']
rows = []
for r in K:
    o = {k: (r.get(k) or '').strip() if isinstance(r.get(k), str) else r.get(k) for k in keep}
    of = r.get('openfda') or {}
    o['device_class'] = of.get('device_class') or ''
    o['regulation_number'] = of.get('regulation_number') or ''
    rows.append(o)
with gzip.open(os.path.join(out, 'k510.json.gz'), 'wt') as f:
    json.dump(rows, f)
C = json.load(open(os.path.join(raw, 'device-classification-0001-of-0001.json')))['results']
ckeep = ['product_code','device_name','device_class','regulation_number','medical_specialty',
         'medical_specialty_description','definition','implant_flag','life_sustain_support_flag','submission_type_id','third_party_flag']
cls = [{k: r.get(k, '') for k in ckeep} for r in C]
with gzip.open(os.path.join(out, 'classification.json.gz'), 'wt') as f:
    json.dump(cls, f)
print(len(rows), len(cls))
