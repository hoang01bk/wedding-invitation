from flask import Flask, request, session, redirect, render_template, send_from_directory, abort, flash
from flask import send_file, url_for
from urllib.parse import urlencode, urlsplit
import io, xlsxwriter
import re, calendar
import sqlite3, json, secrets, datetime, os
from pathlib import Path

app = Flask(__name__)
data = Path(app.root_path)/'data'
data.mkdir(exist_ok=True, mode=0o700)
def secret(name):
    path=data/name
    if not path.exists():
        path.write_text(secrets.token_urlsafe(16))
        path.chmod(0o600)
    return path.read_text().strip()

app.secret_key=secret('key')
password=os.getenv('ADMIN_PASSWORD') or secret('password')
if not password.strip():
    raise RuntimeError('Mật khẩu quản trị không được để trống')
public_url=os.getenv('PUBLIC_URL','').strip().rstrip('/')
if public_url:
    origin=urlsplit(public_url)
    if (origin.scheme!='https' or not origin.hostname or origin.username is not None
            or origin.path or origin.query or origin.fragment):
        raise RuntimeError('PUBLIC_URL phải có dạng https://cuoi.example.com')
    app.config['SESSION_COOKIE_SECURE']=True
app.config.update(MAX_CONTENT_LENGTH=60*1024**2, SESSION_COOKIE_SAMESITE='Lax', SESSION_COOKIE_NAME='wedding_session')
paper_themes={'ruby':'Hỷ đỏ','porcelain':'Lam ngọc','meadow':'Cỏ tháng Tư','peony':'Hồng trà'}
app.jinja_env.globals['paper_themes']=paper_themes
themes={'vuquy':'Vu Quy · Bích Ngọc','wine':'Hỷ Đỏ Rượu Vang',**paper_themes,'cinema':'Điện ảnh','arch':'Vòm hoa','press':'Tạp chí','gold':'Cổ điển · Champagne','rose':'Lãng mạn · Hồng phấn','sage':'Tối giản · Xanh lá'}
defaults=dict(theme='gold', envelope=True, story=[], second={}, qr='', qr2='', groom='Minh Khang', bride='Khánh Linh', date='2027-12-18', time='17:30',
    venue='GEM Center', address='8 Nguyễn Bỉnh Khiêm, Đa Kao, TP. Hồ Chí Minh',
    note='Chúng mình trân trọng mời bạn đến chung vui trong ngày đặc biệt này. Sự hiện diện của bạn là món quà quý giá nhất với chúng mình.',
    cover='/static/0.jpg', photos=['/static/'+p.name for p in sorted(Path(app.static_folder).glob('1*.jpg'))], music='/static/piano.wav')

def db():
    return sqlite3.connect(data/'site.db')
with db() as con:
    con.execute('create table if not exists site(id integer primary key, content text)')
    con.execute('create table if not exists guests(name text, seats integer, message text)')
    con.execute("""create table if not exists invites(
        code text primary key, name text, side text, seats integer, message text default '')""")

    con.execute('create table if not exists wishes(id integer primary key, name text, message text, visible integer default 0)')
    for table in ('guests','invites'):
        if 'party' not in [r[1] for r in con.execute(f'pragma table_info({table})')]:
            con.execute(f"alter table {table} add column party text default ''")

def site(edit=False):
    with db() as con:
        row=con.execute('select id,content from site where id<=? order by id desc limit 1',(2 if edit else 1,)).fetchone()
    return {**defaults, **(json.loads(row[1]) if row else {}), 'draft': bool(row and row[0]==2)}

@app.after_request
def prevent_stale_forms(response):
    if request.endpoint in ('admin','home','side_card','export'):
        response.headers['Cache-Control'] = 'private, no-store'
    return response

@app.before_request
def check():
    if request.method=='POST' and (not session.get('token') or request.form.get('token')!=session['token']):
        if request.endpoint in ('admin', 'create_invites'):
            flash('Phiên đã thay đổi. Yêu cầu chưa được xử lý. Vui lòng thử lại.')
            return redirect('/admin', code=303)
        abort(403)
    if request.endpoint in ('home','admin'):
        session.setdefault('token',secrets.token_hex(24))

