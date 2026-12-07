# Job alerts

On each run, the script reads the Software Engineering section of the
[SimplifyJobs New-Grad-Positions list](https://github.com/SimplifyJobs/New-Grad-Positions)
and the Other section of the
[SpeedyApply international new graduate list](https://github.com/speedyapply/2027-SWE-College-Jobs/blob/main/NEW_GRAD_INTL.md).
It selects open listings marked `0d`, excludes companies marked 🔥 (including
continuation rows), the SpeedyApply FAANG+ and Quant sections, and titles
containing "quant" or "quantitative". It loads the job page and asks Gemini
whether it matches the resume and optional candidate context. The source's age
is rounded to days, so `0d` is an approximation,
not an independently verified posting timestamp.

The application uses Python, BeautifulSoup and Selenium for scraping, Gemini
for matching, SQLAlchemy for storage, and SMTP for email.

Descriptions are cached by application URL. Matches are queued in the database
and emailed as one digest; URLs are deduplicated across sources and
successfully sent URLs are not sent again. If one source fails, the other is
still processed and the run exits nonzero. A failed
email leaves matches queued for the next run, including if they have since
aged out of the source list. Run one instance at a time: an interruption after
SMTP accepts a message but before the database commit can result in a duplicate.

## Setup and run

1. Clone the repository, then with Python 3.10 or newer install dependencies
   with `python -m pip install -r requirements.txt`.
2. Install Firefox. Selenium uses Firefox in headless mode and may need network
   access to obtain a compatible driver.
3. Copy `.env.example` to `.env` and set `DATABASE_URL`, `GEMINI_API_KEY`,
   `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `EMAIL_FROM`,
   and `EMAIL_TO`. Use a single recipient and an SMTP provider supporting
   STARTTLS; Gmail typically requires an app password.
4. Put your resume at `neww_grad.pdf` or set `RESUME_PATH`. Optionally set
   `CANDIDATE_CONTEXT` in `.env`; it and the resume are sent to Gemini.
5. Run `python -B github.py`. Schedule that command externally if desired; the
   application itself does not schedule runs.

The database URL can point to an existing SQLAlchemy-supported database. The
script creates missing tables, including `job_alerts`, but does not migrate
existing columns. If an existing `jobs.description` column has a length limit,
migrate it to a text column before using long descriptions. The example uses a
local SQLite database.

## Prepare an application

The application helper supports Workday and Greenhouse links. Copy
`candidate_profile.example.json` to `candidate_profile.json` and enter the
contact details you want reused. The local profile is excluded from Git; it
contains personal information, so keep it private. Do not put account passwords
in it.

Run `python -B apply.py "APPLICATION_URL"` with a Workday or Greenhouse
application URL. Firefox opens using a dedicated profile under
`~/.job-alerts/firefox-profile` (or `JOB_ALERTS_FIREFOX_PROFILE` if set). Sign
in to your existing account manually in that browser the first time, then
navigate to the application form and press Enter in the terminal. The saved
browser session may be reused on later runs.

The helper only fills recognized, blank contact fields from the local profile.
It does not fill custom questions, upload a resume, or submit the application.
Review the form, answer anything it left blank, and submit it yourself. Keep
Firefox open until you finish reviewing.

Job sites vary: the browser waits for stable page text with job-related terms
and rejects some common blocked pages, but sites requiring interaction or
presenting a challenge can fail or return incomplete content. Errors are
logged, failed URLs are retried on a
later run while they remain eligible, and the process exits nonzero if any
listing or email fails.

## Tests

Run all offline tests with `python -B -m unittest discover -s tests -v`. Run one
test with `python -B -m unittest discover -s tests -p test_pipeline.py -k test_name`.
Tests mock the browser, Gemini and SMTP; they do not send email or resume data.

## Troubleshooting and contributions

- For database connection failures, check the database URL, network access and
  database credentials.
- For Gmail delivery failures, check that STARTTLS and an app password are
  configured.
- For Gemini errors, check the API key and available quota.

Contributions are welcome through forks and pull requests. Report problems on
the [issue tracker](https://github.com/arthfs/Job-alerts/issues).
