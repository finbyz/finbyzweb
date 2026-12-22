# Copyright (c) 2026, Finbyz Tech Pvt Ltd and contributors
# For license information, please see license.txt

import json
import re
import unicodedata

import frappe
import requests
from frappe.model.document import Document


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

SITE_URL = "https://finbyz.tech"

# A page with a YouTube video (youtube_link) gets a VideoObject schema row, written
# from facts fetched from YouTube (sync_video_schema / generate_video_schema).
VIDEO_SCHEMA_TYPE = "VideoObject"
YOUTUBE_ID_RE = re.compile(
    r"(?:youtube(?:-nocookie)?\.com/(?:watch\?(?:[^#]*&)?v=|embed/|shorts/|live/|v/)|youtu\.be/)([A-Za-z0-9_-]{11})"
)


# ---------------------------------------------------------------------------
# Utility helpers
# ---------------------------------------------------------------------------


def slugify(title: str) -> str:
    """Convert a title string into a URL-safe slug (no leading slash)."""
    title = (
        unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode("ascii")
    )
    title = title.lower()
    title = re.sub(r"[^a-z0-9]+", "-", title)
    return title.strip("-")


def _page_url(route: str) -> str:
    """Return the full page URL for a given route."""
    return SITE_URL + (route or "")


def _youtube_id(url):
    """Return the 11-character YouTube video id in url, or None (also None for /files/*.mp4)."""
    match = YOUTUBE_ID_RE.search(url or "")
    return match.group(1) if match else None


