from flask import Blueprint


main = Blueprint("main", __name__)

from alumni_connect.main import routes