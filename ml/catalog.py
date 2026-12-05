"""Shared vocabulary for the ML feature: departments, career roles, skills and their messy spellings."""

DEPARTMENTS = (
    "Computer Science and Engineering",
    "Information Science and Engineering",
    "Electronics and Communication Engineering",
    "Mechanical Engineering",
    "Artificial Intelligence and Machine Learning",
)

ROLE_SKILLS = {
    "Backend Developer": ("java", "python", "sql", "rest apis", "spring boot", "django", "git", "system design"),
    "Frontend Developer": ("javascript", "react", "html", "css", "typescript", "ui design", "git"),
    "Data Engineer": ("python", "sql", "apache spark", "airflow", "etl", "data warehousing", "aws"),
    "Data Scientist": ("python", "statistics", "machine learning", "pandas", "sql", "data visualization"),
    "ML Engineer": ("python", "machine learning", "deep learning", "pytorch", "mlops", "docker"),
    "DevOps Engineer": ("linux", "docker", "kubernetes", "aws", "ci/cd", "terraform", "bash"),
    "QA Engineer": ("manual testing", "selenium", "test automation", "java", "api testing", "jira"),
    "Embedded Systems Engineer": ("embedded c", "microcontrollers", "iot", "rtos", "pcb design", "arduino"),
    "Mechanical Design Engineer": ("cad", "solidworks", "manufacturing", "ansys", "six sigma"),
}
ROLES = tuple(ROLE_SKILLS)
ALL_SKILLS = tuple(sorted({skill for skills in ROLE_SKILLS.values() for skill in skills}))
GENAI_SKILLS = ("llm", "prompt engineering", "langchain", "rag", "vector databases")

# How students of each department usually spread across roles (relative weights).
DEPARTMENT_ROLE_WEIGHTS = {
    "Computer Science and Engineering": {
        "Backend Developer": 3, "Frontend Developer": 2, "Data Engineer": 2, "Data Scientist": 1.5,
        "ML Engineer": 1.5, "DevOps Engineer": 1.5, "QA Engineer": 1, "Embedded Systems Engineer": 0.2},
    "Information Science and Engineering": {
        "Backend Developer": 2.5, "Frontend Developer": 2, "Data Engineer": 2, "Data Scientist": 1.5,
        "ML Engineer": 1, "DevOps Engineer": 1.5, "QA Engineer": 1.5, "Embedded Systems Engineer": 0.1},
    "Electronics and Communication Engineering": {
        "Embedded Systems Engineer": 3, "Backend Developer": 1, "QA Engineer": 1, "DevOps Engineer": 0.8,
        "Data Scientist": 0.8, "ML Engineer": 0.8, "Data Engineer": 0.6, "Frontend Developer": 0.5},
    "Mechanical Engineering": {
        "Mechanical Design Engineer": 4, "Embedded Systems Engineer": 0.5, "QA Engineer": 0.5,
        "Data Scientist": 0.5, "Backend Developer": 0.4, "Data Engineer": 0.3},
    "Artificial Intelligence and Machine Learning": {
        "ML Engineer": 3, "Data Scientist": 2.5, "Data Engineer": 1.5, "Backend Developer": 1,
        "DevOps Engineer": 0.5, "Frontend Developer": 0.3, "QA Engineer": 0.3},
}

# Job titles as people actually type them; preprocessing maps them back to a role.
ROLE_TITLES = {
    "Backend Developer": ("Software Engineer", "SDE-1", "SDE-2", "Backend Engineer", "Java Developer",
                          "Python Developer"),
    "Frontend Developer": ("Frontend Engineer", "UI Developer", "React Developer", "Web Developer"),
    "Data Engineer": ("Data Engineer", "Big Data Engineer", "ETL Developer", "Sr. Data Engineer"),
    "Data Scientist": ("Data Scientist", "Data Analyst", "Analytics Consultant"),
    "ML Engineer": ("ML Engineer", "Machine Learning Engineer", "AI Engineer", "Applied Scientist"),
    "DevOps Engineer": ("DevOps Engineer", "Site Reliability Engineer", "Cloud Engineer", "Platform Engineer"),
    "QA Engineer": ("QA Engineer", "Test Engineer", "SDET", "Automation Tester"),
    "Embedded Systems Engineer": ("Embedded Engineer", "Firmware Engineer", "IoT Developer",
                                  "Embedded Software Engineer"),
    "Mechanical Design Engineer": ("Design Engineer", "Mechanical Engineer", "CAD Engineer",
                                   "Product Design Engineer"),
}
TITLE_TO_ROLE = {title.lower(): role for role, titles in ROLE_TITLES.items() for title in titles}
# Fallback for titles not listed above (e.g. "Senior Software Engineer"); first match wins.
TITLE_KEYWORDS = (
    ("machine learning", "ML Engineer"), ("data scien", "Data Scientist"), ("data analy", "Data Scientist"),
    ("data engineer", "Data Engineer"), ("devops", "DevOps Engineer"), ("reliability", "DevOps Engineer"),
    ("cloud", "DevOps Engineer"), ("embedded", "Embedded Systems Engineer"), ("firmware", "Embedded Systems Engineer"),
    ("frontend", "Frontend Developer"), ("front-end", "Frontend Developer"), ("ui ", "Frontend Developer"),
    ("test", "QA Engineer"), ("qa", "QA Engineer"), ("design engineer", "Mechanical Design Engineer"),
    ("mechanical", "Mechanical Design Engineer"), ("software", "Backend Developer"),
    ("backend", "Backend Developer"), ("developer", "Backend Developer"),
)

# Common alternative spellings of a skill -> the canonical name.
SKILL_VARIANTS = {
    "python": ("Python", "python3", "Py"),
    "machine learning": ("ML", "Machine Learning", "machine-learning"),
    "deep learning": ("DL", "Deep Learning"),
    "javascript": ("JS", "Javascript", "JavaScript"),
    "kubernetes": ("k8s", "Kubernetes"),
    "ci/cd": ("CI/CD", "cicd", "CI-CD"),
    "apache spark": ("Spark", "PySpark"),
    "react": ("ReactJS", "React.js"),
    "aws": ("AWS", "Amazon Web Services"),
    "embedded c": ("Embedded C", "embedded-c"),
    "rest apis": ("REST", "REST API", "rest api"),
    "llm": ("LLMs", "Large Language Models"),
    "rag": ("RAG", "Retrieval Augmented Generation"),
}
SKILL_ALIASES = {variant.lower(): canonical
                 for canonical, variants in SKILL_VARIANTS.items() for variant in variants}
