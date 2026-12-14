import re
import socket
from datetime import datetime, timezone
from typing import Any, Dict, List
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
EXTRACT_EMAILS_REGEX = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")

CATEGORY_PRIORITY = [
    ("careers", ["career", "careers", "job", "jobs"]),
    ("recruitment", ["recruit", "recruiting", "recruitment"]),
    ("hr", ["hr", "humanresources", "people", "peopleops"]),
    ("talent_acquisition", ["talent", "ta@", "staffing"]),
    ("hiring_department", ["hiring", "engineering", "tech"]),
    ("official_contact", ["contact", "info", "hello", "team", "support"]),
]


def validate_email_syntax(email: str) -> bool:
    return bool(EMAIL_REGEX.match((email or "").strip()))


def normalize_domain(website_or_domain: str) -> str:
    raw = (website_or_domain or "").strip()
    if not raw:
        return ""
    if "://" not in raw:
        raw = "https://" + raw
    parsed = urlparse(raw)
    host = (parsed.netloc or parsed.path).lower().strip("/")
    if host.startswith("www."):
        host = host[4:]
    return host


def categorize_email_address(email: str) -> str:
    local = (email.split("@")[0] if "@" in email else email).lower()
    for cat, keys in CATEGORY_PRIORITY:
        if any(k in local for k in keys):
            return cat
    return "official_contact"


def check_domain_resolves(domain: str) -> bool:
    if not domain:
        return False
    try:
        socket.getaddrinfo(domain, None)
        return True
    except Exception:
        return False


def verify_email_status(email: str, publicly_listed: bool = False) -> str:
    """
    Honest verification status:
    - Publicly Listed (discovered on official public page with valid syntax)
    - Domain Valid (syntax valid & domain resolves in DNS)
    - Syntax Valid (syntax valid, domain unverified/offline)
    - Unverified
    Never claims deliverability merely from syntax!
    """
    if not validate_email_syntax(email):
        return "Unverified"
    if publicly_listed:
        return "Publicly Listed"
    domain = email.split("@")[1]
    if check_domain_resolves(domain):
        return "Domain Valid"
    return "Syntax Valid"


def _scrape_public_pages(base_url: str, target_domain: str) -> List[Dict[str, Any]]:
    discovered: Dict[str, Dict[str, Any]] = {}
    paths = ["", "/careers", "/jobs", "/contact", "/about", "/company/careers"]
    now_iso = datetime.now(timezone.utc).isoformat()

    try:
        with httpx.Client(
            timeout=6.0,
            headers={"User-Agent": "AIResumeStudio-OutreachFinder/1.0"},
            follow_redirects=True,
        ) as client:
            for p in paths:
                url = urljoin(base_url, p)
                try:
                    resp = client.get(url)
                    if resp.status_code >= 400:
                        continue
                    text = resp.text
                    soup = BeautifulSoup(text, "html.parser")
                    mailto_emails = [
                        a.get("href", "").replace("mailto:", "").split("?")[0].strip()
                        for a in soup.select("a[href^='mailto:']")
                    ]
                    page_emails = EXTRACT_EMAILS_REGEX.findall(soup.get_text(" ")) + mailto_emails
                    for em in page_emails:
                        em_clean = em.strip().lower()
                        if not validate_email_syntax(em_clean):
                            continue
                        if any(skip in em_clean for skip in ["example.com", "sentry.io", "wixpress", ".png", ".jpg"]):
                            continue
                        if target_domain and target_domain not in em_clean and not em_clean.endswith(target_domain):
                            # Still accept only if clearly from official page
                            pass
                        if em_clean not in discovered:
                            discovered[em_clean] = {
                                "email": em_clean,
                                "source_url": str(resp.url),
                                "category": categorize_email_address(em_clean),
                                "discovered_at": now_iso,
                                "verification_status": "Publicly Listed",
                            }
                except Exception:
                    continue
    except Exception:
        pass

    priority_order = {cat: idx for idx, (cat, _) in enumerate(CATEGORY_PRIORITY)}
    return sorted(discovered.values(), key=lambda x: priority_order.get(x["category"], 99))


def discover_company_contacts(
    company_name: str,
    website_or_domain: str = "",
    country: str = "",
    department: str = "",
    use_web_search: bool = False,
) -> Dict[str, Any]:
    """
    Discover publicly listed company recruitment contacts without ever inventing email addresses.
    """
    domain = normalize_domain(website_or_domain)
    base_url = ""
    if website_or_domain.strip():
        base_url = website_or_domain.strip()
        if "://" not in base_url:
            base_url = "https://" + base_url

    contacts: List[Dict[str, Any]] = []
    search_sources: List[str] = []
    note = ""

    if use_web_search and base_url:
        contacts = _scrape_public_pages(base_url, domain)
        search_sources.append(base_url)
        if not contacts:
            note = (
                f"No publicly listed email addresses were found on {base_url}. "
                "We never fabricate or guess email addresses — please enter a known contact email manually or check the company's careers portal."
            )
    elif not use_web_search:
        note = (
            "Web lookup is disabled (offline mode). No emails were fabricated. "
            "Enable web search to scan official public careers/contact pages, or enter a known contact email manually."
        )
    else:
        note = "Provide a company website/domain to scan public careers and contact pages, or enter a known contact email manually."

    return {
        "company_name": company_name.strip(),
        "domain": domain,
        "website": base_url,
        "country": country.strip(),
        "department": department.strip(),
        "contacts": contacts,
        "search_sources": search_sources,
        "note": note,
    }
