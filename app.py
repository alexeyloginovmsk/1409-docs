import os, sqlite3, secrets, hmac, uuid
from pathlib import Path
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, abort, g, flash
from markupsafe import Markup, escape
import re
from werkzeug.security import generate_password_hash, check_password_hash
import click

app = Flask(__name__, instance_relative_config=True)
Path(app.instance_path).mkdir(exist_ok=True)
app.config.update(SECRET_KEY=os.environ.get('SECRET_KEY') or secrets.token_hex(32), DATABASE=os.environ.get('DATABASE', str(Path(app.instance_path)/'docs.sqlite')), MAX_CONTENT_LENGTH=1024*1024, SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax', SESSION_COOKIE_SECURE=os.getenv('HTTPS')=='1')
CATEGORIES = ('Общие документы','Учебный процесс','Ученический совет','Цифровые сервисы','Инструкции')
def db():
    if 'db' not in g:
        g.db=sqlite3.connect(app.config['DATABASE']); g.db.row_factory=sqlite3.Row
    return g.db
@app.teardown_appcontext
def close(error):
    if 'db' in g: g.db.close()
def init():
    db().executescript('''CREATE TABLE IF NOT EXISTS admins (username TEXT PRIMARY KEY, password TEXT NOT NULL); CREATE TABLE IF NOT EXISTS docs (id TEXT PRIMARY KEY, title TEXT NOT NULL, category TEXT NOT NULL, summary TEXT NOT NULL, body TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('draft','published')), updated TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);'''); db().commit()
with app.app_context(): init()
@app.cli.command('create-admin')
@click.argument('username')
@click.password_option()
def create_admin(username,password):
    if len(password) < 12:
        raise click.ClickException('Минимум 12 символов')
    try:
        db().execute('INSERT INTO admins VALUES (?,?)', (username, generate_password_hash(password, method='pbkdf2:sha256:1000000')))
        db().commit()
    except sqlite3.IntegrityError:
        raise click.ClickException('Администратор уже существует')
    click.echo('Администратор создан')
@app.template_filter('document_body')
def document_body(body):
    # Escape user input before applying a deliberately limited formatting syntax.
    def inline(value):
        return re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', str(escape(value)))
    result = []
    for line in body.splitlines():
        if line.startswith('## '):
            result.append('<h2>' + inline(line[3:]) + '</h2>')
        elif line.startswith('### '):
            result.append('<h3>' + inline(line[4:]) + '</h3>')
        elif line.startswith('- '):
            result.append('<p class="bullet">• ' + inline(line[2:]) + '</p>')
        elif line.strip():
            result.append('<p>' + inline(line) + '</p>')
        else:
            result.append('<br>')
    return Markup(''.join(result))

def token():
    if 'csrf' not in session: session['csrf']=secrets.token_urlsafe(32)
    return session['csrf']
app.jinja_env.globals['csrf_token']=token
@app.before_request
def csrf():
    if request.method=='POST' and not hmac.compare_digest(session.get('csrf','!'),request.form.get('csrf','')): abort(400)
@app.after_request
def headers(r):
    r.headers['X-Content-Type-Options']='nosniff'; r.headers['X-Frame-Options']='DENY'; r.headers['Referrer-Policy']='same-origin'; r.headers['Content-Security-Policy']="default-src 'self'; style-src 'self'; script-src 'self'; img-src 'self' data:; frame-ancestors 'none'; form-action 'self'; base-uri 'self'"
    if request.path.startswith('/admin'): r.headers['Cache-Control']='no-store'
    return r
def admin_required(fn):
    @wraps(fn)
    def wrapped(*a,**kw):
        if not session.get('admin'): return redirect(url_for('login'))
        return fn(*a,**kw)
    return wrapped
@app.context_processor
def context():
    return dict(categories=CATEGORIES, nav=db().execute("SELECT id,title,category FROM docs WHERE status='published' ORDER BY title").fetchall())
@app.get('/')
def home():
    q=request.args.get('q','').strip()[:200]; cat=request.args.get('category',''); rows=db().execute("SELECT * FROM docs WHERE status='published' ORDER BY updated DESC").fetchall()
    rows=[r for r in rows if (not cat or r['category']==cat) and (not q or q.casefold() in (' '.join([r['title'],r['summary'],r['body']])).casefold())]
    return render_template('home.html',rows=rows,q=q,cat=cat)
@app.get('/docs/<id>')
def document(id):
    row=db().execute("SELECT * FROM docs WHERE id=? AND status='published'",(id,)).fetchone()
    if not row: abort(404)
    return render_template('document.html',doc=row)
@app.route('/admin/login',methods=['GET','POST'])
def login():
    if request.method=='POST':
        row=db().execute('SELECT * FROM admins WHERE username=?',(request.form.get('username',''),)).fetchone()
        if row and check_password_hash(row['password'],request.form.get('password','')):
            session.clear(); session['admin']=row['username']; return redirect(url_for('admin'))
        flash('Неверный логин или пароль')
    return render_template('login.html')
@app.post('/admin/logout')
def logout():
    session.clear(); return redirect(url_for('home'))
@app.get('/admin')
@admin_required
def admin():
    rows=db().execute('SELECT * FROM docs ORDER BY updated DESC').fetchall(); return render_template('admin.html',rows=rows)
@app.route('/admin/edit',methods=['GET','POST'])
@app.route('/admin/edit/<id>',methods=['GET','POST'])
@admin_required
def edit(id=None):
    row=db().execute('SELECT * FROM docs WHERE id=?',(id,)).fetchone() if id else None
    if id and not row: abort(404)
    if request.method=='POST':
        title=request.form.get('title','').strip(); category=request.form.get('category'); summary=request.form.get('summary','').strip(); body=request.form.get('body','').strip(); status=request.form.get('status')
        if not title or len(title)>200 or len(summary)>500 or not body or category not in CATEGORIES or status not in ('draft','published'): abort(400)
        db().execute('INSERT INTO docs(id,title,category,summary,body,status) VALUES(?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET title=excluded.title,category=excluded.category,summary=excluded.summary,body=excluded.body,status=excluded.status,updated=CURRENT_TIMESTAMP',(id or uuid.uuid4().hex,title,category,summary,body,status)); db().commit(); flash('Документ сохранён'); return redirect(url_for('admin'))
    return render_template('edit.html',doc=row)
@app.post('/admin/delete/<id>')
@admin_required
def delete(id):
    db().execute('DELETE FROM docs WHERE id=?',(id,)); db().commit(); flash('Документ удалён'); return redirect(url_for('admin'))
