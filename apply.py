import argparse
import json
import os
import re
import socket
import sys
from pathlib import Path
from urllib.parse import urlparse

from selenium import webdriver
from selenium.common.exceptions import WebDriverException
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import Select


PROFILE_FIELDS = {
    "first_name",
    "last_name",
    "email",
    "phone",
    "street_address",
    "city",
    "state",
    "postal_code",
    "country",
    "linkedin_url",
    "github_url",
    "website_url",
}


def supported_platform(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Provide an HTTP(S) job application URL without embedded credentials")
    host = parsed.hostname.lower()
    if host == "greenhouse.io" or host.endswith(".greenhouse.io"):
        return "Greenhouse"
    if host == "myworkdayjobs.com" or host.endswith(".myworkdayjobs.com"):
        return "Workday"
    raise ValueError("Only Greenhouse and Workday application URLs are supported")


def load_profile(path: Path) -> dict[str, str]:
    if not path.is_file():
        raise ValueError(
            f"Application profile not found: {path}. Copy candidate_profile.example.json "
            "to candidate_profile.json and fill in the details you want reused."
        )
    try:
        profile = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Could not read application profile: {path}") from exc
    if not isinstance(profile, dict):
        raise ValueError("Application profile must be a JSON object")
    unknown = set(profile) - PROFILE_FIELDS
    if unknown:
        raise ValueError(f"Unsupported application profile fields: {', '.join(sorted(unknown))}")
    if any(not isinstance(value, str) for value in profile.values()):
        raise ValueError("Application profile values must all be strings")
    return {key: value.strip() for key, value in profile.items() if value.strip()}


def profile_field_for_label(label: str, profile: dict[str, str]) -> tuple[str, str] | None:
    normalized = re.sub(r"[^a-z0-9]+", " ", label.lower()).strip()
    words = set(normalized.split())

    if "full name" in normalized or normalized == "name":
        first = profile.get("first_name", "")
        last = profile.get("last_name", "")
        if first and last:
            return "full_name", f"{first} {last}"
    elif ("first" in words and "name" in words) or ("given" in words and "name" in words):
        key = "first_name"
    elif ("last" in words and "name" in words) or "surname" in words or "family name" in normalized:
        key = "last_name"
    elif "email" in words:
        key = "email"
    elif "phone" in words or "mobile" in words:
        key = "phone"
    elif ("address" in words or "street" in words) and "2" not in words and "line 2" not in normalized:
        key = "street_address"
    elif (
        ("city" in words and any(term in words for term in ("state", "province", "region")))
        or ("postal" in words and "country" in words)
    ):
        return None
    elif "city" in words or "town" in words:
        key = "city"
    elif "state" in words or "province" in words or "region" in words:
        key = "state"
    elif "postal" in words or "zip" in words:
        key = "postal_code"
    elif "country" in words:
        key = "country"
    elif "linkedin" in words:
        key = "linkedin_url"
    elif "github" in words:
        key = "github_url"
    elif any(term in words for term in ("website", "portfolio")) or "personal site" in normalized:
        key = "website_url"
    else:
        return None

    value = profile.get(key)
    return (key, value) if value else None


def field_label(driver, element) -> str:
    details = driver.execute_script(
        """
        const element = arguments[0];
        const labels = element.labels ? Array.from(element.labels).map(label => label.innerText || label.textContent) : [];
        const parentLabel = element.closest('label');
        const visible = [
          ...labels,
          parentLabel ? parentLabel.innerText || parentLabel.textContent : '',
          element.getAttribute('aria-label') || '',
          element.getAttribute('placeholder') || ''
        ].filter(value => value.trim());
        return visible.length ? visible.join(' ') : [
          element.getAttribute('name') || '',
          element.getAttribute('id') || ''
        ].join(' ');
        """,
        element,
    )
    return details or ""


def fill_application_fields(driver, profile: dict[str, str]) -> list[str]:
    if driver.find_elements(By.CSS_SELECTOR, 'input[type="password"]'):
        raise ValueError("A sign-in form is still open; sign in and open the application form first")

    filled = []
    for element in driver.find_elements(By.CSS_SELECTOR, "input, select"):
        if not element.is_displayed() or not element.is_enabled():
            continue
        tag = element.tag_name.lower()
        input_type = (element.get_attribute("type") or "text").lower()
        if tag == "input" and input_type not in ("text", "email", "tel", "url", "search"):
            continue
        if tag == "input" and element.get_attribute("readonly"):
            continue
        if tag == "input" and element.get_attribute("value"):
            continue
        if tag == "select":
            selected = Select(element).first_selected_option
            selected_text = selected.text.strip().casefold()
            if selected_text not in ("", "select", "select one", "choose", "choose one"):
                continue

        match = profile_field_for_label(field_label(driver, element), profile)
        if match is None:
            continue
        key, value = match
        if tag == "select":
            options = Select(element).options
            option = next(
                (option for option in options if option.text.strip().casefold() == value.casefold()),
                None,
            )
            if option is None:
                continue
            Select(element).select_by_visible_text(option.text)
        else:
            element.send_keys(value)
        filled.append(key)
    return filled


def available_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def run(url: str, profile_path: Path | None = None) -> None:
    platform = supported_platform(url)
    profile_path = profile_path or Path("candidate_profile.json")
    profile = load_profile(profile_path)
    browser_profile = Path(
        os.environ.get(
            "JOB_ALERTS_FIREFOX_PROFILE",
            str(Path.home() / ".job-alerts" / "firefox-profile"),
        )
    ).expanduser()
    browser_profile.mkdir(parents=True, exist_ok=True)

    options = webdriver.FirefoxOptions()
    options.add_argument("--profile")
    options.add_argument(str(browser_profile.resolve()))
    options.add_argument("--marionette-port")
    options.add_argument(str(available_port()))
    driver = webdriver.Firefox(options=options)
    try:
        driver.get(url)
        if supported_platform(driver.current_url) != platform:
            raise ValueError(f"The job URL redirected away from the {platform} site")
        print(
            f"{platform} opened. Sign in if needed and navigate to the application form. "
            "Press Enter here when it is ready; the app will fill recognized blank fields only."
        )
        input()
        if supported_platform(driver.current_url) != platform:
            raise ValueError(f"The browser navigated away from the {platform} site")
        filled = fill_application_fields(driver, profile)
        print(f"Prepared {len(filled)} field(s): {', '.join(filled) if filled else 'none recognized'}")
        print("Review the form and submit it yourself if everything is correct.")
        input("Press Enter here when you are done reviewing to close Firefox. ")
    finally:
        driver.quit()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Prepare a Workday or Greenhouse application for your review."
    )
    parser.add_argument("url", help="Workday or Greenhouse application URL")
    parser.add_argument(
        "--profile",
        type=Path,
        default=Path("candidate_profile.json"),
        help="Path to the local application profile (default: candidate_profile.json)",
    )
    args = parser.parse_args(argv)
    try:
        run(args.url, args.profile)
    except (OSError, ValueError, WebDriverException) as exc:
        print(f"Could not prepare application: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
