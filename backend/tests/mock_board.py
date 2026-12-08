"""A tiny stand-in for ATS application forms, so form tests never touch real employers."""

import socket
import threading
import time
from typing import Any

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse

app = FastAPI()
submissions: list[dict[str, Any]] = []
visits: dict[str, int] = {}

PAGE = """<!DOCTYPE html><html><head><title>Apply – Acme Labs</title></head><body>
<h1>Backend Developer Intern</h1>{extra}
<form method="post" enctype="multipart/form-data">{fields}
<button type="submit">Submit application</button></form></body></html>"""

BASIC = """
<div><label for="resume">Resume/CV ✱</label><input type="file" id="resume" name="resume" required></div>
<div><label>Full name ✱<input type="text" name="name" required></label></div>
<div><label for="email">Email ✱</label><input type="email" id="email" name="email" required></div>
<div><label for="phone">Phone</label><input type="tel" id="phone" name="phone"></div>
<div><label for="li">LinkedIn URL</label><input type="text" id="li" name="urls[LinkedIn]"></div>
<div><label for="deg">Degree ✱</label><select id="deg" name="degree" required>
  <option value="">Select...</option><option>Bachelor's degree</option><option>Master's degree</option></select></div>
<fieldset><legend>What is the duration of internship you are available for? ✱</legend>
  <label><input type="radio" name="duration" value="3" required> 3 Months</label>
  <label><input type="radio" name="duration" value="6"> 6 Months</label></fieldset>
<div><label><input type="checkbox" name="consent" value="yes" required> I agree to the privacy policy ✱</label></div>
"""

QUESTIONS = (
    BASIC
    + """
<div class="question"><div class="label">Why do you want to join Acme? ✱</div><textarea name="why" required></textarea></div>
<div><label for="auth">Are you authorized to work in India? ✱</label><select id="auth" name="auth" required>
  <option value="">Select...</option><option>Yes</option><option>No</option></select></div>
<div><label for="gender">Gender</label><select id="gender" name="gender">
  <option value="">Select...</option><option>Female</option><option>Male</option><option>Prefer not to say</option></select></div>
"""
)


# Shaped like a job site's own apply form: a cover letter box under a question, an
# availability choice and the employer's questions. No resume upload, no contact fields.
LETTER_FORM = """
<div class="form-group"><h4>Cover letter</h4><p>Why should you be hired for this role?</p>
  {letter}</div>
<fieldset><legend>Confirm your availability</legend>
  <label><input type="radio" name="availability" value="1"> Yes, I am available to join immediately</label>
  <label><input type="radio" name="availability" value="2"> No (Please specify your availability)</label></fieldset>
<div class="form-group"><label for="q1">Describe a project you built with Django.</label>
  <textarea id="q1" name="q1"></textarea></div>
<div class="form-group"><label for="q2">Which tool do you use for version control?</label>
  <textarea id="q2" name="q2"></textarea></div>
<div class="form-group"><label for="q3">Your portfolio link</label>
  <input id="q3" name="q3" value="https://my.site"></div>
"""


def _form(fields: str, extra: str = "") -> HTMLResponse:
    return HTMLResponse(PAGE.format(fields=fields, extra=extra))


@app.get("/{board}/simple")
async def simple(board: str) -> HTMLResponse:
    return _form(BASIC)


@app.get("/{board}/questions")
async def questions(board: str) -> HTMLResponse:
    return _form(QUESTIONS)


@app.get("/{board}/letter")
async def letter(board: str) -> HTMLResponse:
    return _form(LETTER_FORM.format(letter='<textarea name="cover_letter"></textarea>'))


@app.get("/{board}/editor")
async def editor(board: str) -> HTMLResponse:
    # A rich-text editor instead of a textarea, as some sites use for the letter.
    return _form(LETTER_FORM.format(letter='<div class="ql-editor" contenteditable="true"></div>'))


@app.get("/{board}/captcha")
async def captcha(board: str) -> HTMLResponse:
    return _form(BASIC, '<div class="g-recaptcha" data-sitekey="test-key"></div>')


@app.get("/{board}/login")
async def login(board: str) -> HTMLResponse:
    return _form('<label for="pw">Password</label><input type="password" id="pw" name="pw">')


@app.get("/{board}/changing")
async def changing(board: str) -> HTMLResponse:
    visits[board] = visits.get(board, 0) + 1
    extra = '<div><label for="x">Notice period ✱</label><input id="x" name="x" required></div>'
    return _form(BASIC + (extra if visits[board] > 1 else ""))


@app.get("/{board}/reject")
async def reject_form(board: str) -> HTMLResponse:
    return _form(BASIC)


@app.post("/{board}/{kind}")
async def submit(board: str, kind: str, request: Request) -> HTMLResponse:
    form = await request.form()
    data = {k: (v.filename if hasattr(v, "filename") else v) for k, v in form.multi_items()}
    if kind == "reject":
        return _form(
            BASIC.replace('name="email"', 'name="email" aria-invalid="true"'),
            '<p role="alert">Please use your university email address.</p>',
        )
    submissions.append({"board": board, "kind": kind, **data})
    return HTMLResponse("<h1>Thank you for applying!</h1><p>We've received your application.</p>")


class Server:
    def __init__(self) -> None:
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        self.port = sock.getsockname()[1]
        sock.close()
        config = uvicorn.Config(app, host="127.0.0.1", port=self.port, log_level="warning")
        self.server = uvicorn.Server(config)
        self.thread = threading.Thread(target=self.server.run, daemon=True)

    def __enter__(self) -> "Server":
        self.thread.start()
        while not self.server.started:
            time.sleep(0.05)
        return self

    def __exit__(self, *exc: object) -> None:
        self.server.should_exit = True
        self.thread.join(timeout=5)

    def url(self, path: str) -> str:
        return f"http://127.0.0.1:{self.port}{path}"
