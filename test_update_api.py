import os
import zipfile
from fastapi.testclient import TestClient
from Update import app, ADMIN_TOKEN, SessionLocal, Device

client = TestClient(app)

ADMIN_HEADERS = {'Authorization': f'Bearer {ADMIN_TOKEN}'}


def check_root():
    resp = client.get('/')
    print('GET / ->', resp.status_code)


def admin_login():
    resp = client.post('/admin/login', json={'username': 'admin', 'password': 'password'})
    print('POST /admin/login ->', resp.status_code, resp.json())


def list_devices():
    resp = client.get('/admin/devices', headers=ADMIN_HEADERS)
    print('GET /admin/devices ->', resp.status_code, resp.json())


def list_releases():
    resp = client.get('/admin/releases', headers=ADMIN_HEADERS)
    print('GET /admin/releases ->', resp.status_code, resp.json())
    return resp.json().get('releases', [])


def register_device_api():
    payload = {
        'device_id': 'test-device',
        'version': '1.0.0',
        'name': 'testapp',
        'hostname': 'testhost',
        'ip': '127.0.0.1',
        'port': 8080,
        'timestamp': '2026-05-20T07:30:00Z',
    }
    resp = client.post('/admin/devices', headers=ADMIN_HEADERS, json=payload)
    print('POST /admin/devices ->', resp.status_code, resp.json())


def report_device():
    payload = {
        'device_id': 'test-device',
        'version': '1.0.0',
        'name': 'testapp',
        'hostname': 'testhost',
        'ip': '127.0.0.1',
        'port': 8080,
        'timestamp': '2026-05-20T07:30:00Z',
    }
    resp = client.post('/device', json=payload)
    print('POST /device ->', resp.status_code, resp.json())


def check_version():
    resp = client.get('/version', params={'device_id': 'test-device'})
    print('GET /version ->', resp.status_code, resp.json())


def upload_dummy_release():
    zip_name = 'test-release-1.1.0.zip'
    if not os.path.exists(zip_name):
        with zipfile.ZipFile(zip_name, 'w') as zipf:
            zipf.writestr('dummy.txt', 'hello world')

    with open(zip_name, 'rb') as fp:
        resp = client.post(
            '/admin/upload',
            headers=ADMIN_HEADERS,
            data={'version': '1.1.0', 'release_notes': 'Test release', 'force_update': 'false'},
            files={'file': (zip_name, fp, 'application/zip')},
        )
    print('POST /admin/upload ->', resp.status_code, resp.json())


def download_release(release_name):
    resp = client.get(f'/releases/{release_name}')
    print(f'GET /releases/{release_name} ->', resp.status_code, 'size=', len(resp.content))


if __name__ == '__main__':
    check_root()
    admin_login()
    register_device_api()
    list_devices()
    list_releases()
    report_device()
    check_version()
    upload_dummy_release()
    releases = list_releases()
    if releases:
        download_release(releases[0]['filename'])
