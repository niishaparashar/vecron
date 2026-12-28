"""
Fetch jobs, normalize them, and push them to VECRON.
Runs on a schedule via GitHub Actions.
"""
import os
import time
from datetime import datetime, timezone
from urllib.parse import urlparse

import requests

REMOTIVE_URL = "https://remotive.com/api/remote-jobs?limit=100"
JOBICY_URL = "https://jobicy.com/api/v2/remote-jobs"
HIMALAYAS_URL = "https://himalayas.app/jobs/api?limit=100"
ARBEITNOW_URL = "https://arbeitnow.com/api/job-board-api"
VECRON_URL = "https://vecron.onrender.com/admin/opportunities/ingest"
INGESTION_KEY = os.environ["VECRON_INGESTION_KEY"]  # set as a GitHub Actions secret
PUSH_TIMEOUT_SECONDS = 120
MAX_PUSH_ATTEMPTS = 3
PUSH_BATCH_SIZE = 50
RETRYABLE_STATUS = {502, 503, 504}


def as_text(value, fallback="Unknown"):
    if isinstance(value, list):
        value = ", ".join(as_text(item, "") for item in value)
    text = (str(value) if value is not None else "").strip()
    return text or fallback


def map_employment_type(value):
    source = as_text(value, "").lower()
    if "intern" in source:
        return "Internship"
    if "part" in source:
        return "Part-time"
    return "Full-time"


def map_experience(text):
    source = as_text(text, "").lower()
    if any(k in source for k in ("senior", "lead", "5+", "6+")):
        return "Mid"
    if any(k in source for k in ("junior", "1+", "2+")):
        return "Junior"
    if any(k in source for k in ("intern", "entry", "fresher")):
        return "Fresher"
    return "Junior"


def map_department(title):
    source = as_text(title, "").lower()
    if any(k in source for k in ("data", "ml", "ai")):
        return "Data"
    if any(k in source for k in ("devops", "site reliability", "sre")):
        return "Operations"
    if any(k in source for k in ("analyst", "product")):
        return "Product"
    return "Engineering"


def map_category(title, department):
    source = as_text(title, "").lower()
    if department == "Data":
        return "Analytics & AI"
    if department == "Operations":
        return "Infrastructure"
    if "analyst" in source or "product" in source:
        return "Business & Strategy"
    return "Software Engineering"


def map_workplace_type(candidate):
    source = as_text(candidate, "").lower()
    if "hybrid" in source:
        return "Hybrid"
    if "remote" in source:
        return "Remote"
    return "On-site"


def to_iso_date(value):
    if not value:
        return datetime.now(timezone.utc).date().isoformat()
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value, tz=timezone.utc).date().isoformat()
    for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(value[:19], fmt).date().isoformat()
        except (ValueError, TypeError):
            continue
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).date().isoformat()
    except Exception:
        return datetime.now(timezone.utc).date().isoformat()


def career_page_url_from_apply_url(apply_url):
    if not apply_url:
        return ""
    try:
        parsed = urlparse(apply_url)
        if not parsed.scheme or not parsed.netloc:
            return ""
        return f"{parsed.scheme}://{parsed.netloc}/careers"
    except Exception:
        return ""


def extract_skills(job):
    for key in ("tags", "skills", "keywords", "jobIndustry", "categories"):
        candidate = job.get(key)
        if isinstance(candidate, list) and candidate:
            return ", ".join(as_text(x, "") for x in candidate if as_text(x, ""))
        if isinstance(candidate, str) and candidate.strip():
            return candidate.strip()
    return "Communication, Problem Solving"


