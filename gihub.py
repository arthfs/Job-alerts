
import selenium.webdriver
import time ,bs4, os
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from sqlalchemy import  create_engine, insert, select
from sqlalchemy.orm import Session
from dotenv import load_dotenv
from database import Jobs, Job
from gemini import is_a_match

load_dotenv()
matches = []

'''
source = 'https://github.com/SimplifyJobs/New-Grad-Positions'
driver = selenium.webdriver.Firefox()
time.sleep(3)

#get a list of jobs
def get_urls(url):
    urls = []
    driver.get(url)
    time.sleep(4)
 
    section = driver.find_element(By.CSS_SELECTOR, '.markdown-body > markdown-accessiblity-table:nth-child(27)')
    rows = section.find_elements(By.TAG_NAME, 'tr')
    
    for row in rows[1:]:
        data = row.find_elements(By.TAG_NAME, 'td')
        company_name, role, location , application, age = data
    
        tags = application.find_elements(By.TAG_NAME, 'a')
     
        job_url = tags[0].get_attribute('href')
        #print(company_name.text, role.text, location.text, age.text)
        urls.append((company_name.text, role.text, location.text, job_url, age.text))

    return urls

def get_description(url):
    driver.get(url)
    time.sleep(4)
    body = driver.find_element(By.TAG_NAME, 'body')
    job_description = body.text
    #print(body.text)
    return job_description

#jobs = get_urls(source)
#print(f'\n\n{len(jobs)}')
#print(jobs[0])
#description = get_description(jobs[0] [-2])
#print(description)

#get a job description (only work for workday)
#driver.get('https://selinc.wd1.myworkdayjobs.com/en-US/sel/job/Idaho---Boise/Associate-Software-Engineer_2026-21552')
#driver.get('https://www.oldmissioncapital.com/careers/?gh_jid=7796048003') #failed
#driver.get('https://careers-i3-corps.icims.com/jobs/5175/entry-level-software-engineer/job?mobile=false&width=1229&height=500&bga=true&needsRedirect=false&jan1offset=-300&jun1offset=-240')
#driver.get('https://pae.wd1.myworkdayjobs.com/en-US/amentum_careers/job/US-VA-Dahlgren/C-or-C---Junior-Developer_R0165501')

'''

test = 'https://selinc.wd1.myworkdayjobs.com/en-US/sel/job/Idaho---Boise/Associate-Software-Engineer_2026-21552'
desc = 'er'




engine = create_engine(os.getenv('DATABASE_URL'))
session = Session(engine)

statement = select(Jobs).where(Jobs.url == test)
result = session.scalars(statement).all()
summary = None

if result == []:
    # job wasn't in the database,get its summary, insert it
    summary = desc
    statement = insert(Jobs).values((test, summary))
    session.execute(statement)
    session.commit()

else:
    #get its description
    statement = select(Jobs).where(Jobs.url == test)
    result = session.scalars(statement).first()
    summary = result.description

session.close()
job = Job(test, summary)

gemini_answer = is_a_match(job.description)

if gemini_answer:
    matches.append(job.url)

print(summary)











