"""SupportDesk: a small, self-hosted customer support workspace."""
import hashlib
import os
import re
import secrets
import sqlite3
import time
from datetime import datetime, timedelta, timezone
from functools import wraps
from pathlib import Path

from flask import Flask, abort, g, jsonify, redirect, render_template, request, session
from werkzeug.exceptions import HTTPException
from werkzeug.security import check_password_hash, generate_password_hash

BASE = Path(__file__).parent
SCHEMA = """
CREATE TABLE IF NOT EXISTS workspaces(id INTEGER PRIMARY KEY, name TEXT NOT NULL, portal_key TEXT UNIQUE NOT NULL);
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, workspace_id INTEGER NOT NULL REFERENCES workspaces(id), name TEXT NOT NULL, email TEXT UNIQUE NOT NULL, password TEXT NOT NULL, role TEXT NOT NULL CHECK(role IN ('owner','agent')));
CREATE TABLE IF NOT EXISTS customers(id INTEGER PRIMARY KEY, workspace_id INTEGER NOT NULL REFERENCES workspaces(id), name TEXT NOT NULL, email TEXT NOT NULL, company TEXT NOT NULL DEFAULT '', UNIQUE(workspace_id,email));
CREATE TABLE IF NOT EXISTS tickets(id INTEGER PRIMARY KEY, workspace_id INTEGER NOT NULL REFERENCES workspaces(id), customer_id INTEGER NOT NULL REFERENCES customers(id), subject TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'open' CHECK(status IN ('open','pending','resolved')), priority TEXT NOT NULL DEFAULT 'normal' CHECK(priority IN ('low','normal','high','urgent')), assignee_id INTEGER REFERENCES users(id), portal_token TEXT UNIQUE NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL, resolved_at TEXT);
CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY, ticket_id INTEGER NOT NULL REFERENCES tickets(id), author TEXT NOT NULL, kind TEXT NOT NULL CHECK(kind IN ('customer','reply','note','event')), body TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS invites(token TEXT PRIMARY KEY, workspace_id INTEGER NOT NULL REFERENCES workspaces(id), expires_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS attempts(key TEXT NOT NULL, created_at REAL NOT NULL);
CREATE INDEX IF NOT EXISTS tickets_workspace ON tickets(workspace_id,updated_at);
CREATE INDEX IF NOT EXISTS messages_ticket ON messages(ticket_id,id);
CREATE INDEX IF NOT EXISTS attempts_key ON attempts(key,created_at);
"""


def now():
    return datetime.now(timezone.utc).isoformat()


