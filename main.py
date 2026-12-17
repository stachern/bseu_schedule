#!/usr/bin/env python
# -*- coding: utf-8 -*-
#
# advanced bseu.by schedule parser
#
import os
from types import SimpleNamespace

from urllib.parse import urlencode
import logging

from secrets_loader import get_secret_or_env

from google.appengine.api import users, wrap_wsgi_app
import requests

import sentry_sdk
from flask import Flask, render_template, render_template_string, request, redirect

from gaesessions import get_current_session
from models import Student, PermanentLinks
from models import add_permalink_and_get_key, create_or_update_student
import settings
from markupsafe import escape
from utils import mailer, bseu_schedule
from utils.helpers import _flash, is_localdev

# Import handlers defined in the corresponding Blueprints
from auth import auth_handlers
from events_calendar import import_handlers
from tasks import task_handlers

from gaesessions import SessionMiddleware

# Fall back to default value in development.
COOKIE_KEY = get_secret_or_env(
    'COOKIE_KEY',
    default='90708c2ad0bf64b575703316bb9dfd498fa3a5c82a107ca0dccec13c35538b26'
)

# Encouraged to only be loaded in production.
SENTRY_DSN = get_secret_or_env('SENTRY_DSN')

if SENTRY_DSN:
    sentry_sdk.init(
        dsn=SENTRY_DSN,
        environment='development' if is_localdev() else 'production',

        # Set traces_sample_rate to 1.0 to capture 100% of transactions for Tracing.
        # Adjust this value in production
        traces_sample_rate=1.0,

        # Add data like request headers and IP for users,
        # see https://docs.sentry.io/platforms/python/data-management/data-collected/ for more info
        send_default_pii=True,
    )

app = Flask(__name__)
app.wsgi_app = SessionMiddleware(app.wsgi_app, cookie_key=COOKIE_KEY)
# TODO: Include recording.appstats_wsgi_middleware if possible.
app.wsgi_app = wrap_wsgi_app(app.wsgi_app)

# Register blueprints, so that any route matching what's defined there
# will get routed to them
app.register_blueprint(auth_handlers)
app.register_blueprint(import_handlers)
app.register_blueprint(task_handlers)

def _get_app_version():
    return os.environ['GAE_VERSION']


def _get_common_context():
    session = get_current_session()
    user = users.get_current_user()
    context = {'app_url': settings.APP_URL,
               'faculty_list': settings.BSEU_FACULTY_LIST,
               'user': user,
               'app_version': _get_app_version()}
    if 'messages' in session:
        context['messages'] = session['messages']
        del session['messages']
    if user:
        context['logout_url'] = users.create_logout_url('/')
    else:
        context['login_url'] = users.create_login_url('/')
    return context


def _schedule_query(faculty, group, course, form):
    return settings.SCHEDULE_VIEW_ARGS % (faculty, group, course, form)


def get_anonymous_context():
    context = _get_common_context()
    return context


def get_user_context():
    session = get_current_session()
    context = _get_common_context()

    student = Student.all().filter("student =", users.get_current_user()).order("-lastrun").get()

    if student:
        context['student'] = student
        context['link_key'] = add_permalink_and_get_key(student.group,
                                                        student.faculty,
                                                        student.form,
                                                        student.course)
        # replace to apply table styles
        context['schedule'] = {'week': bseu_schedule.fetch_and_show_week(student)}
        context['schedule_query'] = _schedule_query(
            student.faculty, student.group, student.course, student.form)

    if 'calendars' in session:
        context['calendar'] = {'picker': session['calendars']}
        del session['calendars']

    return context


def send_comment(comment_text):
    logging.debug("comment from user: %s" % comment_text)
    if not comment_text is None and not comment_text == '':
        user = users.get_current_user()
        mailer.send(sender=user.email(),
                    recipient=settings.COMMENT_NOTIFICATION_RECIPIENT,
                    subject=settings.COMMENT_NOTIFICATION_SUBJECT,
                    message=comment_text)


@app.route('/schedule')
@app.route('/scheduleapi') # legacy
def schedule():
    context = get_anonymous_context()
    try:
        args = request.args
        context['link_key'] = add_permalink_and_get_key(form=args.get('form', type=int),
                                                        course=args.get('course', type=int),
                                                        group=args.get('group', type=int),
                                                        faculty=args.get('faculty', type=int))
    except ValueError:
        return redirect('/')
    else:
        links = PermanentLinks.get(context['link_key'])
        context['schedule'] = {'week': bseu_schedule.fetch_and_show_week(links)}
        context['schedule_query'] = _schedule_query(
            links.faculty, links.group, links.course, links.form)
        return render_template('html/main.html', **context)