def invitation(code):
    if code:
        with db() as con:
            row=con.execute('select name,side from invites where code=?',(code,)).fetchone()
        if not row: abort(404)
        return row
    return '', ''

def ceremony(s, info, title):
    start=datetime.datetime.fromisoformat(info['date']+'T'+info['time'])
    end=start+datetime.timedelta(hours=2)
    params=dict(action='TEMPLATE',text=f"{title} · {s['groom']} & {s['bride']}",
                dates=f'{start:%Y%m%dT%H%M%S}/{end:%Y%m%dT%H%M%S}',
                ctz='Asia/Ho_Chi_Minh',location=', '.join(filter(None,[info['venue'],info['address']])))
    return dict(title=title,maps=info.get('maps',''),welcome=info.get('welcome',''),venue=info['venue'],address=info['address'],start=start,
                day=['Thứ Hai','Thứ Ba','Thứ Tư','Thứ Năm','Thứ Sáu','Thứ Bảy','Chủ Nhật'][start.weekday()],
                calendar='https://calendar.google.com/calendar/render?'+urlencode(params))

senders={'co-dau':'Nhà gái','chu-re':'Nhà trai'}
RITES={'ritual':('Lễ Vu Quy','Tư gia nhà gái'),'wedding':('Lễ Thành Hôn','Tư gia nhà trai')}

def wedding_ceremony(s,key):
    title,place=RITES[key]
    day,hour=s.get(key+'_date'),s.get(key+'_time')
    if not (day and hour): return None
    return ceremony(s,dict(date=day,time=hour,venue=s.get(key+'_place') or place,
                           address=s.get(key+'_address','')),title)

@app.get('/moi/<sender>')
def side_card(sender):
    if sender not in senders: abort(404)
    session.setdefault('token',secrets.token_hex(24))
    return render_card(site(),sender=sender)

@app.get('/')
@app.get('/i/<code>')
def home(code=''):
    return render_card(site(),code)

def render_card(s,code='',preview=False,sender=''):
    name,side=invitation(code)
    side=side or senders.get(sender,'')
    events=[]
    if not s['second']:
        events.append(ceremony(s,s,'Tiệc cưới chung' if side else 'Tiệc cưới'))
    else:
        for family,info in [('Nhà trai',s),('Nhà gái',s['second'])]:
            if not side or family==side:
                events.append(ceremony(s,info,'Tiệc '+family.lower()))
    rites={key:wedding_ceremony(s,key) for key in RITES}
    ritual=rites['wedding'] or rites['ritual']
    events.sort(key=lambda e:e['start'])
    now=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=7))).replace(tzinfo=None)
    main=ritual or next((e for e in events if e['start']>=now),events[-1])
    month=calendar.monthcalendar(main['start'].year,main['start'].month)
    wishes=[]
    if s['theme']=='vuquy':
        with db() as con:
            wishes=con.execute('select name,message from wishes where visible=1 order by id desc').fetchall()
    return render_template('home.html',rites=rites,ritual=ritual,sender=sender,wishes=wishes,side=side,month=month,s=s,d=main['start'],main=main,events=events,name=name,code=code,preview=preview)

def return_card(code):
    if code: return url_for('home',code=code)
    sender=request.form.get('sender','')
    return url_for('side_card',sender=sender) if sender in senders else '/'

@app.post('/rsvp')
def reply():
    code=request.form.get('code','')
    guest,side=invitation(code)
    name=guest or request.form['name'].strip()
    seats=request.form.get('seats',type=int)
    message=request.form['message'][:1000]
    party=side or senders.get(request.form.get('sender','')) or request.form.get('party','')
    if party not in ('','Nhà gái','Nhà trai'): abort(400)
    if request.form.get('attend')=='no': seats=0
    if not name or len(name)>100 or seats not in range(11): abort(400)
    with db() as con:
        if code:
            con.execute('update invites set seats=?,message=?,party=? where code=?',(seats,message,party,code))
        else:
            con.execute('insert into guests(name,seats,message,party) values(?,?,?,?)',(name,seats,message,party))
    flash('Cảm ơn bạn! Chúng mình đã nhận được phản hồi.')
    return redirect(return_card(code)+'#rsvp')

