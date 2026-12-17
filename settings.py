#!/usr/bin/env python
# -*- coding: utf-8 -*-

APP_URL = 'https://bseu-api.appspot.com'

AUTO_IMPORT_QUEUE = 'create-events-auto-import'
LOCATION = 'us-central1'
PROJECT_ID = 'bseu-api'

HEADERS = {'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
           'User-Agent': 'Mozilla/5.0 (Windows NT 6.1; rv:11.0) Gecko/20100101 Firefox/11.0'}

BSEU_SCHEDULE_URL = 'https://bseu.by/schedule/'
BSEU_WEEK_PERIOD = 2
BSEU_SEMESTER_PERIOD = 3
BSEU_FACULTY_LIST = [
    ("18", u"ВШУБ"),
    ("531", u"ИПК и ПЭК (в)"),
    ("129", u"Магистр."),
    ("432", u"СЭФ"),
    ("12", u"УЭФ"),
    ("14", u"ФКТИ"),
    ("263", u"ФМБК"),
    ("13", u"ФМк"),
    ("7", u"ФМЭО"),
    ("2", u"ФП"),
    ("8", u"ФФБД"),
    ("534", u"ФЦЭ"),
    ("11", u"ФЭМ")
]

CONNECT_TIMEOUT_SECONDS = 5
READ_TIMEOUT_SECONDS = 15

BSEU_DOWN_KEY = 'bseu_schedule:unavailable'
BSEU_DOWN_TTL_SECONDS = 90

ACTION_ID = '__id.25.main.inpFldsA.GetSchedule__sp.7.results__fp.4.main'

PROXY_FORWARD_QUERY_KEYS = frozenset({'__act', 'faculty', 'form', 'course'})
PROXY_MIN_FORM = 10
PROXY_MIN_COURSE = 1
PROXY_MAX_COURSE = 6

SCHEDULE_VIEW_ARGS = 'faculty=%s&group=%s&course=%s&form=%s'

COMMENT_NOTIFICATION_SUBJECT = "New comment for Scheduler+"

COMMENT_NOTIFICATION_RECIPIENT = "ib5v17e59@mozmail.com"

# https://developers.google.com/identity/protocols/oauth2/web-server#python
OAUTH2_SCOPES = [
    'https://www.googleapis.com/auth/calendar.readonly',
    'https://www.googleapis.com/auth/calendar.events'
]

OAUTH2_CONFIG = {
    'project_id': 'bseu-api',
    'auth_uri': 'https://accounts.google.com/o/oauth2/auth',
    'token_uri': 'https://oauth2.googleapis.com/token',
    'auth_provider_x509_cert_url': 'https://www.googleapis.com/oauth2/v1/certs',
    'redirect_uris': ['http://localhost:8080/calendar_auth', 'https://bseu-api.appspot.com/calendar_auth'],
    'javascript_origins': ['https://bseu-api.appspot.com','http://localhost:8080']
}
