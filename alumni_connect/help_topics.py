"""Buddy's built-in help: answers to common questions, written from how the site actually behaves.

Each topic lists who it applies to (None = everyone) and the words people tend to use when asking.
Used as the `search_help` tool for the LLM and as Buddy's offline answers when no LLM is configured.
"""

import re

MEMBERS = ("pending", "student", "alumni", "admin")
SIGNED_IN = ("pending", "student", "alumni")

TOPICS = [
    {"id": "about", "who": None, "title": "What is NHCE Alumni Connect?",
     "keywords": ["what is", "about", "purpose", "official", "this site", "this website", "sample"],
     "answer": "An independent academic prototype (not an official NHCE service) that connects students and "
               "alumni. Students ask questions in the forum and alumni answer; students can find alumni, see a "
               "match %, and send a connection request to chat privately. Records marked \"(Sample)\" are fictional."},
    {"id": "join-student", "who": ("visitor",), "title": "How do I join as a student?",
     "keywords": ["join", "register", "sign up", "signup", "create account", "new account", "student account"],
     "answer": "1. Go to /student/register.\n2. Enter your full name, email and a password (8+ characters).\n"
               "3. Sign in at /student/login and complete your profile.\n"
               "4. An admin approves your account, then the Forum and Find alumni open."},
    {"id": "join-alumni", "who": ("visitor",), "title": "How do I join as alumni?",
     "keywords": ["alumni join", "alumni account", "graduate", "alumnus", "alumni register", "alumni too"],
     "answer": "Yes, alumni are welcome. Register at /alumni/register, sign in at /alumni/login and fill in your "
               "job title, company, skills and (optionally) LinkedIn link. An admin approves the account first."},
    {"id": "sign-in", "who": None, "title": "I can't sign in",
     "keywords": ["sign in", "login", "log in", "incorrect", "wrong password", "cannot login", "can't login",
                  "can't sign in", "cant sign in"],
     "answer": "Each role has its own sign-in page: students /student/login, alumni /alumni/login, admin "
               "/admin/login. \"Email or password is incorrect\" also appears if you use the wrong page for your "
               "role, so check that first. If it still fails, your account may be deactivated or the password "
               "may need a reset; ask the site admin."},
    {"id": "password", "who": ("visitor", "pending", "student", "alumni"), "title": "I forgot my password",
     "keywords": ["forgot", "reset password", "change password", "lost password", "password reset", "new password"],
     "answer": "1. Open the sign-in page and click \"Forgot password?\" (or go to /forgot-password).\n2. Enter your "
               "account email.\n3. Enter the verification code emailed to that address and choose a new password.\n"
               "No email? "
               "Check spam, or ask the site admin. Never share your password, not even with Buddy."},
    {"id": "password-admin", "who": ("admin",), "title": "How do I reset someone's password?",
     "keywords": ["forgot", "reset password", "change password", "password reset", "new password"],
     "answer": "Run this on the server, from the project folder:\n.\\.venv\\Scripts\\python.exe -m flask --app "
               "alumni_connect:create_app reset-password --email someone@example.com\nYou are asked for the new "
               "password (typing is hidden)."},
    {"id": "verify-email", "who": ("visitor", "pending"), "title": "I need to confirm my email",
     "keywords": ["confirm", "verify", "verification", "confirmation", "confirm email", "didn't get email",
                  "no email", "resend"],
     "answer": "After signing up we email you a confirmation link (valid 3 days). Open it, then sign in. No email? "
               "Check spam, then use \"Resend confirmation email\" on the sign-in page (/resend-verification)."},
    {"id": "notifications", "who": MEMBERS, "title": "How do notifications work?",
     "keywords": ["notification", "notifications", "bell", "alert", "alerts", "email me", "notified"],
     "answer": "The bell at the top shows unread notifications and updates live: replies to your questions, "
               "connection requests and answers, new messages and account approval. Most also arrive by email. "
               "See them all at /notifications/."},
    {"id": "approval", "who": ("pending", "visitor"), "title": "Why can't I see the forum or Find alumni?",
     "keywords": ["approval", "approve", "approved", "waiting", "pending", "can't see", "cannot see", "locked",
                  "not approved", "forum yet", "access"],
     "answer": "New accounts need admin approval. Until then you can only edit My profile (/profile). Use the "
               "time to fill in department, graduation year and skills. Once approved, Forum (/forum/), Find "
               "alumni (/alumni-directory/) and Connections open automatically."},
    {"id": "deactivated", "who": None, "title": "My account stopped working",
     "keywords": ["deactivated", "disabled", "blocked", "suspended", "stopped working", "delete account",
                  "remove account", "close account"],
     "answer": "An admin can deactivate accounts; a deactivated account cannot sign in. To delete or reopen "
               "your account, contact the site admin."},
    {"id": "profile", "who": SIGNED_IN, "title": "How do I edit my profile?",
     "keywords": ["profile", "edit profile", "update profile", "my details", "bio", "about me", "department",
                  "graduation year", "change name"],
     "answer": "Open My profile (/profile), change the fields and press Save profile. Everyone has name, "
               "department, graduation year, skills and About me. Students also have CGPA, internships, projects "
               "and certifications; alumni have company, job title, LinkedIn and Open to mentoring."},
    {"id": "skills", "who": SIGNED_IN, "title": "How should I write my skills?",
     "keywords": ["skills", "skill", "add skill", "comma"],
     "answer": "Type skills separated by commas, e.g. \"Python, SQL, Machine Learning\" (up to 300 characters). "
               "Skills drive search results, the career-path prediction and mentor matching, so be specific."},
    {"id": "email-change", "who": SIGNED_IN, "title": "Can I change my email?",
     "keywords": ["change email", "email address", "update email", "new email"],
     "answer": "Email is your sign-in name and can't be changed on My profile. Ask the site admin if it needs to change."},
    {"id": "career", "who": ("student",), "title": "How does the career path prediction work?",
     "keywords": ["career", "career path", "which role", "what role", "become", "job role", "predict", "future",
                  "fits me", "fit my"],
     "answer": "On My profile (/profile) the \"Your career path\" card shows the 3 most likely roles with "
               "percentages, from an ML model trained on alumni careers. It updates as you edit skills, CGPA, "
               "internships, projects and certifications, and lists skills that would raise your top role's "
               "chance. Ask me \"What career fits my profile?\" for yours."},
    {"id": "career-unavailable", "who": ("student", "admin"), "title": "Career suggestions are unavailable",
     "keywords": ["unavailable", "temporarily", "not working", "no suggestions", "career card", "add skills first"],
     "answer": "\"Add skills\" means the card needs at least one skill on My profile. \"Temporarily unavailable\" "
               "means the ML service is not running; the rest of the site still works. Admins can check "
               "ML health (/admin/ml)."},
    {"id": "find-alumni", "who": ("student", "alumni", "admin"), "title": "How do I find alumni?",
     "keywords": ["find alumni", "search", "directory", "filter", "look for", "alumni list", "company",
                  "department filter"],
     "answer": "Open Find alumni (/alumni-directory/). Search by name, company, job title or skill, and filter by "
               "department, graduation year or \"Open to mentoring\". Click a name to see the full profile. Only "
               "approved alumni are listed; student profiles never are."},
    {"id": "match", "who": ("student",), "title": "What does the match % mean?",
     "keywords": ["match", "percent", "%", "score", "strong match", "low match", "moderate"],
     "answer": "Match % is the mentor-match model's estimate of how likely that alumnus is to accept your request, "
               "based on shared department and skills, their role, whether they are open to mentoring and how "
               "they answered past requests. 70%+ is a strong match, 50-69% moderate, below 50% low."},
    {"id": "profile-matching", "who": ("student", "alumni", "pending"), "title": "How does profile matching work?",
     "keywords": ["matching", "similarity", "similar", "match me", "how are matches", "automatic match",
                  "auto match", "matched"],
     "answer": "Buddy compares profiles: shared skills count most, then similar words in job title/bio, the same "
               "department and being open to mentoring. Students: ask me \"Match me with similar alumni\". Alumni: "
               "ask \"Questions that match my skills\". Matching also runs automatically: when an account is "
               "approved, students get a notification about their top alumni matches, and when a new alumnus "
               "joins, students with similar profiles are notified. More specific skills on /profile give better matches."},
    {"id": "jobs", "who": ("student", "alumni", "admin"), "title": "How do I find jobs and internships?",
     "keywords": ["job", "jobs", "internship", "internships", "opening", "openings", "apply", "vacancy", "hiring"],
     "answer": "Open Jobs (/jobs/). Search by role, company, skill or city and filter Jobs/Internships. Students "
               "see a \"Your fit\" % on each one, based on the skills on your profile. Apply with the company link, "
               "or contact the alumnus who posted it. When a new opening fits at least half of your skills, you're "
               "notified automatically."},
    {"id": "jobs-post", "who": ("alumni", "admin"), "title": "How do I post a job or internship?",
     "keywords": ["post job", "post a job", "share job", "post internship", "share opening", "hiring", "close job"],
     "answer": "1. Go to /jobs/new (or Jobs > Post a job or internship).\n2. Add the role, company, type, skills "
               "wanted and description; optionally an https:// application link and a deadline.\n3. Save. Students "
               "whose skills fit are notified straight away.\nYou can edit it or close applications from the job page."},
    {"id": "events", "who": ("student", "alumni", "admin"), "title": "How do events and RSVPs work?",
     "keywords": ["event", "events", "webinar", "workshop", "meetup", "rsvp", "attend", "going", "register for"],
     "answer": "Open Events (/events/) for upcoming talks and meet-ups (India time). Open one and press \"I'm "
               "going\" to RSVP; the online link appears once you RSVP. If the host edits or cancels, you're "
               "notified. Alumni can host one at /events/new."},
    {"id": "votes", "who": ("student", "alumni"), "title": "Helpful votes and accepted answers",
     "keywords": ["vote", "upvote", "helpful", "accept", "accepted", "mark answer", "best answer", "answered"],
     "answer": "Press \"Helpful\" on any alumni reply that helped (press again to undo; you can't vote on your own). "
               "The student who asked can press \"Mark as the answer that helped\" on one alumni reply; it gets a "
               "green tick, the question shows \"Answered\", and the alumnus is notified."},
    {"id": "sessions-student", "who": ("student",), "title": "How do I book a mentoring session?",
     "keywords": ["session", "sessions", "book", "booking", "slot", "1:1", "one on one", "mentoring session",
                  "meet a mentor", "appointment"],
     "answer": "1. Open Sessions (/sessions/) - mentors most similar to you are listed first - or open an alumnus's "
               "profile.\n2. Pick a time, type a short topic and press Book.\n3. You both get a notification and a "
               "calendar invite by email; the meeting link shows on /sessions/.\nYou can hold up to 3 upcoming "
               "bookings and cancel any of them there."},
    {"id": "sessions-alumni", "who": ("alumni",), "title": "How do I offer mentoring sessions?",
     "keywords": ["session", "sessions", "slot", "offer time", "availability", "mentoring session", "booking"],
     "answer": "Open Sessions (/sessions/), choose a date and time (India time), length and an optional https:// "
               "meeting link, and press \"Offer this time\". When a student books, you get a notification and a "
               "calendar invite. You can remove open times or cancel booked ones (the student is told)."},
    {"id": "feed", "who": ("student", "alumni"), "title": "What is the Home page?",
     "keywords": ["home", "feed", "activity", "dashboard", "what's new", "latest"],
     "answer": "Home (/feed/) is where you land after signing in: the latest questions, answers, jobs, events and "
               "new alumni, plus things for you - your top matches and jobs that fit (students), questions that "
               "fit your skills and pending requests (alumni), and upcoming sessions."},
    {"id": "photo", "who": SIGNED_IN, "title": "How do I add a profile photo?",
     "keywords": ["photo", "picture", "avatar", "profile picture", "upload", "image", "dp"],
     "answer": "On My profile (/profile) use \"Profile photo\": choose a JPG, PNG or WebP up to 2 MB and press Upload "
               "photo. It's cropped to a square and location data is removed. Only signed-in members can see it. "
               "You can remove it there too."},
    {"id": "mentors", "who": ("student",), "title": "How do I get mentor recommendations?",
     "keywords": ["mentor", "mentors", "recommend", "guide", "who should i contact", "help me find"],
     "answer": "Add skills on My profile, then open Find alumni (/alumni-directory/): \"Recommended mentors\" at "
               "the top shows 5 alumni for your top predicted role, with reasons. To pick another goal, use "
               "\"Change your career path\" there. Or just ask me \"Find me a mentor\"."},
    {"id": "connect", "who": ("student",), "title": "How do I connect with an alumnus?",
     "keywords": ["connect", "connection", "request", "contact", "reach out", "message alumni", "talk to"],
     "answer": "1. Open the alumnus's profile from Find alumni.\n2. Write a short introduction (who you are and "
               "what help you want, up to 500 characters).\n3. Press Send connection request.\nYou can message "
               "each other once they accept. You can send only one request per alumnus."},
    {"id": "connect-status", "who": ("student",), "title": "My request is still pending / was declined",
     "keywords": ["pending", "no reply", "declined", "rejected", "not accepted", "waiting for alumni",
                  "send again", "resend"],
     "answer": "See all your requests in Connections (/connections/). Pending means the alumnus hasn't answered "
               "yet; give them time. A request can't be re-sent to the same person, so if it was declined, try "
               "another recommended mentor or ask your question in the Forum."},
    {"id": "respond", "who": ("alumni",), "title": "How do I answer connection requests?",
     "keywords": ["request", "requests", "accept", "decline", "new badge", "connection", "student wants"],
     "answer": "The \"new\" badge on Connections shows unanswered requests. Open Connections (/connections/), read "
               "the student's note and press Accept (opens a private chat) or Decline."},
    {"id": "messages", "who": ("student", "alumni"), "title": "How do private messages work?",
     "keywords": ["message", "messages", "chat", "private", "conversation", "dm"],
     "answer": "Messages open only after the alumnus accepts a request. Open Connections (/connections/), choose "
               "the accepted connection and write (up to 2000 characters); new messages appear instantly. Only "
               "the two of you can read it; not even admins can."},
    {"id": "ask", "who": ("student",), "title": "How do I ask a question in the forum?",
     "keywords": ["ask", "question", "post", "forum", "new question", "ask alumni"],
     "answer": "Go to /forum/ask, write a clear question (up to 160 characters), pick a topic and add details. "
               "Alumni see it and can answer. Don't share phone numbers or personal details."},
    {"id": "follow-up", "who": ("student",), "title": "Can I reply in the forum?",
     "keywords": ["reply", "follow up", "follow-up", "respond", "comment", "answer my question"],
     "answer": "Students can post follow-ups on their own questions only. Open your question from the Forum and "
               "use the reply box at the bottom. Alumni can reply to any question."},
    {"id": "answer", "who": ("alumni",), "title": "How do I help students / answer questions?",
     "keywords": ["answer", "help students", "reply", "unanswered", "forum", "contribute"],
     "answer": "Open the Forum (/forum/); it starts on Unanswered questions so you see where help is needed. "
               "Open a question and post your reply. Also tick \"Open to mentoring\" on My profile so students "
               "can find you as a mentor."},
    {"id": "forum-filters", "who": ("student", "alumni", "admin"), "title": "Forum topics and Unanswered",
     "keywords": ["topic", "topics", "unanswered", "filter forum", "categories"],
     "answer": "Topics: Careers, Higher studies, Internships, Placements, Projects, Other. \"Unanswered\" means no "
               "alumni has replied yet (student follow-ups don't count). Use the Show and Topic filters on /forum/."},
    {"id": "hidden", "who": SIGNED_IN, "title": "A question or reply disappeared",
     "keywords": ["disappeared", "hidden", "removed", "deleted", "missing", "can't find my question"],
     "answer": "The admin can hide questions or replies that break the rules; hidden items are not shown to "
               "members. Ask the site admin if you think it was a mistake."},
    {"id": "linkedin", "who": ("alumni",), "title": "How do I add or show my LinkedIn?",
     "keywords": ["linkedin", "link", "show linkedin", "social"],
     "answer": "On My profile add a link like https://www.linkedin.com/in/your-name and tick \"Let students "
               "connect with me on LinkedIn\". If unticked, students don't see the link."},
    {"id": "linkedin-student", "who": ("student",), "title": "Why can't I see an alumnus's LinkedIn?",
     "keywords": ["linkedin", "no linkedin", "link missing"],
     "answer": "Alumni choose whether to show their LinkedIn link. If it's not on their profile, send a "
               "connection request instead and message them after they accept."},
    {"id": "mentoring-flag", "who": ("alumni",), "title": "What does Open to mentoring do?",
     "keywords": ["open to mentoring", "mentoring", "mentor", "mentor students", "recommended"],
     "answer": "Ticking \"Open to mentoring\" on My profile shows a badge, lets students filter for you, and "
               "raises your chance of being recommended as a mentor. Keep your job title and skills up to date too."},
    {"id": "form-expired", "who": None, "title": "\"The form expired\" error",
     "keywords": ["expired", "form expired", "error 400", "bad request", "try again", "error"],
     "answer": "That's a security check on forms. Go back, reload the page (so it gets a fresh form) and submit "
               "again. It can happen after the page was open a long time or the server restarted."},
    {"id": "page-not-found", "who": None, "title": "Page not found / no access",
     "keywords": ["404", "not found", "403", "no access", "access denied", "forbidden"],
     "answer": "\"Not found\" means the item doesn't exist or isn't visible to you (e.g. hidden or unapproved). "
               "\"No access\" means that page is for another role, e.g. only students can ask questions and "
               "only admins see the dashboard."},
    {"id": "sign-out", "who": MEMBERS, "title": "How do I sign out?",
     "keywords": ["sign out", "log out", "logout", "signout"],
     "answer": "Press Sign out at the top right of any page."},
    {"id": "privacy", "who": None, "title": "Who can see my information?",
     "keywords": ["privacy", "private", "who can see", "visible", "data", "email shown", "safe", "security"],
     "answer": "Emails are never shown to other members. Approved alumni profiles are visible to signed-in members; "
               "student profiles are not listed. Private messages are visible only to the two people in the "
               "connection. Buddy sends your messages and the profile details it looks up to the AI service shown under the chat box (Google Gemini, OpenAI, or a model on the host computer) to answer."},
    {"id": "admin-approve", "who": ("admin",), "title": "How do I approve new accounts?",
     "keywords": ["approve", "approval", "pending", "new accounts", "reject", "sign-ups", "signups", "waiting"],
     "answer": "Open the Dashboard (/admin/) to see accounts waiting for approval and press Approve or Reject. "
               "Ask me \"Who is waiting for approval?\" for the current list."},
    {"id": "admin-members", "who": ("admin",), "title": "How do I manage members?",
     "keywords": ["members", "edit member", "deactivate", "activate", "manage users", "users"],
     "answer": "Members (/admin/members) lists everyone. Edit a member's details there, or deactivate/activate an "
               "account (deactivated accounts can't sign in)."},
    {"id": "admin-departments", "who": ("admin",), "title": "How do I manage departments?",
     "keywords": ["department", "departments", "add department"],
     "answer": "Open Departments (/admin/departments) to add departments; members pick them on My profile."},
    {"id": "admin-forum", "who": ("admin",), "title": "How do I moderate the forum?",
     "keywords": ["moderate", "hide", "unhide", "inappropriate", "spam", "remove question"],
     "answer": "Open the question in the Forum and use Hide/Unhide on the question or on a single reply. Hidden "
               "items stay visible to you, marked as hidden."},
    {"id": "admin-ml", "who": ("admin",), "title": "Where do I check the ML models?",
     "keywords": ["ml", "model", "drift", "retrain", "ml health", "machine learning"],
     "answer": "ML health (/admin/ml) shows the live career-path and mentor-match models, drift reports and "
               "buttons to run drift checks or retraining."},
    {"id": "buddy", "who": None, "title": "What can Buddy do?",
     "keywords": ["buddy", "who are you", "what can you do", "help", "bot", "assistant"],
     "answer": "I answer questions about how this site works and help fix common problems. Signed in, I can also "
               "review your profile; students can ask me for their career path and mentor matches; admins can "
               "ask who is waiting for approval. I can't change anything for you, but I'll point you to the right page."},
]

STOPWORDS = set("a an the i me my we our you your is are am be do does did to of in on for and or how what why "
                "where when can could should would will it this that with at as by from it's i'm".split())


def tokens(text):
    return re.findall(r"[a-z0-9%']+", text.lower().replace("\u2019", "'"))


def words(text):
    return {word for word in tokens(text) if word not in STOPWORDS}


def search(question, audience, limit=3):
    """Best-matching topics for this audience (None = any audience), best first."""
    text = f" {' '.join(tokens(question))} "
    asked = words(question)
    scored = []
    for topic in TOPICS:
        if audience is not None and topic["who"] is not None and audience not in topic["who"]:
            continue
        if audience is None and topic["who"] == ("admin",):
            continue
        phrases = [" ".join(tokens(keyword)) for keyword in topic["keywords"]]
        score = sum(3 if " " in phrase else 2 for phrase in phrases if phrase and f" {phrase} " in text)
        score += len(asked & words(topic["title"]))
        if score >= 2:
            scored.append((score, topic))
    scored.sort(key=lambda item: -item[0])
    return [topic for _, topic in scored[:limit]]