@app.post('/wishes')
def submit_wish():
    if site()['theme']!='vuquy': abort(404)
    f=request.form
    code=f.get('code','')
    name=invitation(code)[0] or f['name'].strip()
    msg=f['message'].strip()
    if not 0<len(name)<=100 or not 0<len(msg)<=1000: abort(400)
    with db() as con:
        con.execute('insert into wishes(name,message) values(?,?)',(name,msg))
    flash('Đã nhận lời chúc. Cảm ơn bạn!','wish')
    return redirect(return_card(code)+'#book')

@app.post('/admin/wishes/<int:wid>')
def moderate(wid):
    if not session.get('admin'): abort(403)
    with db() as con:
        con.execute('update wishes set visible=1-visible where id=?',(wid,))
    return redirect('/admin#guests')

@app.post('/admin/invites')
def create_invites():
    if not session.get('admin'): abort(403)
    names=[n.strip() for n in request.form['names'].splitlines() if n.strip()]
    side=request.form.get('side','')
    if side not in ('','Nhà trai','Nhà gái'): abort(400)
    if not names or any(len(n)>100 for n in names):
        flash('Mỗi dòng cần một tên dài tối đa 100 ký tự.')
    else:
        with db() as con:
            con.executemany('insert into invites(code,name,side) values(?,?,?)',
                            [(secrets.token_urlsafe(18),n,side) for n in names])
        flash(f'Đã tạo {len(names)} liên kết riêng.')
    return redirect('/admin#guests')

@app.post('/admin/invites/<code>/side')
def change_side(code):
    if not session.get('admin'): abort(403)
    side=request.form['side']
    if side not in ('','Nhà trai','Nhà gái'): abort(400)
    with db() as con:
        if not con.execute("update invites set side=?,party='' where code=?",(side,code)).rowcount:
            abort(404)
    flash('Đã cập nhật bên mời. Liên kết cũ vẫn dùng được.')
    return redirect('/admin#guests')

def guest_list():
    with db() as con:
        return con.execute("select name,seats,message,code,coalesce(nullif(side,''),party) from invites order by rowid desc").fetchall()+con.execute(
            "select name,seats,message,'',party from guests order by rowid desc").fetchall()

@app.get('/admin/guests.xlsx')
def export():
    if not session.get('admin'): abort(403)
    buf=io.BytesIO()
    with xlsxwriter.Workbook(buf,{'strings_to_formulas':False,'strings_to_urls':False}) as book:
        sheet=book.add_worksheet('Khách mời')
        sheet.set_column('A:D',22)
        sheet.set_column('E:F',55)
        sheet.freeze_panes(1,0)
        sheet.write_row(0,0,['Tên khách','Bên mời','Phản hồi','Số người','Lời chúc','Liên kết riêng'],
                        book.add_format({'bold':True,'bg_color':'#EFE8DD'}))
        for i,(name,n,msg,code,side) in enumerate(guest_list(),1):
            status='Chưa trả lời' if n is None else ('Tham dự' if n else 'Vắng mặt')
            link=(public_url or request.host_url.rstrip('/')) + url_for('home',code=code) if code else ''
            sheet.write_row(i,0,[name,side,status,n,msg,link])
    buf.seek(0)
    return send_file(buf,download_name='khach-moi.xlsx',as_attachment=True)

@app.get('/media/<filename>')
def media(filename):
    return send_from_directory(data/'media',filename)

def upload(file,music=False):
    ext=Path(file.filename).suffix.lower()
    if ext not in (('.mp3','.wav','.m4a','.ogg') if music else ('.jpg','.jpeg','.webp','.png')):
        raise ValueError
    path=data/'media'/(secrets.token_hex(16)+ext)
    path.parent.mkdir(exist_ok=True)
    file.save(path)
    return '/media/'+path.name

@app.errorhandler(413)
def large(error):
    return 'Tổng dung lượng vượt 60 MB. Hãy quay lại và tải ít tệp hơn.',413

