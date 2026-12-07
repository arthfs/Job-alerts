import logging
import os
import re
import smtplib
import ssl
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from email.message import EmailMessage
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from bs4 import BeautifulSoup
from dotenv import load_dotenv
from google.genai.errors import APIError
from httpx import HTTPError
from selenium import webdriver
from selenium.common.exceptions import TimeoutException, WebDriverException
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from sqlalchemy import select
from sqlalchemy.orm import Session

from database import JobAlert, Jobs, create_database
from gemini import JobMatcher


SOURCE_URL = "https://raw.githubusercontent.com/SimplifyJobs/New-Grad-Positions/dev/README.md"
INTERNATIONAL_SOURCE_URL = "https://raw.githubusercontent.com/speedyapply/2027-SWE-College-Jobs/main/NEW_GRAD_INTL.md"
MIN_DESCRIPTION_LENGTH = 200
JOB_CONTENT = re.compile(
    r"\b(responsibilities|qualifications|requirements|job description|"
    r"about the role|what you.ll do|what you will do|experience)\b",
    re.IGNORECASE,
)
LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class Listing:
    company: str
    role: str
    url: str


def parse_listings(readme: str) -> list[Listing]:
    heading = re.search(r"^## .*\bSoftware Engineering New Grad Roles\b.*$", readme, re.MULTILINE)
    if heading is None:
        raise ValueError("Software Engineering section not found in source README")
    next_heading = re.search(r"^## ", readme[heading.end():], re.MULTILINE)
    section_end = heading.end() + next_heading.start() if next_heading else len(readme)
    table = BeautifulSoup(readme[heading.end():section_end], "html.parser").find("table")
    if table is None:
        raise ValueError("Software Engineering table not found in source README")

    listings = []
    seen = set()
    company = None
    excluded_company = False
    rows = table.select("tbody tr")
    if not rows:
        raise ValueError("Software Engineering table contains no rows")
    for row in rows:
        cells = row.find_all("td", recursive=False)
        if len(cells) != 5:
            raise ValueError("Unexpected Software Engineering table row format")
        company_text = cells[0].get_text(" ", strip=True)
        if company_text != "\u21b3":
            company = company_text.replace("\U0001f525", "").strip()
            excluded_company = "\U0001f525" in company_text
        elif company is None:
            raise ValueError("Company continuation row has no preceding company")

        role = cells[1].get_text(" ", strip=True)
        if (
            cells[4].get_text(" ", strip=True) != "0d"
            or excluded_company
            or re.search(r"\bquant(?:itative)?\b", role, re.IGNORECASE)
            or "\U0001f512" in cells[3].get_text()
        ):
            continue
        apply_image = cells[3].find("img", alt="Apply")
        link = apply_image.find_parent("a", href=True) if apply_image else None
        if link is None:
            raise ValueError(f"Open listing has no application link: {company} - {role}")
        url = link["href"]
        if urlparse(url).scheme not in ("http", "https") or not urlparse(url).hostname:
            raise ValueError(f"Invalid application URL for {company} - {role}")
        if url not in seen:
            listings.append(Listing(company, role, url))
            seen.add(url)
    return listings


def fetch_listings() -> list[Listing]:
    request = Request(SOURCE_URL, headers={"User-Agent": "job-alerts/1.0"})
    with urlopen(request, timeout=30) as response:
        return parse_listings(response.read().decode("utf-8"))


def parse_international_listings(readme: str) -> list[Listing]:
    match = re.search(r"<!-- TABLE_START -->(.*?)<!-- TABLE_END -->", readme, re.DOTALL)
    if match is None:
        raise ValueError("International Other table not found")
    lines = [line.strip() for line in match.group(1).splitlines() if line.strip()]
    if len(lines) < 2 or not re.fullmatch(
        r"\|\s*Company\s*\|\s*Position\s*\|\s*Location\s*\|\s*Posting\s*\|\s*Age\s*\|",
        lines[0],
    ) or not re.fullmatch(r"\|\s*:?-+:?\s*\|\s*:?-+:?\s*\|\s*:?-+:?\s*\|\s*:?-+:?\s*\|\s*:?-+:?\s*\|", lines[1]):
        raise ValueError("Unexpected international Other table header")

    listings = []
    seen = set()
    for line in lines[2:]:
        cells = re.split(r"(?<!\\)\|", line)
        if len(cells) != 7 or cells[0].strip() or cells[-1].strip():
            raise ValueError("Unexpected international Other table row format")
        company, role, _, posting, age = (
            BeautifulSoup(cell.replace(r"\|", "|"), "html.parser")
            for cell in cells[1:-1]
        )
        company = company.get_text(" ", strip=True)
        role = role.get_text(" ", strip=True)
        if (
            age.get_text(" ", strip=True) != "0d"
            or re.search(r"\bquant(?:itative)?\b", role, re.IGNORECASE)
            or "\U0001f512" in posting.get_text()
        ):
            continue
        image = posting.find("img", alt="Apply")
        link = image.find_parent("a", href=True) if image else None
        if not company or not role or link is None:
            raise ValueError("International listing is missing company, role, or application link")
        url = link["href"]
        if urlparse(url).scheme not in ("http", "https") or not urlparse(url).hostname:
            raise ValueError(f"Invalid application URL for {company} - {role}")
        if url not in seen:
            listings.append(Listing(company, role, url))
            seen.add(url)
    return listings


