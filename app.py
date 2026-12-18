from flask import Flask, request, redirect, render_template, send_from_directory, abort, flash
from flask import send_file, g, jsonify
from urllib.parse import urlencode, urlsplit
import io, xlsxwriter
import re, calendar
import json, secrets, datetime, os
from pathlib import Path
from functools import lru_cache
from PIL import Image
import media_storage

app = Flask(__name__)
from storage import data, db, secret, initialize
from accounts import users
app.secret_key=secret('session-key')
app.register_blueprint(users)
if not os.getenv('VERCEL') and not os.getenv('DATABASE_URL'):
    initialize()

if os.getenv('VERCEL'):
    if not os.getenv('DATABASE_URL'):
        raise RuntimeError('Set DATABASE_URL in Vercel environment variables')
    if not media_storage.enabled():
        raise RuntimeError('Configure Supabase Storage before deploying')
    app.config['SESSION_COOKIE_SECURE'] = True

app.jinja_env.globals['remote_media'] = media_storage.enabled()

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
themes={'floral':'Hoa Trắng','vuquy':'Vu Quy · Bích Ngọc','wine':'Hỷ Đỏ Rượu Vang',**paper_themes,'cinema':'Điện ảnh','arch':'Vòm hoa','press':'Tạp chí','gold':'Cổ điển · Champagne','rose':'Lãng mạn · Hồng phấn','sage':'Tối giản · Xanh lá'}
effect_flags=['reveal','fireworks','hearts','auto_scroll','cover_slideshow','gallery','music_on_open','music_button']
effect_defaults=dict(particles='none',amount='light',speed='slow',**{key:False for key in effect_flags})
effect_defaults.update(music_button=True)
app.jinja_env.globals.update(effect_flags=effect_flags,effect_defaults=effect_defaults)
defaults=dict(effects=effect_defaults,theme='gold', envelope=True, story=[], second={}, qr='', qr2='', groom='Minh Khang', bride='Khánh Linh', date='2027-12-18', time='17:30',
    venue='GEM Center', address='8 Nguyễn Bỉnh Khiêm, Đa Kao, TP. Hồ Chí Minh',
    note='Chúng mình trân trọng mời bạn đến chung vui trong ngày đặc biệt này. Sự hiện diện của bạn là món quà quý giá nhất với chúng mình.',
    cover='/static/0.jpg', photos=['/static/'+p.name for p in sorted(Path(app.static_folder).glob('1*.jpg'))], music='/static/piano.wav')

@app.get('/health')
def health():
    with db() as con:
        con.execute('select 1')
    return 'ok'


@app.before_request
def select_card():
    if request.blueprint or request.endpoint in ('static','health',None):
        return
    slug=request.view_args.pop('slug')
    with db() as con:
        row=con.execute("""SELECT c.id,owner_id,exists(select 1 from site where card_id=c.id and id=1)
                           FROM cards c WHERE slug=%s""",(slug,)).fetchone()
    if not row:
        abort(404)
    g.card_id,owner,published=row
    g.owner=bool(g.uid and owner==g.uid)
    g.prefix='/c/'+slug
    g.published=published
    if request.endpoint in ('admin','sample','preview','upload_ticket','create_invites','export','change_side','moderate','editor'):
        if not g.uid and request.method=='GET': return redirect('/login')
        if not g.owner: abort(404)
    elif not published and not (g.owner and request.endpoint=='media'):
        abort(404)


def site(edit=False):
    with db() as con:
        row=con.execute('select id,content from site where card_id=%s and id<=%s order by id desc limit 1',(g.card_id,2 if edit else 1)).fetchone()
    s={**defaults, **(json.loads(row[1]) if row else {}), 'draft': bool(row and row[0]==2)}
    s['effects']={key:s.get('effects',{}).get(key,value) for key,value in effect_defaults.items()}
    if 'schedule' not in s:
        s['schedule']=legacy_schedule(s)
        s['schedule_main']='wedding' if s.get('wedding_date') else 'ritual' if s.get('ritual_date') else 'party-groom'
    return s

