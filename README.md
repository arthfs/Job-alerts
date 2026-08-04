# 📧 Job-Alerts

A Python-based automation tool that scrapes the latest new-grad job postings from a curated GitHub repository, evaluates your fit for each role using Google Gemini AI, and sends you personalized email alerts for the most promising opportunities.

## 🚀 Features

- **Automated Job Scraping**: Scrapes a specified GitHub repository for new job posting links posted within the last 24 hours.
- **AI-Powered Qualification Check**: Uses the Google Gemini API to analyze job descriptions against your resume and context, returning a simple `true` or `false` on whether you qualify.
- **Smart Filtering**: Focuses on job descriptions from common platforms like Workday.
- **Persistent Database**: Saves all job URLs and their descriptions to an Amazon RDS database to track your applications.
- **Instant Email Alerts**: Sends you an email notification for every job posting where Gemini returns `true`, helping you apply quickly.

## 🛠️ Technology Stack

- **Language**: Python 3
- **AI/LLM**: Google Gemini API (`gemini-3.1-flash-lite`)
- **Web Scraping**: `requests`, `BeautifulSoup4`, `selenium`
- **Database**: AWS RDS (MySQL), SQLAlchemy 2.0+
- **Email**: `yagmail` (or `smtplib`)
- **Environment**: Python-dotenv

## 📁 Project Structure

```
Job-alerts/
├── .gitignore
├── database.py          # Database models and connection logic
├── gemini.py            # Gemini AI integration for job qualification
├── github.py            # GitHub scraper to find job links
├── main.py              # Main orchestration script
├── requirements.txt     # Python dependencies
└── .env (not included)  # Environment variables for API keys and secrets
```

## ⚙️ Installation & Setup

### 1. Clone the Repository
```bash
git clone https://github.com/arthfs/Job-alerts.git
cd Job-alerts
```

### 2. Install Dependencies
```bash
pip install -r requirements.txt
```

### 3. Set Up Environment Variables
Create a `.env` file in the root directory with your credentials:
```env
# Google Gemini API
GEMINI_API_KEY=your_google_gemini_api_key

# AWS RDS Database
AWS_RDS_ENDPOINT=your_rds_endpoint
AWS_RDS_USER=your_rds_username
AWS_RDS_PASSWORD=your_rds_password
AWS_RDS_DB_NAME=your_database_name

# Email Configuration
SENDER_EMAIL=your_email@gmail.com
EMAIL_PASSWORD=your_gmail_app_password
RECEIVER_EMAIL=your_email@gmail.com

# GitHub Jobs Source
GITHUB_JOBS_URL=https://github.com/username/repo-name
```

**⚠️ Important Notes**:
- For the `EMAIL_PASSWORD`, you must use a Gmail **App Password**, not your regular password. Generate one from your Google Account settings under "Security" → "App passwords".
- Make sure your AWS RDS instance is publicly accessible or you're running this from within the same VPC.

### 4. Set Up Your Resume
Place your resume PDF as `new_grad.pdf` in the project root directory. The tool will extract and use it for qualification checks.

## 🚀 Usage

Run the main script to start the automated job search:
```bash
python main.py
```

### What Happens When You Run It:
1. **Fetch** new job links from your target GitHub repository (posts from last 24 hours)
2. **Visit** each link and extract the job description (currently supports Workday links)
3. **Query Gemini** with the description, your resume, and context
4. **Save** the job URL and description to your RDS database
5. **Email** you the links for jobs you qualify for (Gemini returns `true`)

### Example Output
```bash
$ python main.py
✅ Found 15 new job postings
🔍 Checking job 1/15: Software Engineer at Google...
📧 Job matches! Sending email alert...
💾 Saved job to database
...
✅ Completed! Found 3 qualifying jobs.
```

## 🧩 Module Overview

### `github.py`
- Scrapes the target GitHub repository
- Filters for links posted within the last 24 hours
- Returns a list of job posting URLs

### `gemini.py`
- Initializes the Gemini AI model with your context and resume
- Evaluates job descriptions and returns `true`/`false`
- Uses the `gemini-3.1-flash-lite` model for high quota and speed

### `database.py`
- Defines the database schema using SQLAlchemy 2.0 with mapped_column
- Manages connections to your AWS RDS instance
- Saves job URLs and descriptions
- Prevents duplicate entries (url is the primary key)

### `main.py`
- Orchestrates the entire workflow
- Handles logging and error management
- Triggers email alerts for qualifying jobs

## 📝 Database Schema

```python
# From database.py
class Job(Base):
    __tablename__ = 'jobs'
    
    url: Mapped[str] = mapped_column(String(500), primary_key=True)
    description: Mapped[str] = mapped_column(Text)
```

**Schema Details**:
| Column | Type | Description |
|--------|------|-------------|
| `url` | `VARCHAR(500)` | Primary key. The unique URL of the job posting |
| `description` | `VARCHAR(500)` | The job description text (truncated to 500 chars) |

**Note**: The description is limited to 500 characters. You may want to increase this limit if job descriptions are longer.

## 🤝 How to Contribute

Contributions are welcome! Here's how you can help:

1. Fork the repository
2. Create a new branch: `git checkout -b feature/your-feature`
3. Make your changes and commit: `git commit -m "Add your feature"`
4. Push to your branch: `git push origin feature/your-feature`
5. Submit a pull request with a clear description

Areas for improvement:
- Support for more job boards (Greenhouse, Lever, etc.)
- Better rate limiting and error handling
- Improved resume parsing
- Email filtering and prioritization
- Increase description field length to store full job descriptions

## 🐛 Troubleshooting

### Common Issues

**Connection to RDS fails**
- Check your security group inbound rules allow your IP address
- Verify the RDS endpoint and credentials in `.env`
- Ensure the database is publicly accessible

**Gmail sending fails**
- Make sure you're using an App Password, not your regular password
- Check that "Less secure app access" is disabled (you should use App Password instead)

**Gemini API errors**
- Verify your API key is valid and has quota
- Check that you're using the correct model name (`gemini-3.1-flash-lite`)

## 📄 License

This project is open source and available under the [MIT License](LICENSE).

## 💬 Feedback & Issues

If you encounter any issues or have suggestions, please [open an issue](https://github.com/arthfs/Job-alerts/issues) on the GitHub repository.

## 📚 Future Improvements

- [ ] Support multiple job boards (Greenhouse, Lever, SmartRecruiters)
- [ ] Increase description field length for full job descriptions
- [ ] Add job title and company fields
- [ ] Web dashboard to view and manage job matches
- [ ] Weekly summary emails
- [ ] Duplicate detection across multiple sources
- [ ] Integration with job application trackers

---

**Made with ❤️ by Marc-Arthur Saint Louis**