@app.get('/schedule/semester')
def schedule_semester():
    try:
        faculty = request.args.get('faculty', type=int)
        course = request.args.get('course', type=int)
        group = request.args.get('group', type=int)
        form = request.args.get('form', type=int)
        if None in (faculty, course, group, form):
            return '', 400
        schedule = SimpleNamespace(
            faculty=faculty, course=course, group=group, form=form)
    except ValueError:
        return '', 400
    return bseu_schedule.fetch_and_show_semester(schedule)


@app.get('/')
def root():
    return render_template("html/main.html", **get_user_context())

@app.post('/')
def find_or_update_current_user_schedule():
    user = users.get_current_user()
    if user:
        # Update current user's schedule on form submit
        create_or_update_student(user, request)
        # return render_template("html/main.html", **get_user_context())
        return redirect('/')

    # Find a schedule
    try:
        #user is anonymous
        form = request.form
        key = add_permalink_and_get_key(form=form.get('form', type=int),
                                        course=form.get('course', type=int),
                                        group=form.get('group', type=int),
                                        faculty=form.get('faculty', type=int))
        return redirect('/link/' + key)
    except ValueError:
        return redirect('/')


@app.route('/edit')
def edit_page():
    context = get_user_context()
    context['action'] = 'edit'
    return render_template("html/main.html", **context)


def _proxy_int_arg(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _proxy_query_valid(args):
    if 'form' in args:
        form = _proxy_int_arg(args.get('form'))
        if form is not None and form < settings.PROXY_MIN_FORM:
            return False
    if 'course' in args:
        course = _proxy_int_arg(args.get('course'))
        if course is not None and (
                course < settings.PROXY_MIN_COURSE or course > settings.PROXY_MAX_COURSE):
            return False
    return True


def _proxy_forward_dat(args):
    return {key: args.get(key) for key in settings.PROXY_FORWARD_QUERY_KEYS if key in args}


@app.route('/proxy')
def ajax_proxy():
    args = request.args
    if "__act" not in args:
        return 'Bad Request Error', 400
    if not _proxy_query_valid(args):
        return 'Bad Request Error', 400
    dat = _proxy_forward_dat(args)
    if bseu_schedule.is_bseu_marked_down():
        _flash(u"Сайт расписания БГЭУ перегружен или недоступен, попробуйте позже.")
        return {"error": "bseu_down"}
    try:
        result = requests.post(settings.BSEU_SCHEDULE_URL,
                               data=urlencode(dat),
                               headers=settings.HEADERS,
                               timeout=(settings.CONNECT_TIMEOUT_SECONDS, settings.READ_TIMEOUT_SECONDS))
        if not result.ok:
            if result.status_code >= 500:
                bseu_schedule.mark_bseu_down()
            logging.warning(f"[ajax_proxy] {settings.BSEU_SCHEDULE_URL} returned {result.status_code}")
            _flash(u"Сайт расписания БГЭУ перегружен или недоступен, попробуйте позже.")
            return {"error": "bseu_down"}
        try:
            body = result.content.decode("utf-8")
        except UnicodeDecodeError:
            logging.warning("[ajax_proxy] upstream response is not valid UTF-8")
            return 'Bad Request Error', 400
        return render_template_string(body)
    except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as e:
        bseu_schedule.mark_bseu_down()
        url = settings.BSEU_SCHEDULE_URL
        logging.warning(f"[ajax_proxy] {url} is currently unresponsive: {e}")
        _flash(u"Сайт расписания БГЭУ перегружен или недоступен, попробуйте позже.")
        return {"error": "bseu_down"}

@app.route('/help')
def help():
    return render_template('html/help.html', **get_user_context())

@app.post('/comment')
def comment():
    send_comment(request.form['comment'])
    _flash(u"Комментарий успешно отправлен!")
    return ""

@app.route('/link/<key>')
def resolve_link(key):
    link = PermanentLinks.get(escape(key))
    if link is None:
        _flash(u"Ваша ссылка недействительна или ведет на устаревшее расписание, которое более недоступно.")
        return redirect('/')

    return redirect('/schedule?%s' % (settings.SCHEDULE_VIEW_ARGS % (
        link.faculty, link.group, link.course, link.form
    )))

@app.get('/health')
def health():
    return 'ok', 200

@app.route('/privacy')
def privacy():
    return render_template('html/privacy.html', **get_user_context())

@app.route('/disclosure')
def disclosure():
    return render_template('html/disclosure.html', **get_user_context())
