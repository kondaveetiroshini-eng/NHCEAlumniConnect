"""Temporary live check of the running app (delete after use)."""
import re

import httpx

with httpx.Client(base_url="http://127.0.0.1:5000", timeout=30) as client:
    form = client.get("/student/login").text
    token = re.search(r'name="csrf_token" type="hidden" value="([^"]+)"', form).group(1)
    client.post("/student/login", data={"csrf_token": token, "email": "sample.student2@example.com",
                                         "password": "Sample-1v07BeAr"})
    page = client.get("/alumni-directory/").text
    main_list = page.split('aria-label="Alumni"')[1]
    print(re.findall(r'>([^<]+)</a></h2>.*?(?:(\d+)% match|</article>)', main_list, re.S))