def legacy_schedule(s):
    entries=[]
    for key,title,place in [('ritual','Lễ Vu Quy','Tư gia nhà gái'),('wedding','Lễ Thành Hôn','Tư gia nhà trai')]:
        entries.append(dict(id=key,title=title,kind='ceremony',side='',date=s.get(key+'_date',''),
                            time=s.get(key+'_time',''),venue=s.get(key+'_place',''),
                            address=s.get(key+'_address',''),maps='',welcome='',lunar=''))
    for key,title,side,info in [('party-groom','Tiệc nhà trai' if s['second'] else 'Tiệc cưới','Nhà trai' if s['second'] else '',s),
                               ('party-bride','Tiệc nhà gái','Nhà gái',s['second'])]:
        if info:
            entries.append(dict(id=key,title=title,kind='reception',side=side,
                                **{k:info.get(k,'') for k in ('date','time','venue','address','maps','welcome')},lunar=''))
    return entries

@app.after_request
def prevent_stale_forms(response):
    if request.endpoint not in ('static','media','health'):
        response.headers['Cache-Control']='private, no-store'
    response.headers['X-Content-Type-Options']='nosniff'
    return response

def invitation(code):
    if code:
        with db() as con:
            row=con.execute('select name,side from invites where card_id=%s and code=%s',(g.card_id,code,)).fetchone()
        if not row: abort(404)
        return row
    return '', ''

def ceremony(s, info, title):
    start=datetime.datetime.fromisoformat(info['date']+'T'+info['time'])
    end=start+datetime.timedelta(hours=2)
    params=dict(action='TEMPLATE',text=f"{title} · {s['groom']} & {s['bride']}",
                dates=f'{start:%Y%m%dT%H%M%S}/{end:%Y%m%dT%H%M%S}',
                ctz='Asia/Ho_Chi_Minh',location=', '.join(filter(None,[info['venue'],info['address']])))
    return dict(title=title,maps=info.get('maps',''),welcome=info.get('welcome',''),lunar=info.get('lunar',''),kind=info.get('kind','ceremony'),key=info.get('id',''),venue=info['venue'],address=info['address'],start=start,
                day=['Thứ Hai','Thứ Ba','Thứ Tư','Thứ Năm','Thứ Sáu','Thứ Bảy','Chủ Nhật'][start.weekday()],
                calendar='https://calendar.google.com/calendar/render?'+urlencode(params))

senders={'co-dau':'Nhà gái','chu-re':'Nhà trai'}
@app.get('/c/<slug>/moi/<sender>')
def side_card(sender):
    if sender not in senders: abort(404)
    return render_card(site(),sender=sender)

@app.get('/c/<slug>/')
@app.get('/c/<slug>/i/<code>')
def home(code=''):
    return render_card(site(),code)

def share_origin():
    if public_url: return public_url
    # Cloudflared preserves Host and reports the original protocol.
    protocol=request.headers.get('X-Forwarded-Proto','').split(',')[0].strip()
    scheme='https' if request.is_secure or protocol=='https' else request.scheme
    return scheme+'://'+request.host


@lru_cache(maxsize=128)
def image_properties(path,modified,size):
    try:
        with Image.open(path) as img:
            return dict(width=img.width,height=img.height,mime=Image.MIME.get(img.format,''))
    except (OSError,ValueError,Image.DecompressionBombError):
        return {}

def cover_properties(cover):
    if cover.startswith('/static/'):
        folder=Path(app.static_folder)
        name=cover[len('/static/'):]
    elif cover.startswith(g.prefix+'/media/'):
        if media_storage.enabled(): return {}
        folder=media_folder()
        name=cover[len(g.prefix+'/media/'):]
    else:
        return {}
    try:
        path=(folder/name).resolve()
        if not path.is_relative_to(folder.resolve()) or not path.is_file():return {}
        stats=path.stat()
        return image_properties(str(path),stats.st_mtime_ns,stats.st_size)
    except OSError:
        return {}


