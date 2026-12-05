def test_directory_lists_only_approved_active_alumni(client, make_user, login):
    make_user("alumni", full_name="Listed Alumni")
    make_user("alumni", full_name="Pending Alumni", approved=False)
    make_user("alumni", full_name="Inactive Alumni", active=False)
    make_user("student", full_name="Other Student")
    login(make_user("student"))
    page = client.get("/alumni-directory/").data
    assert b"Listed Alumni" in page
    for hidden in (b"Pending Alumni", b"Inactive Alumni", b"Other Student"):
        assert hidden not in page


def test_alumni_navigation_hides_find_alumni(client, make_user, login):
    login(make_user("alumni"))
    assert b"Find alumni" not in client.get("/feed/").data


def test_student_navigation_shows_find_alumni(client, make_user, login):
    login(make_user("student"))
    assert b"Find alumni" in client.get("/feed/").data


def test_student_profiles_are_not_viewable(client, make_user, login):
    other = make_user("student")
    login(make_user("student"))
    assert client.get(f"/alumni-directory/{other.id}").status_code == 404


def test_alumni_profile_shows_linkedin_link_safely(client, make_user, login):
    alumni = make_user("alumni", linkedin_url="https://www.linkedin.com/in/sample-person", show_linkedin=True)
    login(make_user("student"))
    page = client.get(f"/alumni-directory/{alumni.id}").get_data(as_text=True)
    assert 'href="https://www.linkedin.com/in/sample-person"' in page
    assert 'rel="noopener noreferrer"' in page
    assert alumni.email not in page


def test_linkedin_hidden_unless_alumni_allows_it(client, make_user, login):
    alumni = make_user("alumni", linkedin_url="https://www.linkedin.com/in/private-person")
    login(make_user("student"))
    page = client.get(f"/alumni-directory/{alumni.id}").get_data(as_text=True)
    assert "private-person" not in page and "not shared a LinkedIn profile" in page


def test_search_and_mentoring_filter(client, make_user, login):
    make_user("alumni", full_name="Data Person", skills="Python, SQL", open_to_mentoring=True)
    make_user("alumni", full_name="Design Person", skills="CAD")
    login(make_user("student"))
    assert b"Data Person" in client.get("/alumni-directory/?q=python").data
    assert b"Design Person" not in client.get("/alumni-directory/?q=python").data
    assert b"Design Person" not in client.get("/alumni-directory/?mentoring=1").data