def normalize(raw_jobs, source):
    opportunities = []
    for job in raw_jobs:
        title = as_text(job.get("title") or job.get("jobTitle"), "Software Engineer")
        company = as_text(
            job.get("company_name") or job.get("company") or job.get("companyName"),
            "Unknown Company",
        )
        employment_type = map_employment_type(
            job.get("job_type")
            or job.get("employment_type")
            or job.get("jobType")
            or job.get("type")
        )
        experience_level = map_experience(
            job.get("jobLevel")
            or job.get("seniority")
            or job.get("candidate_required_location")
            or title
        )
        department = map_department(title)
        category = map_category(title, department)
        location = as_text(
            job.get("candidate_required_location")
            or job.get("jobGeo")
            or job.get("location")
            or job.get("locationRestrictions"),
            "Remote",
        )
        workplace_type = map_workplace_type(location)
        description = as_text(
            job.get("description")
            or job.get("jobDescription")
            or job.get("job_description")
            or job.get("body")
            or "",
            "No detailed description provided.",
        )
        apply_url = as_text(
            job.get("url")
            or job.get("applicationLink")
            or job.get("apply_url")
            or job.get("apply_link")
            or job.get("absolute_url")
            or "",
            "",
        )

        opp = {
            "company_name": company,
            "title": title,
            "employment_type": employment_type,
            "experience_level": experience_level,
            "skills_required": extract_skills(job),
            "department": department,
            "category": category,
            "location": location,
            "workplace_type": workplace_type,
            "posted_on": to_iso_date(
                job.get("publication_date") or job.get("posted_on") or job.get("created_at")
            ),
            "career_page_url": career_page_url_from_apply_url(apply_url),
            "apply_url": apply_url,
            "job_description": description,
        }
        opportunities.append(opp)

    return [o for o in opportunities if o["company_name"] and o["title"] and o["location"] and o["posted_on"]]


def fetch_source(name, url):
    response = requests.get(url, timeout=30)
    response.raise_for_status()
    payload = response.json()
    if name == "arbeitnow":
        jobs = payload.get("data", [])
    else:
        jobs = payload.get("jobs") or payload.get("results") or []
    if not isinstance(jobs, list):
        raise ValueError(f"{name} returned an invalid jobs payload")
    print(f"{name}: fetched {len(jobs)} jobs")
    return jobs


def deduplicate(opportunities):
    unique = {}
    for opportunity in opportunities:
        url = opportunity["apply_url"].strip().lower()
        key = url or "|".join(
            [
                opportunity["company_name"].strip().lower(),
                opportunity["title"].strip().lower(),
                opportunity["location"].strip().lower(),
                opportunity["posted_on"],
            ]
        )
        unique[key] = opportunity
    return list(unique.values())


def main():
    sources = [
        ("remotive", REMOTIVE_URL),
        ("jobicy", JOBICY_URL),
        ("himalayas", HIMALAYAS_URL),
        ("arbeitnow", ARBEITNOW_URL),
    ]
    opportunities = []
    failures = []
    for name, url in sources:
        try:
            opportunities.extend(normalize(fetch_source(name, url), name))
        except (requests.RequestException, ValueError) as exc:
            failures.append(f"{name}: {exc}")
            print(f"WARNING: failed to fetch {name}: {exc}")

    opportunities = deduplicate(opportunities)
    print(f"Normalized and deduplicated {len(opportunities)} jobs")
    if failures:
        print("Source failures: " + "; ".join(failures))
    if not opportunities:
        raise RuntimeError("All job sources failed or returned no usable jobs")

    push_opportunities(opportunities)


def push_opportunities(opportunities, batch_size=PUSH_BATCH_SIZE):
    """Send small batches sequentially to bound request memory and database work."""
    total = len(opportunities)
    for offset in range(0, total, batch_size):
        batch = opportunities[offset:offset + batch_size]
        for attempt in range(1, MAX_PUSH_ATTEMPTS + 1):
            try:
                response = requests.post(
                    VECRON_URL,
                    json={"opportunities": batch},
                    headers={
                        "X-Ingestion-Key": INGESTION_KEY,
                        "Content-Type": "application/json",
                    },
                    timeout=PUSH_TIMEOUT_SECONDS,
                )
            except (requests.exceptions.Timeout, requests.exceptions.ConnectionError):
                if attempt == MAX_PUSH_ATTEMPTS:
                    raise
            else:
                if response.status_code not in RETRYABLE_STATUS or attempt == MAX_PUSH_ATTEMPTS:
                    if not 200 <= response.status_code < 300:
                        print(f"Batch {offset + 1}-{offset + len(batch)} failed: {response.status_code}")
                        response.raise_for_status()
                        raise RuntimeError("Unexpected ingestion response")
                    print(f"Batch {offset + 1}-{offset + len(batch)} of {total}: {response.status_code}")
                    break
            # Retry only transient failures; the backend updates matching existing jobs.
            time.sleep(attempt * 5)


if __name__ == "__main__":
    main()