def render_card(s,code='',preview=False,sender=''):
    name,side=invitation(code)
    side=side or senders.get(sender,'')
    schedule=[]
    for entry in s['schedule']:
        if side and entry['side'] and entry['side']!=side: continue
        if entry['date'] and entry['time']:
            schedule.append(ceremony(s,entry,entry['title']))
        else:
            schedule.append(dict(title=entry['title'],start=None,key=entry['id'],kind=entry['kind']))
    completed=[e for e in schedule if e['start']]
    featured=next((e for e in completed if e['key']==s.get('schedule_main')),None)
    main=featured or (completed[0] if completed else ceremony(s,s,'Ngày cưới'))
    ritual=main if main.get('kind')=='ceremony' else None
    month=calendar.monthcalendar(main['start'].year,main['start'].month)
    wishes=[]
    if s['theme']=='vuquy':
        with db() as con:
            wishes=con.execute('select name,message from wishes where card_id=%s and visible=1 order by id desc',(g.card_id,)).fetchall()
    origin=share_origin()
    cover=s['cover'] if s.get('cover','').startswith('/') and not s['cover'].startswith('//') else '/static/0.jpg'
    sharing=dict(title=f"Thiệp cưới {s['groom']} & {s['bride']}",
                 description=' '.join(s['note'].split())[:260],
                 url=origin+request.path,image=origin+cover,properties=cover_properties(cover))
    return render_template('home.html',sharing=sharing,schedule=schedule,ritual=ritual,sender=sender,wishes=wishes,side=side,month=month,s=s,d=main['start'],main=main,name=name,code=code,preview=preview)

def return_card(code):
    if code: return g.prefix+'/i/'+code
    sender=request.form.get('sender','')
    return g.prefix+('/moi/'+sender if sender in senders else '/')

@app.post('/c/<slug>/rsvp')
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
            con.execute('update invites set seats=%s,message=%s,party=%s where card_id=%s and code=%s',(seats,message,party,g.card_id,code))
        else:
            con.execute('insert into guests(card_id,name,seats,message,party) values(%s,%s,%s,%s,%s)',(g.card_id,name,seats,message,party))
    flash('Cảm ơn bạn! Chúng mình đã nhận được phản hồi.')
    return redirect(return_card(code)+'#rsvp')

@app.post('/c/<slug>/wishes')
def submit_wish():
    if site()['theme']!='vuquy': abort(404)
    f=request.form
    code=f.get('code','')
    name=invitation(code)[0] or f['name'].strip()
    msg=f['message'].strip()
    if not 0<len(name)<=100 or not 0<len(msg)<=1000: abort(400)
    with db() as con:
        con.execute('insert into wishes(card_id,name,message) values(%s,%s,%s)',(g.card_id,name,msg))
    flash('Đã nhận lời chúc. Cảm ơn bạn!','wish')
    return redirect(return_card(code)+'#book')

@app.post('/c/<slug>/admin/wishes/<int:wid>')
def moderate(wid):
    with db() as con:
        con.execute('update wishes set visible=1-visible where card_id=%s and id=%s',(g.card_id,wid,))
    return redirect(g.prefix+'/admin#guests')

@app.post('/c/<slug>/admin/invites')
def create_invites():
    names=[n.strip() for n in request.form['names'].splitlines() if n.strip()]
    side=request.form.get('side','')
    if side not in ('','Nhà trai','Nhà gái'): abort(400)
    if not names or any(len(n)>100 for n in names):
        flash('Mỗi dòng cần một tên dài tối đa 100 ký tự.')
    else:
        with db() as con:
            con.cursor().executemany('insert into invites(card_id,code,name,side) values(%s,%s,%s,%s)',
                            [(g.card_id,secrets.token_urlsafe(18),n,side) for n in names])
        flash(f'Đã tạo {len(names)} liên kết riêng.')
    return redirect(g.prefix+'/admin#guests')

@app.post('/c/<slug>/admin/invites/<code>/side')
def change_side(code):
    side=request.form['side']
    if side not in ('','Nhà trai','Nhà gái'): abort(400)
    with db() as con:
        if not con.execute("update invites set side=%s,party='' where card_id=%s and code=%s",(side,g.card_id,code)).rowcount:
            abort(404)
    flash('Đã cập nhật bên mời. Liên kết cũ vẫn dùng được.')
    return redirect(g.prefix+'/admin#guests')

def guest_list():
    with db() as con:
        return con.execute("select name,seats,message,code,coalesce(nullif(side,''),party) from invites where card_id=%s order by id desc",(g.card_id,)).fetchall()+con.execute(
            "select name,seats,message,'',party from guests where card_id=%s order by id desc",(g.card_id,)).fetchall()

