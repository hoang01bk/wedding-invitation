import re
import secrets
from flask import Blueprint, abort, flash, g, redirect, render_template, request, session
from werkzeug.security import check_password_hash, generate_password_hash
from storage import db

users = Blueprint('users', __name__)


def sign_in(uid, version):
    session.clear()
    session.update(uid=uid, version=version, token=secrets.token_hex(24))


@users.before_app_request
def identify():
    g.uid = None
    if request.endpoint in ('static','health'):
        return
    if session.get('uid'):
        with db() as con:
            user = con.execute('SELECT id,email FROM accounts WHERE id=%s AND version=%s',
                               (session['uid'], session.get('version'))).fetchone()
        if user:
            g.uid, g.email = user
        else:
            session.clear()
    if request.method == 'POST' and (not session.get('token') or request.form.get('token') != session['token']):
        abort(403, 'Phiên đã hết hạn. Vui lòng tải lại trang.')
    session.setdefault('token', secrets.token_hex(24))


def new_password(form):
    password = form.get('password','')
    if not 10 <= len(password) <= 256 or not password.strip():
        flash('Mật khẩu cần từ 10 đến 256 ký tự.')
    elif password != form.get('confirm'):
        flash('Hai mật khẩu chưa khớp.')
    else:
        return generate_password_hash(password)


@users.route('/register', methods=['GET','POST'])
@users.route('/login', methods=['GET','POST'])
def auth():
    if g.uid:
        return redirect('/admin')
    register = request.path == '/register'
    email = request.form.get('email','').strip().lower()
    if request.method == 'POST':
        user = None
        if not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', email) or len(email)>254:
            flash('Vui lòng nhập địa chỉ email hợp lệ.')
        elif register:
            hashed = new_password(request.form)
            if hashed:
                with db() as con:
                    user = con.execute('INSERT INTO accounts(email,password_hash) VALUES(%s,%s) ON CONFLICT DO NOTHING RETURNING id,version',
                                       (email, hashed)).fetchone()
                if not user:
                    flash('Email đã được sử dụng. Hãy đăng nhập.')
        else:
            with db() as con:
                row = con.execute('SELECT id,version,password_hash FROM accounts WHERE email=%s',(email,)).fetchone()
            if row and check_password_hash(row[2], request.form.get('password','')[:257]):
                user = row[:2]
            else:
                flash('Email hoặc mật khẩu chưa đúng.')
        if user:
            sign_in(*user)
            return redirect('/admin')
    return render_template('account.html', page='register' if register else 'login', email=email)


@users.post('/logout')
def logout():
    session.clear()
    return redirect('/login')


@users.route('/account/password', methods=['GET','POST'])
def password():
    if not g.uid:
        return redirect('/login')
    if request.method=='POST':
        with db() as con:
            old = con.execute('SELECT password_hash FROM accounts WHERE id=%s FOR UPDATE',(g.uid,)).fetchone()[0]
            if not check_password_hash(old,request.form.get('current','')[:257]):
                flash('Mật khẩu hiện tại chưa đúng.')
            elif hashed := new_password(request.form):
                version = con.execute('UPDATE accounts SET password_hash=%s,version=version+1 WHERE id=%s RETURNING version',
                                      (hashed,g.uid)).fetchone()[0]
                sign_in(g.uid,version)
                flash('Đã đổi mật khẩu và đăng xuất các phiên khác.')
                return redirect('/admin')
    return render_template('account.html',page='password')


@users.get('/')
@users.get('/editor')
def index():
    return redirect('/admin')

@users.get('/admin')
def dashboard():
    if not g.uid:
        return redirect('/login')
    with db() as con:
        cards = con.execute("""SELECT slug,title,p.id IS NOT NULL,d.id IS NOT NULL FROM cards c
            LEFT JOIN site p ON c.id=p.card_id AND p.id=1
            LEFT JOIN site d ON c.id=d.card_id AND d.id=2
            WHERE owner_id=%s ORDER BY c.id DESC""",(g.uid,)).fetchall()
    return render_template('dashboard.html',cards=cards)


@users.post('/cards')
def create():
    if not g.uid: abort(403)
    title = request.form.get('title','').strip()
    if not 0 < len(title) <= 100:
        flash('Nhập tên thiệp từ 1 đến 100 ký tự.')
        return redirect('/admin')
    slug = secrets.token_urlsafe(12)
    with db() as con:
        con.execute('INSERT INTO cards(slug,owner_id,title) VALUES(%s,%s,%s)',(slug,g.uid,title))
    return redirect('/c/'+slug+'/admin#step1')


@users.post('/cards/<slug>/rename')
def rename(slug):
    if not g.uid: abort(403)
    title=request.form.get('title','').strip()
    if not 0<len(title)<=100: abort(400)
    with db() as con:
        if not con.execute('UPDATE cards SET title=%s WHERE slug=%s AND owner_id=%s',(title,slug,g.uid)).rowcount:
            abort(404)
    return redirect('/admin')


@users.post('/cards/<slug>/unpublish')
def unpublish(slug):
    if not g.uid: abort(403)
    with db() as con:
        row=con.execute('SELECT id FROM cards WHERE slug=%s AND owner_id=%s FOR UPDATE',(slug,g.uid)).fetchone()
        if not row: abort(404)
        con.execute('INSERT INTO site SELECT card_id,2,content FROM site WHERE card_id=%s AND id=1 ON CONFLICT DO NOTHING',(row[0],))
        con.execute('DELETE FROM site WHERE card_id=%s AND id=1',(row[0],))
    flash('Đã ngừng chia sẻ. Bạn có thể xuất bản lại từ bản nháp.')
    return redirect('/admin')
