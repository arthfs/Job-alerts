import os

import fitz
from dotenv import load_dotenv
from google import genai

load_dotenv()


class JobMatcher:
    def __init__(self, resume_path='neww_grad.pdf'):
        self.client = genai.Client(api_key=os.environ.get('GEMINI_API_KEY'))
        self.resume_text = self._load_resume(resume_path)
        self.context = os.environ.get('CANDIDATE_CONTEXT', '')

        self.model = "gemini-3.1-flash-lite"
        self.chat = self.client.chats.create(model=self.model)
        self.chat.send_message(
            f"""Remember my resume and context:

RESUME:
{self.resume_text}

CONTEXT:
{self.context}

For each job description I send, respond with 'true' or 'false' only."""
        )

    def is_a_match(self, description):
        response = self.chat.send_message(
            f"Does this job match my resume? Return 'true' or 'false' only.\n\n{description}"
        )
        if response.text is None:
            raise ValueError("Gemini returned an empty response")
        answer = response.text.strip().lower()
        if answer not in ("true", "false"):
            raise ValueError(f"Gemini returned an invalid match response: {answer!r}")
        return answer == "true"

    def _load_resume(self, file):
        with fitz.open(file) as doc:
            full_text = "".join(page.get_text("text") + "\n" for page in doc)
        full_text = full_text.replace('\uf0b7', '•')
        full_text = full_text.replace('\u2022', '•')
        return full_text
