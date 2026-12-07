# Repository instructions

## Run and test

- Install dependencies with `python -m pip install -r requirements.txt`. Run `python -B github.py` after configuring `.env` as described in `README.md`; Firefox is required for scraping.
- Run offline tests with `python -B -m unittest discover -s tests -v`, or select a test with `python -B -m unittest discover -s tests -p test_pipeline.py -k test_name`. The `-B` flag avoids rewriting the tracked bytecode file.
- Do not read, copy, or commit `.env` values or the resume PDF. A live run sends the resume and candidate context to Gemini and sends email.

## Architecture and conventions

- `github.py` reads the Software Engineering table in the SimplifyJobs source, filters its `0d` listings and 🔥 companies, fetches job pages using headless Firefox, and queues matches for an SMTP digest. The source's age is rounded, not an exact timestamp.
- `database.py` stores cached descriptions by application URL in `jobs` and matched URLs in `job_alerts`. Pending alerts are sent together and marked sent only after SMTP succeeds, so they can be retried even after the listing ages out. Run only one instance at a time.
- `gemini.py` loads resume text and optional `CANDIDATE_CONTEXT` into a Gemini chat; `JobMatcher.is_a_match` returns a boolean and rejects unexpected responses. Importing the module must not start a chat.
- `Base.metadata.create_all` creates tables but does not migrate existing database columns. Keep the existing `jobs` table compatible when changing persistence.
