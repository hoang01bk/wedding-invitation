"""Integration checks against a disposable Postgres database, never production.

Run in the documented disposable Docker setup; Storage HTTP calls are mocked.
"""
import json
import os
import unittest
from unittest.mock import patch

if os.getenv('DEPLOYMENT_TEST_DATABASE') != 'disposable':
    raise RuntimeError('Run only against a disposable database with DEPLOYMENT_TEST_DATABASE=disposable')

os.environ.update(VERCEL='1', SECRET_KEY='deployment-test-only-fixed-secret',
                  SUPABASE_URL='https://test.supabase.co',
                  SUPABASE_SERVICE_ROLE_KEY='fake-server-only-key')

from app import app
from storage import db, initialize
import media_storage


class DeploymentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        initialize()
        app.config['TESTING'] = True

    def setUp(self):
        with db() as con:
            # This suite may only run on the explicitly disposable test database.
            con.execute('TRUNCATE accounts CASCADE')
        self.client = app.test_client()
        self.client.get('/register', base_url='https://localhost')
        self.post('/register', {'email': 'owner@example.com',
                               'password': 'long-test-password', 'confirm': 'long-test-password'})
        self.post('/cards', {'title': 'Test card'})
        with db() as con:
            self.card, slug = con.execute('SELECT id,slug FROM cards').fetchone()
        self.prefix = '/c/' + slug

    def post(self, path, data=None):
        with self.client.session_transaction(base_url='https://localhost') as session:
            csrf = session['token']
        return self.client.post(path, data={'token': csrf, **(data or {})}, base_url='https://localhost')

    def test_health_and_editor_with_remote_storage(self):
        self.assertEqual(self.client.get('/health').data, b'ok')
        response = self.client.get(self.prefix + '/admin', base_url='https://localhost')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'data-remote-media="1"', response.data)
        with db() as con:
            self.assertIsNone(con.prepare_threshold)
            self.assertEqual(con.execute('SHOW statement_timeout').fetchone()[0], '15s')

    def test_upload_permission_csrf_and_limits(self):
        path = self.prefix + '/admin/uploads'
        self.assertEqual(self.client.post(path, data={}).status_code, 403)
        guest = app.test_client()
        guest.get('/login')
        with guest.session_transaction() as session:
            csrf = session['token']
        self.assertEqual(guest.post(path, data={'token': csrf}).status_code, 404)
        with patch('media_storage.api') as api:
            response = self.post(path, {'field': 'cover', 'filename': 'malware.svg', 'size': '10'})
            self.assertEqual(response.status_code, 400)
            response = self.post(path, {'field': 'cover', 'filename': 'photo.jpg', 'size': str(16*1024**2)})
            self.assertEqual(response.status_code, 400)
            api.assert_not_called()

    def test_signed_upload_proof_is_bound_to_card_field_and_actual_file(self):
        with patch('media_storage.api', return_value={'url': '/object/upload/sign/test?token=limited'}):
            response = self.post(self.prefix + '/admin/uploads',
                                 {'field': 'cover', 'filename': 'photo.jpg', 'size': '123'})
        self.assertEqual(response.status_code, 200)
        signed = response.get_json()
        self.assertNotIn('fake-server-only-key', response.get_data(as_text=True))
        proof = signed['proof']
        with patch('media_storage.api', return_value={'size': 123, 'content_type': 'image/jpeg'}):
            name = media_storage.verify_upload(proof, self.card, 'cover', app.secret_key)
            self.assertTrue(name.endswith('.jpg'))
            for card, field in ((self.card + 1, 'cover'), (self.card, 'music')):
                with self.assertRaises(Exception) as error:
                    media_storage.verify_upload(proof, card, field, app.secret_key)
                self.assertEqual(error.exception.code, 400)
        with patch('media_storage.api', return_value={'size': 999, 'content_type': 'image/jpeg'}):
            with self.assertRaises(Exception) as error:
                media_storage.verify_upload(proof, self.card, 'cover', app.secret_key)
            self.assertEqual(error.exception.code, 400)

    def test_private_media_publish_and_unpublish(self):
        name = 'a'*32 + '.jpg'
        media = self.prefix + '/media/' + name
        content = json.dumps({'cover': media, 'photos': []})
        with db() as con:
            con.execute('INSERT INTO site VALUES (%s,2,%s)', (self.card, content))
        guest = app.test_client()
        with patch('media_storage.api', return_value={'signedURL': '/object/sign/test?token=limited'}) as api:
            self.assertEqual(guest.get(media).status_code, 404)
            api.assert_not_called()
            owner_response = self.client.get(media, base_url='https://localhost')
            self.assertEqual(owner_response.status_code, 302)
            self.assertEqual(owner_response.headers['Cache-Control'], 'private, no-store')
            with db() as con:
                con.execute('INSERT INTO site VALUES (%s,1,%s)', (self.card, content))
            self.assertEqual(guest.get(media).status_code, 302)
            self.assertEqual(guest.get(self.prefix + '/').status_code, 200)
            self.assertEqual(guest.get(self.prefix + '/media/' + 'b'*32 + '.jpg').status_code, 404)
            with db() as con:
                slug = con.execute('SELECT slug FROM cards WHERE id=%s', (self.card,)).fetchone()[0]
            self.post('/cards/' + slug + '/unpublish')
            self.assertEqual(guest.get(media).status_code, 404)

    def test_save_uploaded_file_as_draft_then_publish(self):
        with patch('media_storage.api', return_value={'url': '/object/upload/sign/test?token=limited'}):
            ticket = self.post(self.prefix + '/admin/uploads',
                               {'field': 'cover', 'filename': 'photo.jpg', 'size': '123'}).get_json()
        form = dict(groom='Groom', bride='Bride', note='Welcome', theme='gold',
                    agenda_id='event-1', agenda_title='Wedding', agenda_kind='ceremony',
                    agenda_side='', agenda_date='2027-12-18', agenda_time='17:30',
                    agenda_welcome='', agenda_venue='Venue', agenda_address='',
                    agenda_maps='', agenda_lunar='', schedule_main='event-1',
                    uploaded_cover=ticket['proof'], action='draft')
        with patch('media_storage.api', return_value={'size': 123, 'content_type': 'image/jpeg'}):
            response = self.post(self.prefix + '/admin', form)
        self.assertEqual(response.status_code, 302)
        with db() as con:
            row = con.execute('SELECT id,content FROM site WHERE card_id=%s', (self.card,)).fetchone()
        self.assertEqual(row[0], 2)
        cover = json.loads(row[1])['cover']
        self.assertTrue(cover.startswith(self.prefix + '/media/'))
        del form['uploaded_cover']
        form['action'] = 'publish'
        self.post(self.prefix + '/admin', form)
        with db() as con:
            rows = con.execute('SELECT id,content FROM site WHERE card_id=%s', (self.card,)).fetchall()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][0], 1)
        self.assertEqual(json.loads(rows[0][1])['cover'], cover)

    def test_storage_outage_returns_retryable_error(self):
        with patch('media_storage.api', side_effect=media_storage.MediaError('not logged')):
            response = self.post(self.prefix + '/admin/uploads',
                                 {'field': 'music', 'filename': 'song.mp3', 'size': '123'})
        self.assertEqual(response.status_code, 502)
        self.assertNotIn(b'fake-server-only-key', response.data)


if __name__ == '__main__':
    unittest.main()