def fetch_international_listings() -> list[Listing]:
    request = Request(INTERNATIONAL_SOURCE_URL, headers={"User-Agent": "job-alerts/1.0"})
    with urlopen(request, timeout=30) as response:
        return parse_international_listings(response.read().decode("utf-8"))


def fetch_description(driver, url: str) -> str:
    driver.set_page_load_timeout(30)
    driver.get(url)
    last_text = ""
    stable_since = 0.0

    def ready(browser):
        nonlocal last_text, stable_since
        text = browser.find_element(By.TAG_NAME, "body").text.strip()
        if any(phrase in text.lower() for phrase in ("access denied", "verify you are human")):
            raise ValueError("Job page appears to be blocked")
        if text != last_text:
            last_text = text
            stable_since = time.monotonic()
        if (
            browser.execute_script("return document.readyState") == "complete"
            and len(text) >= MIN_DESCRIPTION_LENGTH
            and JOB_CONTENT.search(text)
            and time.monotonic() - stable_since >= 2
        ):
            return text
        return False

    return WebDriverWait(driver, 30).until(ready)


def send_digest(alerts: list[JobAlert]) -> None:
    required = ("SMTP_HOST", "SMTP_USERNAME", "SMTP_PASSWORD", "EMAIL_FROM", "EMAIL_TO")
    missing = [name for name in required if not os.environ.get(name)]
    if missing:
        raise ValueError(f"Missing email configuration: {', '.join(missing)}")
    message = EmailMessage()
    message["Subject"] = f"Job alerts: {len(alerts)} new matches"
    message["From"] = os.environ["EMAIL_FROM"]
    message["To"] = os.environ["EMAIL_TO"]
    message.set_content("\n\n".join(f"{a.company} - {a.role}\n{a.url}" for a in alerts))
    with smtplib.SMTP(os.environ["SMTP_HOST"], int(os.environ.get("SMTP_PORT", "587")), timeout=30) as smtp:
        smtp.ehlo()
        smtp.starttls(context=ssl.create_default_context())
        smtp.ehlo()
        smtp.login(os.environ["SMTP_USERNAME"], os.environ["SMTP_PASSWORD"])
        smtp.send_message(message)


def run() -> int:
    load_dotenv()
    engine = create_database()
    failed = False
    listings = []
    seen = set()
    for source, fetch in (("SimplifyJobs", fetch_listings), ("international", fetch_international_listings)):
        try:
            source_listings = fetch()
            LOGGER.info("Found %d eligible %s listings", len(source_listings), source)
            for listing in source_listings:
                if listing.url not in seen:
                    listings.append(listing)
                    seen.add(listing.url)
        except (OSError, ValueError) as exc:
            LOGGER.error("Could not fetch %s job listings: %s", source, exc)
            failed = True
    matcher = None
    driver = None
    try:
        with Session(engine) as session:
            for listing in listings:
                if session.get(JobAlert, listing.url) is not None:
                    continue
                try:
                    job = session.get(Jobs, listing.url)
                    if job is None or len(job.description.strip()) < MIN_DESCRIPTION_LENGTH:
                        if driver is None:
                            options = webdriver.FirefoxOptions()
                            options.add_argument("-headless")
                            driver = webdriver.Firefox(options=options)
                        description = fetch_description(driver, listing.url)
                        if job is None:
                            job = Jobs(url=listing.url, description=description)
                            session.add(job)
                        else:
                            job.description = description
                        session.commit()
                    if matcher is None:
                        matcher = JobMatcher(os.environ.get("RESUME_PATH", "neww_grad.pdf"))
                    if matcher.is_a_match(job.description):
                        session.add(JobAlert(url=listing.url, company=listing.company, role=listing.role))
                        session.commit()
                except (APIError, HTTPError, OSError, ValueError, WebDriverException) as exc:
                    session.rollback()
                    LOGGER.error("Could not process %s: %s", listing.url, exc)
                    failed = True

            pending = list(session.scalars(select(JobAlert).where(JobAlert.sent_at.is_(None))))
            if pending:
                try:
                    send_digest(pending)
                except (OSError, smtplib.SMTPException, ValueError) as exc:
                    LOGGER.error("Could not send job alert email: %s", exc)
                    failed = True
                else:
                    sent_at = datetime.now(timezone.utc)
                    for alert in pending:
                        alert.sent_at = sent_at
                    session.commit()
                    LOGGER.info("Sent %d job matches", len(pending))
            else:
                LOGGER.info("No unsent matches")
    finally:
        if driver is not None:
            driver.quit()
        engine.dispose()
    return 1 if failed else 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    try:
        raise SystemExit(run())
    except (OSError, ValueError, TimeoutException) as exc:
        LOGGER.error("%s", exc)
        raise SystemExit(1)
