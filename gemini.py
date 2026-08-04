# deepseek.py
import os
import json
from google import genai  # Updated import
from dotenv import load_dotenv
import fitz  # PyMuPDF

load_dotenv()



# Initialize the client directly (no configure step needed for the new SDK)
# The client automatically uses the `GEMINI_API_KEY` environment variable.
'''
client = genai.Client(api_key=os.environ.get('GEMINI_API_KEY'))

def is_a_match(description):
    """
    Analyzes a list of reviews using the Gemini 3.1 Flash Lite model.
    """
    model = "gemini-3.1-flash-lite"  # High quota model
    
    context = 'I am a Haitian that just graduated (no professional exp) with a B.Sc in CS in Usa. I have EAD through TPS (temporary protected status)'

    prompt = f"""return true or false if satisfy most of the requirements for this job posting, {description}. 
    For context, {context}. Here's my resume, {get_resume('neww_grad.pdf')}
    
    
    IMPORTANT: Do not include any explanatory text before or after the returned value.

    """
  

    response = client.models.generate_content(
        model=model,
        contents=prompt
    )
    
    content = response.text
    print(f"Raw response length: {len(content)}")
    return content
'''

desc = '''
Our Schweitzer Engineering Laboratories, Inc. (SEL) team is looking for an innovative and detail-oriented individual to join our team as an Associate Software Engineer with an emphasis on Linux backend development.

About Our Team

We’re a team of professional software engineers dedicated to making electric power safer, more reliable, and more economical through automation, control, and monitoring. Our group is looking for someone who is excited about backend development on Linux, using C, C++, C#, and Bash, and who is interested in solving real world problems in the growing market of electric power.

Essential Duties and Responsibilities

    Work from high-level requirements and customer commitments to deliver innovative solutions and delight our customers.

    Work cooperatively with a team of like-minded individuals.

    Participate in reviewing specifications, designs, code, and tests in tight collaboration with other team members.

    Understand hardware and software interactions; collaborate with firmware and power system engineers.

    Participate in project planning and estimation.

    Follow and apply SEL Values and Principles of Operation.

    Understand. Create. Simplify.

    Other duties as assigned.

Required Qualifications

    B.S. in Computer Science, Software Engineering, or equivalent.

    Solid understanding of object-oriented principles and concepts.

    Knowledge and experience in object-oriented languages (e.g., C++, C#, etc.)

    Knowledge and experience in Linux.

    Strong writing, documentation, and speaking skills.

    Ability to learn new skills and assume new responsibilities.

    Ability to work cooperatively in a team environment.

    Background check results satisfactory to SEL.

    Negative drug test result(s).

Preferred Qualifications

    1-3 years software development experience.

    Familiarity with Git, CMake, and Docker.

    Familiarity with Jira, Confluence, Bitbucket, and Jenkins.

Competitive pay. Superior benefits. Inspiring work. 

People are at the core of our company and we hire employee-owners. We welcome you to learn more about how we support employees. 

    We’re 100% employee owned. Retirement benefits include an employer funded stock ownership plan (ESOP) and personal 401(k) options.
    We offer top tier medical, prescription, dental, vision, life, and disability insurance.
    We recognize the importance of a healthy life balance and offer: 10 paid holidays, annual vacation accrual starting at 12 days, 9 paid sick days, and paid family and medical leave that covers 90% of your pay.
    We foster growth and development of our employees through avenues such as STEM courses, apprenticeships, tuition assistance, and engineering development programs.  
    Ask our team about other benefits including wellness, fertility, adoption, and flexible spending benefits.

Pay Range Data - $84,200 - $112,300 annually

We set starting pay based on job-related factors such as your experience, training, knowledge, and skills. We are looking to fill this position at the Associate level, and we welcome applicants with a range of experience. Depending on your background, we may consider you for a different level, with compensation aligned accordingly.

Associate Software Engineer: $84,200 - $112,300
Software Engineer: $97,700 - $130,300
Lead Software Engineer: $115,300 - $153,700

Communication with Applicants 

We communicate with all applicants. If you do not receive a response about your application, please check your SPAM filter or reach out to us at careers@selinc.com.

SEL is an Equal Opportunity Employer: Vets/Disabled.

'''
#print(is_a_match(desc))






#print(get_resume('neww_grad.pdf'))

class JobMatcher:
    def __init__(self, resume_path='new_grad.pdf'):
        self.client = genai.Client(api_key=os.environ.get('GEMINI_API_KEY'))
        self.resume_text = self._load_resume(resume_path)
        self.context = 'I am a Haitian that just graduated (no professional exp) with a B.Sc in CS in Usa. I have EAD through TPS (temporary protected status)'
        
        self.model = "gemini-3.1-flash-lite"
        
        # ✅ Start with empty chat
        self.chat = self.client.chats.create(model=self.model)
        
        # ✅ Send context as a plain string (not a dict)
        init_response = self.chat.send_message(
            f"""Remember my resume and context:
            
RESUME:
{self.resume_text}

CONTEXT:
{self.context}

For each job description I send, respond with 'true' or 'false' only."""
        )
        print(f"Chat initialized: {init_response.text[:100]}...")
    
    def is_a_match(self, description):
        """Just send the job description"""
        # ✅ Send as plain string
        response = self.chat.send_message(
            f"Does this job match my resume? Return 'true' or 'false' only.\n\n{description}"
        )
        return response.text.strip().lower()
    
    def _load_resume(self, file):
        import fitz
        doc = fitz.open(file)
        full_text = ""
        for page in doc:
            text = page.get_text("text")
            full_text += text + "\n"
        full_text = full_text.replace('\uf0b7', '•')
        full_text = full_text.replace('\u2022', '•')
        return full_text

matcher = JobMatcher('neww_grad.pdf')
result = matcher.is_a_match(desc)
print(result)