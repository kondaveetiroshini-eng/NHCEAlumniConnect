from flask import render_template

from alumni_connect.main import main


@main.get("/")
def landing():
    return render_template("landing.html")