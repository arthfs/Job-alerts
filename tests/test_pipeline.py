import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from sqlalchemy import URL, create_engine, select
from sqlalchemy.orm import Session

import github
from database import Base, JobAlert, Jobs
from gemini import JobMatcher


def row(company, role, age="0d", url="https://jobs.example/job", application=None):
    if application is None:
        application = f'<a href="{url}"><img alt="Apply"></a>'
    return f"<tr><td>{company}</td><td>{role}</td><td>Remote</td><td>{application}</td><td>{age}</td></tr>"


def readme(rows):
    return "## Software Engineering New Grad Roles\n<table><tbody>" + rows + "</tbody></table>\n## Quantitative Finance\n"


def international_readme(rows):
    return (
        "### FAANG+\n| ignored |\n### Other\n<!-- TABLE_START -->\n"
        "| Company | Position | Location | Posting | Age |\n"
        "|---|---|---|---|---|\n" + rows + "\n<!-- TABLE_END -->"
    )


def international_row(company, role, age="0d", url="https://jobs.example/job", application=None):
    if application is None:
        application = f'<a href="{url}"><img alt="Apply"></a>'
    return f"| <strong>{company}</strong> | {role} | Canada | {application} | {age} |\n"


class ListingTests(unittest.TestCase):
    def test_filters_age_faang_continuations_quant_closed_and_duplicates(self):
        source = readme(
            row("Regular", "Software Engineer", url="https://jobs.example/one")
            + row("↳", "Backend Engineer", age="1d")
            + row("🔥 Big Tech", "Engineer")
            + row("↳", "Engineer", url="https://jobs.example/faang")
            + row("Other", "Quant Developer")
            + row("↳", "Engineer", application="🔒")
            + row("↳", "Engineer", url="https://jobs.example/one")
            + row("↳", "Engineer", url="https://jobs.example/two")
        )
        self.assertEqual(
            github.parse_listings(source),
            [
                github.Listing("Regular", "Software Engineer", "https://jobs.example/one"),
                github.Listing("Other", "Engineer", "https://jobs.example/two"),
            ],
        )

    def test_reports_changed_source_format(self):
        with self.assertRaisesRegex(ValueError, "section not found"):
            github.parse_listings("No jobs here")
        with self.assertRaisesRegex(ValueError, "no rows"):
            github.parse_listings(readme(""))
        with self.assertRaisesRegex(ValueError, "no application link"):
            github.parse_listings(readme(row("Company", "Engineer", application="unexpected")))

    def test_international_other_filters_age_quant_closed_and_duplicates(self):
        source = international_readme(
            international_row("Company", "Software Engineer", url="https://jobs.example/one")
            + international_row("Old", "Engineer", age="1d")
            + international_row("Quant", "Quantitative Developer")
            + international_row("Closed", "Engineer", application="🔒")
            + international_row("Duplicate", "Engineer", url="https://jobs.example/one")
            + international_row("Other", r"Software \| Backend", url="https://jobs.example/two")
        )
        self.assertEqual(
            github.parse_international_listings(source),
            [
                github.Listing("Company", "Software Engineer", "https://jobs.example/one"),
                github.Listing("Other", "Software | Backend", "https://jobs.example/two"),
            ],
        )

    def test_international_rejects_changed_format_and_bad_links(self):
        with self.assertRaisesRegex(ValueError, "table not found"):
            github.parse_international_listings("No jobs here")
        with self.assertRaisesRegex(ValueError, "table header"):
            github.parse_international_listings("<!-- TABLE_START -->\nwrong\n<!-- TABLE_END -->")
        with self.assertRaisesRegex(ValueError, "application link"):
            github.parse_international_listings(international_readme(
                international_row("Company", "Engineer", application="unexpected")
            ))
        with self.assertRaisesRegex(ValueError, "Invalid application URL"):
            github.parse_international_listings(international_readme(
                international_row("Company", "Engineer", url="javascript:alert(1)")
            ))
        self.assertEqual(github.parse_international_listings(international_readme("")), [])


