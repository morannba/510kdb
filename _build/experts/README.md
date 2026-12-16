# Expert reviewers

One JSON file per reviewer: `_build/experts/<slug>.json` (slug = URL, e.g. `jane-doe` → /experts/jane-doe/).
Only `"status": "published"` is built and linked. `_example.json` is a template (draft, never built).

Fields: name, job_title, short_title (shown in the "Reviewed by" line, optional), org, org_url,
website, linkedin, same_as (extra profile URLs), photo (e.g. /experts/jane-doe/photo.jpg, square),
credentials (list), areas (list), bio (HTML), meta_description, updated (YYYY-MM-DD), status.

To credit a review, add to the article's `<!--meta -->` header:

    "reviewed_by": "jane-doe", "reviewed": "2026-12-20"

then run `python3 _build/build_blog.py`. Put the date of the actual review, and only credit guides the
expert really read. Ask the expert to link back to their /experts/ page from LinkedIn or their site.
