"""Private Supabase Storage; browsers upload bytes without passing through Flask."""
import json
import os
import re
import secrets
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen

from itsdangerous import BadSignature, URLSafeTimedSerializer
from werkzeug.exceptions import BadRequest

MAX_FILE_SIZE = 15 * 1024 * 1024
FIELDS = {'cover', 'photos', 'bride_pic', 'groom_pic', 'qr', 'qr2', 'music'}
IMAGE_TYPES = {'.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
               '.png': 'image/png', '.webp': 'image/webp'}
MUSIC_TYPES = {'.mp3': 'audio/mpeg', '.wav': 'audio/wav',
               '.m4a': 'audio/mp4', '.ogg': 'audio/ogg'}


class MediaError(Exception):
    pass


def enabled():
    return bool(os.getenv('SUPABASE_URL') and os.getenv('SUPABASE_SERVICE_ROLE_KEY'))


def base_url():
    url = os.environ['SUPABASE_URL'].rstrip('/')
    parsed = urlsplit(url)
    if parsed.scheme != 'https' or not parsed.hostname or parsed.path or parsed.query or parsed.fragment:
        raise RuntimeError('SUPABASE_URL must be the HTTPS project origin')
    return url + '/storage/v1'


def object_path(card_id, filename):
    bucket = os.getenv('SUPABASE_STORAGE_BUCKET', 'wedding-media')
    return quote(bucket, safe='') + '/' + str(card_id) + '/' + quote(filename, safe='')


def api(method, path, body=None):
    key = os.environ['SUPABASE_SERVICE_ROLE_KEY']
    request = Request(base_url() + path, method=method,
                      data=json.dumps(body).encode() if body is not None else None,
                      headers={'Authorization': 'Bearer ' + key, 'apikey': key,
                               'Content-Type': 'application/json'})
    try:
        with urlopen(request, timeout=15) as response:
            return json.load(response)
    except (HTTPError, URLError, TimeoutError, ValueError):
        # Do not include API URLs, signed tokens, or response bodies in logs.
        raise MediaError('Storage request failed') from None


def absolute_storage_url(path):
    # Supabase returns a path relative to /storage/v1, not an arbitrary origin.
    if not path.startswith('/') or path.startswith('//'):
        raise MediaError('Invalid storage response')
    return base_url() + path


def signer(secret):
    return URLSafeTimedSerializer(secret, salt='wedding-media-upload-v1')


def create_upload(card_id, form, secret):
    field = form.get('field', '')
    ext = Path(form.get('filename', '')).suffix.lower()
    allowed = MUSIC_TYPES if field == 'music' else IMAGE_TYPES
    try:
        size = int(form.get('size', '0'))
    except ValueError:
        raise BadRequest('Dung lượng tệp không hợp lệ.')
    if field not in FIELDS or ext not in allowed or not 0 < size <= MAX_FILE_SIZE:
        raise BadRequest('Chọn ảnh hoặc nhạc hợp lệ, tối đa 15 MiB mỗi tệp.')
    filename = secrets.token_hex(16) + ext
    result = api('POST', '/object/upload/sign/' + object_path(card_id, filename), {})
    proof = signer(secret).dumps({'card': card_id, 'field': field, 'name': filename,
                                 'size': size, 'mime': allowed[ext]})
    return {'url': absolute_storage_url(result['url']), 'proof': proof,
            'contentType': allowed[ext]}


def verify_upload(proof, card_id, field, secret):
    try:
        value = signer(secret).loads(proof, max_age=7200)
        filename = value['name']
        if (value['card'] != card_id or value['field'] != field
                or not re.fullmatch(r'[a-f0-9]{32}\.[a-z0-9]+', filename)):
            raise ValueError
    except (BadSignature, KeyError, TypeError, ValueError):
        raise BadRequest('Tệp tải lên không hợp lệ hoặc đã hết hạn. Hãy chọn lại tệp.')
    info = api('GET', '/object/info/' + object_path(card_id, filename))
    if (info.get('size') != value['size']
            or info.get('content_type') != value['mime']):
        raise BadRequest('Tệp tải lên chưa hoàn tất hoặc không đúng định dạng.')
    return filename


def download_url(card_id, filename, download=False):
    options = {'expiresIn': 300}
    if download:
        options['download'] = 'ma-qr-mung-cuoi' + Path(filename).suffix
    result = api('POST', '/object/sign/' + object_path(card_id, filename), options)
    url = absolute_storage_url(result['signedURL'])
    if download:
        url += '&download=' + quote(options['download'])
    return url