def read_editor(f, preview=False):
    s=site(True)
    s.pop('draft')
    for k in ('groom','bride','venue','address','note','date','time'):
        value=f[k].strip()
        if not value and not preview: raise ValueError
        s[k]=value or s[k]
    for k in ('bride_family','groom_family','bride_phone','groom_phone','maps'):
        s[k]=f.get(k,'').strip()
    if s['maps'] and not s['maps'].startswith('https://'):
        if preview: s['maps']=''
        else: raise ValueError
    s['theme']=f['theme']
    if s['theme'] not in themes: raise ValueError
    if 'love_story' in f: s['love_story']=f['love_story'].strip()
    for key in RITES:
        fields=[key+'_'+part for part in ('date','time','place','address')]
        for field in fields:
            if field in f: s[field]=f[field].strip()
        if not preview and any(s.get(field) for field in fields) and not wedding_ceremony(s,key):
            raise ValueError
    s['welcome']=f.get('welcome','')
    if s['welcome']: datetime.time.fromisoformat(s['welcome'])
    s['envelope']='envelope' in f
    s['second']={}
    if 'split' in f:
        second={k:f.get(k+'2','').strip() for k in ('date','time','venue','address')}
        if all(second.values()):
            second.update(welcome=f.get('welcome2',''),maps=f.get('maps2','').strip())
            if second['welcome']: datetime.time.fromisoformat(second['welcome'])
            if second['maps'] and not second['maps'].startswith('https://'):
                if preview: second['maps']=''
                else: raise ValueError
            ceremony(s,second,'Tiệc nhà gái')
            s['second']=second
        elif not preview: raise ValueError
    ceremony(s,s,'Tiệc cưới')
    s['story']=[(date.strip(),text.strip()) for date,text in
                zip(f.getlist('milestone'),f.getlist('memory')) if text.strip()]
    for key in ('qr','qr2'):
        if 'clear_'+key in f: s[key]=''
    if 'silent' in f: s['music']=''
    s['photos']=[p for p in s['photos'] if p not in f.getlist('remove')]
    for key in ('cover','music','qr','qr2','photos','bride_pic','groom_pic'):
        if key.endswith('_pic') and 'clear_'+key in f: s.pop(key,None)
        if preview:
            urls=[url for url in f.getlist('blob_'+key)
                  if re.fullmatch(r'blob:https?://[a-zA-Z0-9.:[\]-]+/[a-f0-9-]+',url)]
        else:
            urls=[upload(file,key=='music') for file in request.files.getlist(key) if file]
        if key=='photos': s[key].extend(urls)
        elif urls: s[key]=urls[0]
    return s

@app.get('/admin/samples/<theme>')
def sample(theme):
    if theme not in themes: abort(404)
    if not session.get('admin'): return redirect('/admin')
    return render_card({**site(True),'theme':theme}, preview=True), 200, {'Cache-Control':'private, no-store'}

@app.post('/admin/preview')
def preview():
    if not session.get('admin'): abort(403)
    try:
        return render_card(read_editor(request.form,True),preview=True,sender=request.form.get('preview_side',''))
    except (ValueError,OverflowError):
        abort(400)

@app.get('/editor')
def editor():
    return redirect('/admin')

@app.route('/admin',methods=['GET','POST'])
def admin():
    f=request.form
    if request.method=='POST':
        if 'logout' in f:
            session.clear()
        elif 'password' in f and session.get('admin'):
            return redirect('/admin', code=303)
        elif not session.get('admin'):
            if secrets.compare_digest(f.get('password','').encode(),password.encode()):
                session['admin']=True
            else: flash('Mật khẩu chưa đúng.')
        else:
            try:
                s=read_editor(f)
                draft=f.get('action')=='draft'
                with db() as con:
                    con.execute('insert or replace into site values(?,?)',(2 if draft else 1,json.dumps(s)))
                    if not draft:
                        con.execute('delete from site where id=2')
                flash('Đã lưu nháp. Thiệp khách xem vẫn giữ nguyên.' if draft else 'Đã xuất bản thiệp.')
            except (ValueError,OverflowError):
                flash('Chưa lưu. Kiểm tra nội dung và định dạng tệp.')
        return redirect('/admin')
    if not session.get('admin'): return render_template('admin.html')
    guests=guest_list()
    with db() as con:
        wishes=con.execute('select id,name,message,visible from wishes order by id desc').fetchall()
        assigned=dict(con.execute('select code,side from invites'))
    return render_template('admin.html',public_url=public_url,assigned=assigned,wishes=wishes,s=site(True),published=site(),guests=guests,themes=themes,
                           total=sum(n or 0 for _,n,*_ in guests))