def create_app(config=None):
    app = Flask(__name__)
    instance = Path(os.environ.get('SUPPORTDESK_DATA', BASE / 'instance'))
    instance.mkdir(parents=True, exist_ok=True)
    secret = os.environ.get('SECRET_KEY')
    if not secret:
        secret_file = instance / '.secret'
        try:
            with secret_file.open('x') as file:
                os.chmod(secret_file, 0o600)
                file.write(secrets.token_hex(32))
        except FileExistsError:
            pass
        secret = secret_file.read_text()
    app.config.update(SECRET_KEY=secret, DATABASE=str(instance / 'supportdesk.db'),
                      SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax',
                      SESSION_COOKIE_SECURE=os.environ.get('COOKIE_SECURE') == '1',
                      PERMANENT_SESSION_LIFETIME=timedelta(hours=12), MAX_CONTENT_LENGTH=65536,
                      DEMO_MODE=os.environ.get('DEMO_MODE') == '1')
    if config:
        app.config.update(config)

    def db():
        if 'db' not in g:
            g.db = sqlite3.connect(app.config['DATABASE'], timeout=15)
            g.db.row_factory = sqlite3.Row
            g.db.execute('PRAGMA foreign_keys=ON')
        return g.db

    @app.teardown_appcontext
    def close_db(_error):
        if 'db' in g:
            g.db.close()

    with app.app_context():
        db().executescript(SCHEMA)
        db().execute('PRAGMA journal_mode=WAL')
        db().commit()

    def row(sql, values=()):
        result = db().execute(sql, values).fetchone()
        return dict(result) if result else None

    def rows(sql, values=()):
        return [dict(record) for record in db().execute(sql, values)]

    def body():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            abort(400, 'Send a JSON object.')
        return data

    def text(data, key, maximum=200, minimum=1):
        value = data.get(key, '')
        if not isinstance(value, str) or not minimum <= len(value.strip()) <= maximum:
            abort(400, f'{key.replace("_", " ").capitalize()} must contain {minimum}–{maximum} characters.')
        return value.strip()

    def email(data):
        value = text(data, 'email', 254).lower()
        if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', value):
            abort(400, 'Enter a valid email address.')
        return value

    def password(data):
        value = data.get('password')
        if not isinstance(value, str) or not 12 <= len(value) <= 128:
            abort(400, 'Use a password between 12 and 128 characters.')
        return value

    def limit(key, maximum=10):
        cutoff = time.time() - 900
        key = hashlib.sha256(key.encode()).hexdigest()
        db().execute('DELETE FROM attempts WHERE created_at < ?', (cutoff,))
        count = db().execute('SELECT COUNT(*) FROM attempts WHERE key=?', (key,)).fetchone()[0]
        if count >= maximum:
            abort(429, 'Too many attempts. Try again in 15 minutes.')
        db().execute('INSERT INTO attempts VALUES (?,?)', (key, time.time()))
        db().commit()

    @app.before_request
    def security():
        session.setdefault('csrf', secrets.token_urlsafe(32))
        g.user = row('SELECT id,workspace_id,name,email,role FROM users WHERE id=?', (session.get('user_id'),))
        if request.method not in ('GET', 'HEAD', 'OPTIONS'):
            if not secrets.compare_digest(request.headers.get('X-CSRF-Token', ''), session['csrf']):
                abort(403, 'Session expired. Refresh this page and try again.')

    @app.after_request
    def headers(response):
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['Referrer-Policy'] = 'same-origin'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['Content-Security-Policy'] = "default-src 'self'; style-src 'self'; script-src 'self'; font-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
        if request.path.startswith('/api/') or request.path.startswith('/portal/') or request.path == '/':
            response.headers['Cache-Control'] = 'no-store'
        return response

    @app.errorhandler(HTTPException)
    def error(exc):
        return jsonify(error=exc.description), exc.code

    def authenticated(function):
        @wraps(function)
        def wrapped(*args, **kwargs):
            if not g.user:
                abort(401, 'Sign in to continue.')
            return function(*args, **kwargs)
        return wrapped

    def owner():
        if g.user['role'] != 'owner':
            abort(403, 'Only the workspace owner can do that.')

    def ticket_or_404(ticket_id):
        ticket = row('SELECT t.*,c.name customer_name,c.email customer_email,c.company FROM tickets t JOIN customers c ON c.id=t.customer_id WHERE t.id=? AND t.workspace_id=?', (ticket_id, g.user['workspace_id']))
        if not ticket:
            abort(404, 'Ticket not found.')
        return ticket

    def add_message(ticket_id, author, kind, message):
        db().execute('INSERT INTO messages(ticket_id,author,kind,body,created_at) VALUES (?,?,?,?,?)',
                     (ticket_id, author, kind, message, now()))
        db().execute('UPDATE tickets SET updated_at=? WHERE id=?', (now(), ticket_id))

    def create_customer(workspace_id, data):
        address = email(data)
        existing = row('SELECT * FROM customers WHERE workspace_id=? AND email=?', (workspace_id, address))
        if existing:
            return existing['id']
        return db().execute('INSERT INTO customers(workspace_id,name,email,company) VALUES (?,?,?,?)',
                            (workspace_id, text(data, 'name', 100), address, text(data, 'company', 150, 0))).lastrowid

    def create_ticket(workspace_id, customer_id, data):
        subject = text(data, 'subject', 160)
        message = text(data, 'message', 10000)
        priority = data.get('priority', 'normal')
        if priority not in ('low', 'normal', 'high', 'urgent'):
            abort(400, 'Unknown priority.')
        cursor = db().execute('INSERT INTO tickets(workspace_id,customer_id,subject,priority,portal_token,created_at,updated_at) VALUES (?,?,?,?,?,?,?)',
                             (workspace_id, customer_id, subject, priority, secrets.token_urlsafe(32), now(), now()))
        customer = row('SELECT name FROM customers WHERE id=?', (customer_id,))
        add_message(cursor.lastrowid, customer['name'], 'customer', message)
        return cursor.lastrowid

    @app.get('/')
    def index():
        return render_template('index.html')

    @app.get('/health')
    def health():
        db().execute('SELECT 1')
        return jsonify(status='ok')

    @app.get('/api/session')
    def get_session():
        workspace = row('SELECT * FROM workspaces WHERE id=?', (g.user['workspace_id'],)) if g.user else None
        return jsonify(user=g.user, workspace=workspace, csrf=session['csrf'])

    @app.post('/api/register')
    def register():
        limit('register:' + request.remote_addr, 5)
        data = body()
        name, address, secret = text(data, 'name', 100), email(data), password(data)
        invitation = data.get('invite', '')
        with db():
            if invitation:
                invite = row('SELECT * FROM invites WHERE token=? AND expires_at>?', (invitation, now()))
                if not invite:
                    abort(400, 'This invitation is invalid or expired.')
                workspace_id, role = invite['workspace_id'], 'agent'
            else:
                workspace_id = db().execute('INSERT INTO workspaces(name,portal_key) VALUES (?,?)',
                                            (text(data, 'workspace', 100), secrets.token_urlsafe(24))).lastrowid
                role = 'owner'
            try:
                user_id = db().execute('INSERT INTO users(workspace_id,name,email,password,role) VALUES (?,?,?,?,?)',
                                       (workspace_id, name, address, generate_password_hash(secret), role)).lastrowid
            except sqlite3.IntegrityError:
                abort(409, 'This email is already registered. Sign in instead.')
            if invitation:
                db().execute('DELETE FROM invites WHERE token=?', (invitation,))
        session.clear()
        session.update(user_id=user_id, csrf=secrets.token_urlsafe(32))
        session.permanent = True
        return jsonify(ok=True), 201

    @app.post('/api/login')
    def login():
        data = body()
        address = email(data)
        limit('login:' + request.remote_addr + ':' + address)
        secret = data.get('password', '')
        if not isinstance(secret, str) or len(secret) > 128:
            abort(400, 'Invalid password.')
        user = row('SELECT * FROM users WHERE email=?', (address,))
        if not user or not check_password_hash(user['password'], secret):
            abort(401, 'Email or password is incorrect.')
        session.clear()
        session.update(user_id=user['id'], csrf=secrets.token_urlsafe(32))
        session.permanent = True
        return jsonify(ok=True)

    @app.post('/api/logout')
    def logout():
        session.clear()
        return jsonify(ok=True)

    @app.get('/api/data')
    @authenticated
    def all_data():
        workspace = g.user['workspace_id']
        return jsonify(
            tickets=rows('SELECT t.*,c.name customer_name,c.email customer_email,c.company,u.name assignee FROM tickets t JOIN customers c ON c.id=t.customer_id LEFT JOIN users u ON u.id=t.assignee_id WHERE t.workspace_id=? ORDER BY t.updated_at DESC,t.id DESC', (workspace,)),
            customers=rows('SELECT c.*,COUNT(t.id) ticket_count FROM customers c LEFT JOIN tickets t ON t.customer_id=c.id WHERE c.workspace_id=? GROUP BY c.id ORDER BY c.name', (workspace,)),
            team=rows('SELECT id,name,email,role FROM users WHERE workspace_id=? ORDER BY name', (workspace,)))

    @app.post('/api/customers')
    @authenticated
    def customer_create():
        with db():
            customer_id = create_customer(g.user['workspace_id'], body())
        return jsonify(id=customer_id), 201

    @app.post('/api/tickets')
    @authenticated
    def ticket_create():
        data = body()
        with db():
            customer = row('SELECT id FROM customers WHERE id=? AND workspace_id=?', (data.get('customer_id'), g.user['workspace_id']))
            if not customer:
                abort(400, 'Choose a customer in this workspace.')
            ticket_id = create_ticket(g.user['workspace_id'], customer['id'], data)
        return jsonify(id=ticket_id), 201

    @app.get('/api/tickets/<int:ticket_id>')
    @authenticated
    def ticket_detail(ticket_id):
        ticket = ticket_or_404(ticket_id)
        return jsonify(ticket=ticket, messages=rows('SELECT * FROM messages WHERE ticket_id=? ORDER BY id', (ticket_id,)))

    @app.patch('/api/tickets/<int:ticket_id>')
    @authenticated
    def ticket_update(ticket_id):
        ticket = ticket_or_404(ticket_id)
        data = body()
        allowed = {'status', 'priority', 'assignee_id'}
        if not data or set(data) - allowed:
            abort(400, 'Update status, priority, or assignee.')
        with db():
            for field, value in data.items():
                if field == 'status' and value not in ('open', 'pending', 'resolved'):
                    abort(400, 'Unknown status.')
                if field == 'priority' and value not in ('low', 'normal', 'high', 'urgent'):
                    abort(400, 'Unknown priority.')
                if field == 'assignee_id' and value is not None:
                    if not isinstance(value, int) or not row('SELECT id FROM users WHERE id=? AND workspace_id=?', (value, g.user['workspace_id'])):
                        abort(400, 'Choose an agent in this workspace.')
                if value == ticket[field]:
                    continue
                db().execute(f'UPDATE tickets SET {field}=? WHERE id=?', (value, ticket_id))
                if field == 'status':
                    db().execute('UPDATE tickets SET resolved_at=? WHERE id=?', (now() if value == 'resolved' else None, ticket_id))
                label = str(value)
                if field == 'assignee_id':
                    label = row('SELECT name FROM users WHERE id=?', (value,))['name'] if value else 'Unassigned'
                add_message(ticket_id, g.user['name'], 'event', f'{field.replace("_id", "").capitalize()} changed to {label}.')
        return jsonify(ok=True)

    @app.post('/api/tickets/<int:ticket_id>/messages')
    @authenticated
    def message_create(ticket_id):
        ticket_or_404(ticket_id)
        data = body()
        kind = data.get('kind', 'reply')
        if kind not in ('reply', 'note'):
            abort(400, 'Choose reply or internal note.')
        with db():
            add_message(ticket_id, g.user['name'], kind, text(data, 'body', 10000))
        return jsonify(ok=True), 201

    @app.patch('/api/workspace')
    @authenticated
    def workspace_update():
        owner()
        with db():
            db().execute('UPDATE workspaces SET name=? WHERE id=?', (text(body(), 'name', 100), g.user['workspace_id']))
        return jsonify(ok=True)

    @app.post('/api/invites')
    @authenticated
    def invite_create():
        owner()
        token = secrets.token_urlsafe(32)
        with db():
            db().execute('INSERT INTO invites VALUES (?,?,?)', (token, g.user['workspace_id'], (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()))
        return jsonify(token=token), 201

    @app.get('/portal/<key>')
    def portal_page(key):
        if not row('SELECT id FROM workspaces WHERE portal_key=?', (key,)):
            abort(404, 'Support portal not found.')
        return render_template('portal.html')

    @app.get('/portal/ticket/<token>')
    def portal_ticket_page(token):
        if not row('SELECT id FROM tickets WHERE portal_token=?', (token,)):
            abort(404, 'Ticket not found.')
        return render_template('portal.html')

    @app.get('/api/portal/<key>')
    def portal_info(key):
        workspace = row('SELECT name FROM workspaces WHERE portal_key=?', (key,))
        if not workspace:
            abort(404, 'Support portal not found.')
        return jsonify(workspace=workspace, csrf=session['csrf'])

    @app.post('/api/portal/<key>')
    def portal_submit(key):
        limit('portal:' + request.remote_addr, 20)
        workspace = row('SELECT id FROM workspaces WHERE portal_key=?', (key,))
        if not workspace:
            abort(404, 'Support portal not found.')
        data = body()
        with db():
            customer_id = create_customer(workspace['id'], data)
            ticket_id = create_ticket(workspace['id'], customer_id, data)
            token = row('SELECT portal_token FROM tickets WHERE id=?', (ticket_id,))['portal_token']
        return jsonify(token=token), 201

    @app.get('/api/portal/ticket/<token>')
    def portal_detail(token):
        ticket = row('SELECT id,subject,status,created_at FROM tickets WHERE portal_token=?', (token,))
        if not ticket:
            abort(404, 'Ticket not found.')
        messages = rows("SELECT author,kind,body,created_at FROM messages WHERE ticket_id=? AND kind IN ('customer','reply') ORDER BY id", (ticket['id'],))
        return jsonify(ticket=ticket, messages=messages, csrf=session['csrf'])

    @app.post('/api/portal/ticket/<token>')
    def portal_reply(token):
        limit('reply:' + request.remote_addr, 30)
        ticket = row('SELECT t.id,c.name FROM tickets t JOIN customers c ON c.id=t.customer_id WHERE portal_token=?', (token,))
        if not ticket:
            abort(404, 'Ticket not found.')
        with db():
            add_message(ticket['id'], ticket['name'], 'customer', text(body(), 'body', 10000))
            db().execute("UPDATE tickets SET status='open',resolved_at=NULL WHERE id=?", (ticket['id'],))
        return jsonify(ok=True), 201

    @app.get('/demo')
    def demo():
        if not app.config['DEMO_MODE']:
            abort(404)
        user = row("SELECT id FROM users WHERE email='maya@demo.supportdesk.local'")
        if not user:
            abort(404, 'Run seed_demo.py first.')
        session.clear()
        session.update(user_id=user['id'], csrf=secrets.token_urlsafe(32))
        return redirect('/')

    return app


app = create_app()

if __name__ == '__main__':
    app.run(host='127.0.0.1', port=int(os.environ.get('PORT', 5057)))