@app.get('/c/<slug>/admin/guests.xlsx')
def export():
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
            link=share_origin() + g.prefix+'/i/'+code if code else ''
            sheet.write_row(i,0,[name,side,status,n,msg,link])
    buf.seek(0)
    return send_file(buf,download_name='khach-moi.xlsx',as_attachment=True)

@app.get('/c/<slug>/media/<filename>')
def media(filename):
    if not re.fullmatch(r'[a-f0-9]{32}\.[a-z0-9]+',filename): abort(404)
    path=g.prefix+'/media/'+filename
    with db() as con:
        contents=con.execute('select content from site where card_id=%s and id<=%s',(g.card_id,2 if g.owner else 1)).fetchall()
    def files(s):
        return [s.get(k) for k in ('cover','bride_pic','groom_pic','music','qr','qr2')]+s.get('photos',[])
    if not any(path in files(json.loads(row[0])) for row in contents): abort(404)
    if media_storage.enabled():
        response = redirect(media_storage.download_url(g.card_id, filename,
                            request.args.get('download') == '1'))
        response.headers['Cache-Control'] = 'private, no-store'
        response.headers['Referrer-Policy'] = 'no-referrer'
        return response
    return send_from_directory(media_folder(),filename,
                               as_attachment=request.args.get('download')=='1',
                               download_name='ma-qr-mung-cuoi'+Path(filename).suffix if request.args.get('download')=='1' else None)

def media_folder():
    return data/'media'/str(g.card_id)

def upload(file,music=False):
    if media_storage.enabled():
        abort(400, 'Hãy tải lại trình chỉnh sửa để tải tệp trực tiếp lên kho lưu trữ.')
    ext=Path(file.filename).suffix.lower()
    if ext not in (('.mp3','.wav','.m4a','.ogg') if music else ('.jpg','.jpeg','.webp','.png')):
        raise ValueError
    path=media_folder()/(secrets.token_hex(16)+ext)
    path.parent.mkdir(parents=True,exist_ok=True)
    file.save(path)
    return g.prefix+'/media/'+path.name


@app.post('/c/<slug>/admin/uploads')
def upload_ticket():
    if not media_storage.enabled(): abort(404)
    return jsonify(media_storage.create_upload(g.card_id, request.form, app.secret_key))


@app.errorhandler(media_storage.MediaError)
def media_error(error):
    app.logger.warning('Supabase Storage request failed')
    return 'Kho lưu trữ chưa phản hồi. Hãy thử lại sau.', 502

@app.errorhandler(413)
def large(error):
    return 'Tổng dung lượng vượt 60 MB. Hãy quay lại và tải ít tệp hơn.',413