def _youtube_facts(video_id: str) -> dict:
    """
    Facts Google needs for a VideoObject, taken from YouTube itself so nothing is invented:
    title, upload date, duration and thumbnails from the YouTube Data API (key in ai_crm's
    YouTube Settings), with oEmbed as a fallback for the title.
    """
    facts = {
        "video_id": video_id,
        "embedUrl": f"https://www.youtube.com/embed/{video_id}",
        "contentUrl": f"https://www.youtube.com/watch?v={video_id}",
        "thumbnailUrl": [f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"],
    }
    api_key = None
    try:
        if frappe.db.exists("DocType", "YouTube Settings"):
            api_key = frappe.get_single("YouTube Settings").get_password(
                "api_key", raise_exception=False
            )
    except Exception:
        api_key = None

    if api_key:
        try:
            response = requests.get(
                "https://www.googleapis.com/youtube/v3/videos",
                params={"part": "snippet,contentDetails", "id": video_id, "key": api_key},
                timeout=20,
            )
            items = (response.json().get("items") or []) if response.ok else []
            if items:
                snippet = items[0].get("snippet") or {}
                details = items[0].get("contentDetails") or {}
                facts["name"] = snippet.get("title")
                facts["youtube_description"] = (snippet.get("description") or "")[:1000]
                facts["channel"] = snippet.get("channelTitle")
                if snippet.get("publishedAt"):
                    facts["uploadDate"] = snippet["publishedAt"]
                if details.get("duration") and details["duration"] not in ("P0D", "PT0S"):
                    facts["duration"] = details["duration"]
                thumbs = snippet.get("thumbnails") or {}
                urls = [thumbs[k]["url"] for k in ("maxres", "standard", "high") if thumbs.get(k, {}).get("url")]
                if urls:
                    facts["thumbnailUrl"] = urls
        except Exception:
            frappe.log_error(frappe.get_traceback(), f"YouTube facts failed for {video_id}")

    if not facts.get("name"):
        try:
            response = requests.get(
                "https://www.youtube.com/oembed",
                params={"url": facts["contentUrl"], "format": "json"},
                timeout=20,
            )
            if response.ok:
                facts["name"] = response.json().get("title")
        except Exception:
            pass
    return facts


def _video_schema_json(doc):
    """The page's VideoObject JSON-LD, built from YouTube's own facts, so nothing is invented.
    Returns None when YouTube gives no title or no upload date (Google needs both)."""
    video_id = _youtube_id(doc.youtube_link)
    if not video_id:
        return None
    facts = _youtube_facts(video_id)
    if not facts.get("name") or not facts.get("uploadDate"):
        frappe.log_error(
            f"YouTube gave no title or upload date for NextJS Page {doc.name} ({doc.youtube_link})",
            "VideoObject schema not generated",
        )
        return None
    page_url = _page_url(doc.route)
    data = {
        "@context": "https://schema.org",
        "@type": VIDEO_SCHEMA_TYPE,
        "@id": page_url + "#video",
        "name": facts["name"],
        "description": doc.meta_description or facts.get("youtube_description") or doc.title,
    }
    for key in ("thumbnailUrl", "uploadDate", "duration", "embedUrl", "contentUrl"):
        if facts.get(key):
            data[key] = facts[key]
    data["publisher"] = {"@type": "Organization", "@id": SITE_URL + "/#organization"}
    data["mainEntityOfPage"] = {"@type": "WebPage", "@id": page_url + "#webpage"}
    data["inLanguage"] = "en"
    return json.dumps(data, indent=2)


# ---------------------------------------------------------------------------
# Document class
# ---------------------------------------------------------------------------


class NextJSPage(Document):

    # ------------------------------------------------------------------
    # Lifecycle hooks
    # ------------------------------------------------------------------
    def on_trash(self):
        if self.source_code_snippet:
            frappe.db.set_value("Code Snippet", self.source_code_snippet, "is_nextjs_page_generated", 0 )
            frappe.db.set_value("Code Snippet", self.source_code_snippet, "nextjs_page", None )
            self.source_code_snippet = None
        
    def autoname(self):
        """Derive document name and auto-populate route fields from title."""
        if not self.name and self.title:
            self.name = frappe.scrub(self.title).replace("_", "-")
        if not self.name:
            self.name = frappe.generate_hash(length=8)

        if self.title and not self.route:
            self.route = "/" + slugify(self.title)

        if self.title and not self.actual_route:
            self.actual_route = "/" + slugify(self.title)

    def validate(self):
        # Ensure routes always start with /
        for field in ("route", "actual_route"):
            value = self.get(field)
            if value and not value.startswith("/"):
                self.set(field, "/" + value)

        if self.is_published and not self.published_on:
            self.published_on = frappe.utils.today()

        self.sync_faq_schema()
        self.sync_breadcrumb_schema()
        self.sync_video_schema()

    def on_update(self):
        # A new or changed YouTube video leaves an empty VideoObject row: fill it
        # from YouTube in the background (too slow for the save request).
        row = self._find_schema(VIDEO_SCHEMA_TYPE)
        if row and not row.schema_json and _youtube_id(self.youtube_link):
            frappe.enqueue(
                "finbyzweb.nextjs_web.doctype.nextjs_page.nextjs_page.generate_video_schema",
                queue="default",
                timeout=600,
                enqueue_after_commit=True,
                job_id=f"nextjs-video-schema-{self.name}",
                deduplicate=True,
                doc_name=self.name,
            )

    def after_insert(self):
        if self.source_code_snippet:
            frappe.db.set_value(
                "Code Snippet",
                self.source_code_snippet,
                {"is_nextjs_page_generated": 1, "nextjs_page": self.name},
            )

    # ------------------------------------------------------------------
    # Schema synchronisation
    # ------------------------------------------------------------------

    def sync_faq_schema(self):
        """Keep the FAQPage JSON-LD schema in sync with the faqs child table."""
        existing = self._find_schema("FAQPage")

        faq_items = [
            {
                "@type": "Question",
                "name": faq.question,
                "acceptedAnswer": {"@type": "Answer", "text": faq.answer},
            }
            for faq in (self.faqs or [])
            if faq.question and faq.answer
        ]

        if not faq_items:
            if existing:
                self.remove(existing)
            return

        page_url = _page_url(self.route)
        schema = {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "@id": page_url + "#faq",
            "mainEntityOfPage": page_url,
            "publisher": {
                "@type": "Organization",
                "@id": SITE_URL + "/#organization",
                "name": "FinByz Tech Pvt Ltd",
                "logo": SITE_URL + "/files/FinbyzLogo.png",
            },
            "mainEntity": faq_items,
        }
        self._upsert_schema("FAQPage", schema, existing)

    def sync_video_schema(self):
        """
        Keep a VideoObject schema row while the page has a YouTube video (youtube_link).
        The row is added empty (on_update has it filled from YouTube); a changed video empties it so it is
        regenerated; removing the video removes the row. Self-hosted /files/*.mp4 links are ignored.
        """
        if not frappe.db.exists("NextJS Schema Type", VIDEO_SCHEMA_TYPE):
            return
        video_id = _youtube_id(self.youtube_link)
        existing = self._find_schema(VIDEO_SCHEMA_TYPE)
        if not video_id:
            before = self.get_doc_before_save()
            if existing and before and _youtube_id(before.youtube_link):
                self.remove(existing)
            return
        if not existing:
            self.append("nextjs_page_schema", {"schema_type": VIDEO_SCHEMA_TYPE})
        elif existing.schema_json and video_id not in str(existing.schema_json):
            existing.schema_json = None

    def sync_breadcrumb_schema(self):
        """Auto-generate a BreadcrumbList JSON-LD schema from the page route."""
        if not self.route:
            return

        items = self._build_breadcrumb_items()
        if not items:
            return

        page_url = _page_url(self.route)
        schema = {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "@id": page_url + "#breadcrumb",
            "itemListElement": items,
        }
        self._upsert_schema(
            "BreadcrumbList", schema, self._find_schema("BreadcrumbList")
        )

    def _find_schema(self, schema_type: str):
        """Return the first schema row matching schema_type, or None."""
        return next(
            (
                s
                for s in (self.get("nextjs_page_schema") or [])
                if s.schema_type == schema_type
            ),
            None,
        )

    def _upsert_schema(self, schema_type: str, schema_dict: dict, existing=None):
        """Insert or update a schema row with the serialised schema_dict."""
        serialised = json.dumps(schema_dict, indent=2)
        if existing:
            existing.schema_json = serialised
        else:
            self.append(
                "nextjs_page_schema",
                {
                    "schema_type": schema_type,
                    "schema_json": serialised,
                },
            )

    def _build_breadcrumb_items(self) -> list:
        """Parse self.route into an ordered list of ListItem breadcrumb dicts."""
        if not self.route or self.route == "/":
            return []

        items = [{"@type": "ListItem", "position": 1, "name": "Home", "item": SITE_URL}]
        current_path = ""

        for position, segment in enumerate(
            (s for s in self.route.split("/") if s), start=2
        ):
            current_path += f"/{segment}"
            items.append(
                {
                    "@type": "ListItem",
                    "position": position,
                    "name": segment.replace("-", " ").replace("_", " ").title(),
                    "item": SITE_URL.rstrip("/") + current_path,
                }
            )

        return items


# ---------------------------------------------------------------------------
# Background job
# ---------------------------------------------------------------------------


def generate_video_schema(doc_name):
    """Background job (queued by NextJSPage.on_update): fill an empty VideoObject row from YouTube."""
    doc = frappe.get_doc("NextJS Page", doc_name)
    row = doc._find_schema(VIDEO_SCHEMA_TYPE)
    if not row or row.schema_json:
        return
    video_json = _video_schema_json(doc)
    if not video_json:
        return
    doc.reload()  # the page may have been edited meanwhile
    row = doc._find_schema(VIDEO_SCHEMA_TYPE)
    video_id = _youtube_id(doc.youtube_link)
    if not row or row.schema_json or not video_id or video_id not in video_json:
        return
    row.schema_json = video_json
    # only this row changes: old dead related-page links (Link fields) must not block the save
    doc.flags.ignore_links = True
    doc.save(ignore_permissions=True)