class MatcherTests(unittest.TestCase):
    def test_candidate_context_comes_from_environment(self):
        client = MagicMock()
        with (
            patch.dict(os.environ, {"CANDIDATE_CONTEXT": "Example preferences"}, clear=True),
            patch("gemini.genai.Client", return_value=client),
            patch.object(JobMatcher, "_load_resume", return_value="Example resume"),
        ):
            matcher = JobMatcher()
        prompt = client.chats.create.return_value.send_message.call_args.args[0]
        self.assertIn("Example preferences", prompt)
        self.assertIn("Example resume", prompt)
        self.assertEqual(matcher.context, "Example preferences")

    def test_response_is_boolean_and_invalid_responses_fail(self):
        matcher = JobMatcher.__new__(JobMatcher)
        matcher.chat = MagicMock()
        for answer, expected in ((" TRUE \n", True), ("false", False)):
            matcher.chat.send_message.return_value = SimpleNamespace(text=answer)
            self.assertIs(matcher.is_a_match("description"), expected)
        matcher.chat.send_message.return_value = SimpleNamespace(text="maybe")
        with self.assertRaisesRegex(ValueError, "invalid match"):
            matcher.is_a_match("description")


class PageTests(unittest.TestCase):
    def test_waits_for_stable_job_text(self):
        driver = MagicMock()
        description = "Responsibilities: " + "Build software. " * 20
        driver.find_element.return_value.text = description
        driver.execute_script.return_value = "complete"

        def wait_until(callback):
            self.assertFalse(callback(driver))
            self.assertFalse(callback(driver))
            return callback(driver)

        with patch("github.WebDriverWait") as wait, patch("github.time.monotonic", side_effect=[0, 0, 1, 3]):
            wait.return_value.until.side_effect = wait_until
            self.assertEqual(github.fetch_description(driver, "https://jobs.example/one"), description.strip())

    def test_blocked_page_is_not_cached_as_a_description(self):
        driver = MagicMock()
        driver.find_element.return_value.text = "Access denied"
        with patch("github.WebDriverWait") as wait:
            wait.return_value.until.side_effect = lambda callback: callback(driver)
            with self.assertRaisesRegex(ValueError, "blocked"):
                github.fetch_description(driver, "https://jobs.example/one")


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.database_url = URL.create("sqlite", database=str(Path(self.temp.name) / "test.db"))
        engine = create_engine(self.database_url)
        Base.metadata.create_all(engine)
        engine.dispose()
        self.listing = github.Listing("Company", "Engineer", "https://jobs.example/one")
        self.description = "Real job description " * 20

    def run_pipeline(self, listings, sender, matcher=None, fetcher=None, international=None):
        matcher = matcher or MagicMock()
        fetcher = fetcher or MagicMock(return_value=self.description)
        driver = MagicMock()
        with (
            patch.dict(os.environ, {"DATABASE_URL": self.database_url.render_as_string()}, clear=True),
            patch("github.load_dotenv"),
            patch("github.fetch_listings", side_effect=listings if isinstance(listings, Exception) else None,
                  return_value=listings),
            patch("github.fetch_international_listings",
                  side_effect=international if isinstance(international, Exception) else None,
                  return_value=international if international is not None else []),
            patch("github.webdriver.Firefox", return_value=driver),
            patch("github.fetch_description", fetcher),
            patch("github.JobMatcher", return_value=matcher),
            patch("github.send_digest", sender),
        ):
            result = github.run()
        return result, matcher, fetcher, driver

    def test_cached_description_and_sent_url_are_not_processed_again(self):
        engine = create_engine(self.database_url)
        with Session(engine) as session:
            session.add(Jobs(url=self.listing.url, description=self.description))
            session.commit()
        engine.dispose()
        matcher = MagicMock()
        matcher.is_a_match.return_value = True
        sent_urls = []
        sender = MagicMock(side_effect=lambda alerts: sent_urls.extend(a.url for a in alerts))
        result, _, fetcher, _ = self.run_pipeline([self.listing], sender, matcher)
        self.assertEqual(result, 0)
        fetcher.assert_not_called()
        sender.assert_called_once()
        self.assertEqual(sent_urls, [self.listing.url])
        matcher.reset_mock()
        sender.reset_mock()
        result, _, _, _ = self.run_pipeline([self.listing], sender, matcher)
        self.assertEqual(result, 0)
        matcher.is_a_match.assert_not_called()
        sender.assert_not_called()

    def test_failed_email_is_retried_after_listing_ages_out(self):
        matcher = MagicMock()
        matcher.is_a_match.return_value = True
        sender = MagicMock(side_effect=OSError("SMTP unavailable"))
        result, _, fetcher, driver = self.run_pipeline([self.listing], sender, matcher)
        self.assertEqual(result, 1)
        fetcher.assert_called_once()
        driver.quit.assert_called_once()
        sent_urls = []
        sender = MagicMock(side_effect=lambda alerts: sent_urls.extend(a.url for a in alerts))
        result, _, _, _ = self.run_pipeline([], sender)
        self.assertEqual(result, 0)
        self.assertEqual(sent_urls, [self.listing.url])
        engine = create_engine(self.database_url)
        with Session(engine) as session:
            self.assertIsNotNone(session.scalar(select(JobAlert)).sent_at)
        engine.dispose()

    def test_digest_uses_starttls_and_includes_match(self):
        variables = {
            "SMTP_HOST": "smtp.example",
            "SMTP_PORT": "587",
            "SMTP_USERNAME": "username",
            "SMTP_PASSWORD": "password",
            "EMAIL_FROM": "sender@example.com",
            "EMAIL_TO": "recipient@example.com",
        }
        smtp = MagicMock()
        with patch.dict(os.environ, variables), patch("github.smtplib.SMTP") as factory:
            factory.return_value.__enter__.return_value = smtp
            github.send_digest([JobAlert(url=self.listing.url, company="Company", role="Engineer")])
        smtp.starttls.assert_called_once()
        smtp.login.assert_called_once_with("username", "password")
        message = smtp.send_message.call_args.args[0]
        self.assertIn(self.listing.url, message.get_content())
        self.assertEqual(message["To"], "recipient@example.com")

    def test_short_cached_placeholder_is_replaced_and_false_is_not_queued(self):
        engine = create_engine(self.database_url)
        with Session(engine) as session:
            session.add(Jobs(url=self.listing.url, description="er"))
            session.commit()
        engine.dispose()
        matcher = MagicMock()
        matcher.is_a_match.return_value = False
        sender = MagicMock()
        result, _, fetcher, _ = self.run_pipeline([self.listing], sender, matcher)
        self.assertEqual(result, 0)
        fetcher.assert_called_once()
        sender.assert_not_called()
        engine = create_engine(self.database_url)
        with Session(engine) as session:
            self.assertEqual(session.get(Jobs, self.listing.url).description, self.description)
            self.assertIsNone(session.get(JobAlert, self.listing.url))
        engine.dispose()

    def test_failed_listing_does_not_prevent_sending_existing_queue(self):
        engine = create_engine(self.database_url)
        with Session(engine) as session:
            session.add(JobAlert(url="https://jobs.example/pending", company="Company", role="Engineer"))
            session.commit()
        engine.dispose()
        sent_urls = []
        sender = MagicMock(side_effect=lambda alerts: sent_urls.extend(a.url for a in alerts))
        fetcher = MagicMock(side_effect=OSError("page unavailable"))
        result, _, _, _ = self.run_pipeline([self.listing], sender, fetcher=fetcher)
        self.assertEqual(result, 1)
        self.assertEqual(sent_urls, ["https://jobs.example/pending"])

    def test_source_failure_does_not_prevent_sending_existing_queue(self):
        engine = create_engine(self.database_url)
        with Session(engine) as session:
            session.add(JobAlert(url="https://jobs.example/pending", company="Company", role="Engineer"))
            session.commit()
        engine.dispose()
        sent_urls = []
        sender = MagicMock(side_effect=lambda alerts: sent_urls.extend(a.url for a in alerts))
        result, _, _, _ = self.run_pipeline(OSError("source unavailable"), sender)
        self.assertEqual(result, 1)
        self.assertEqual(sent_urls, ["https://jobs.example/pending"])

    def test_sources_are_independent_and_duplicates_are_processed_once(self):
        matcher = MagicMock()
        matcher.is_a_match.return_value = False
        sender = MagicMock()
        result, _, fetcher, _ = self.run_pipeline(
            [self.listing], sender, matcher, international=[self.listing]
        )
        self.assertEqual(result, 0)
        fetcher.assert_called_once()
        matcher.is_a_match.assert_called_once()

        for domestic, international in (
            (OSError("unavailable"), [self.listing]),
            ([self.listing], OSError("unavailable")),
        ):
            matcher.reset_mock()
            result, _, _, _ = self.run_pipeline(domestic, sender, matcher, international=international)
            self.assertEqual(result, 1)
            matcher.is_a_match.assert_called_once()

    def test_international_match_is_queued_and_sent(self):
        matcher = MagicMock()
        matcher.is_a_match.return_value = True
        sent_urls = []
        sender = MagicMock(side_effect=lambda alerts: sent_urls.extend(a.url for a in alerts))
        result, _, _, _ = self.run_pipeline([], sender, matcher, international=[self.listing])
        self.assertEqual(result, 0)
        self.assertEqual(sent_urls, [self.listing.url])
        result, _, _, _ = self.run_pipeline([], sender, matcher, international=[self.listing])
        self.assertEqual(result, 0)
        sender.assert_called_once()


if __name__ == "__main__":
    unittest.main()