def read_editor(f, preview=False):
    s=site(True)
    s.pop('draft')
    for k in ('groom','bride','note'):
        value=f[k].strip()
        if not value and not preview: raise ValueError
        s[k]=value or s[k]
    for k in ('bride_family','groom_family','bride_phone','groom_phone','family_heading','schedule_heading','love_story'):
        s[k]=f.get(k,'').strip()
    s['theme']=f['theme']
    if s['theme'] not in themes: raise ValueError
    ids=f.getlist('agenda_id')
    fields=('title','kind','side','date','time','welcome','venue','address','maps','lunar')
    values={key:f.getlist('agenda_'+key) for key in fields}
    if not ids or len(ids)>30 or len(set(ids))!=len(ids) or any(len(v)!=len(ids) for v in values.values()):
        raise ValueError
    s['schedule']=[]
    for i,eid in enumerate(ids):
        if not re.fullmatch(r'[a-zA-Z0-9_-]{1,64}',eid): raise ValueError
        entry={key:values[key][i].strip() for key in fields}
        entry['id']=eid
        if entry['kind'] not in ('ceremony','reception') or entry['side'] not in ('','Nhà gái','Nhà trai'):
            raise ValueError
        if len(entry['title'])>100 or any(len(entry[k])>1000 for k in fields): raise ValueError
        if not entry['title']:
            if not preview: raise ValueError
            entry['title']='Tên sự kiện'
        if entry['maps'] and not entry['maps'].startswith('https://'):
            if preview: entry['maps']=''
            else: raise ValueError
        if entry['welcome']: datetime.time.fromisoformat(entry['welcome'])
        for key in ('date','time'):
            if entry[key]:
                (datetime.date.fromisoformat if key=='date' else datetime.time.fromisoformat)(entry[key])
        if entry['date'] and entry['time']:
            ceremony(s,entry,entry['title'])
        elif not preview and any(entry[k] for k in ('date','time','venue','address','welcome','lunar','maps')):
            raise ValueError
        s['schedule'].append(entry)
    s['schedule_main']=f.get('schedule_main','')
    completed=[e for e in s['schedule'] if e['date'] and e['time']]
    if not completed and not preview: raise ValueError
    if s['schedule_main'] not in ids: s['schedule_main']=ids[0]
    main=next((e for e in completed if e['id']==s['schedule_main']),completed[0] if completed else None)
    if main:
        for k in ('date','time','venue','address','maps','welcome'): s[k]=main[k]
    s['album_layout']=f.get('album_layout','auto')
    if s['album_layout'] not in ('auto','stack','grid'): raise ValueError
    s['envelope']='envelope' in f
    s['effects']={key:('fx_'+key in f) for key in effect_flags}
    for key,options in [('particles',['none','leaves','petals','hearts','mixed']),('amount',['light','normal']),('speed',['slow','normal'])]:
        value=f.get('fx_'+key,effect_defaults[key])
        if value not in options: raise ValueError
        s['effects'][key]=value
    s['story']=[(date.strip(),text.strip()) for date,text in
                zip(f.getlist('milestone'),f.getlist('memory')) if text.strip()]
    s['gift_opening']='gift_opening' in f
    for key in ('qr','qr2'):
        for field in ('bank','number','holder'):
            name=key+'_'+field
            value=f.get(name,'').strip()
            if len(value)>120: raise ValueError
            s[name]=value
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
            if media_storage.enabled():
                urls.extend(g.prefix+'/media/'+media_storage.verify_upload(
                    proof, g.card_id, key, app.secret_key)
                    for proof in f.getlist('uploaded_'+key))
        if key=='photos': s[key].extend(urls)
        elif urls: s[key]=urls[0]
    return s

@app.get('/c/<slug>/admin/samples/<theme>')
def sample(theme):
    if theme not in themes: abort(404)
    return render_card({**site(True),'theme':theme}, preview=True), 200, {'Cache-Control':'private, no-store'}

@app.post('/c/<slug>/admin/preview')
def preview():
    try:
        return render_card(read_editor(request.form,True),preview=True,sender=request.form.get('preview_side',''))
    except (ValueError,OverflowError):
        abort(400)


@app.route('/c/<slug>/admin',methods=['GET','POST'])
def admin():
    f=request.form
    if request.method=='POST':
        try:
            s=read_editor(f)
            draft=f.get('action')=='draft'
            with db() as con:
                con.execute('''insert into site(card_id,id,content) values(%s,%s,%s)
                               on conflict(card_id,id) do update set content=excluded.content''',
                            (g.card_id,2 if draft else 1,json.dumps(s)))
                if not draft:
                    con.execute('delete from site where card_id=%s and id=2',(g.card_id,))
            flash('Đã lưu nháp. Thiệp khách xem vẫn giữ nguyên.' if draft else 'Đã xuất bản thiệp.')
        except (ValueError,OverflowError):
            flash('Chưa lưu. Mỗi lịch trình có thông tin cần đủ ngày và giờ. Cần ít nhất một lịch trình có ngày giờ hợp lệ. Kiểm tra cả định dạng tệp tải lên.')
        return redirect(g.prefix+'/admin')
    guests=guest_list()
    with db() as con:
        wishes=con.execute('select id,name,message,visible from wishes where card_id=%s order by id desc',(g.card_id,)).fetchall()
        assigned=dict(con.execute('select code,side from invites where card_id=%s',(g.card_id,)))
    return render_template('admin.html',public_url=public_url,assigned=assigned,wishes=wishes,s=site(True),published=site(),guests=guests,themes=themes,
                           total=sum(n or 0 for _,n,*_ in guests))
