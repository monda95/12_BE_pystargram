from .base import *

DEBUG = True

ALLOWED_HOSTS = ['15.164.230.64','127.0.0.1']


DATABASES = {
    "default" : {
        "ENGINE" : "django.db.backends.postgresql_psycopg2",
        "NAME" : SECRET["db"]['name'],
        "USER" : SECRET["db"]['user'],
        "PASSWORD" : SECRET["db"]['password'],
        "HOST" : SECRET["db"]['host'],
        "PORT" : '5432',
    }
}