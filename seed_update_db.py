import hashlib
import os
import zipfile
from datetime import datetime, timezone

from Update import Base, engine, RELEASE_DIR, SessionLocal, Device, Release


SAMPLE_RELEASES = [
    {
        'version': '1.0.0',
        'release_notes': 'Initial OTA release.',
        'force_update': False,
        'files': {
            'README.txt': 'Release 1.0.0\nInitial OTA package.',
        },
    },
    {
        'version': '1.1.0',
        'release_notes': 'Bug fixes and performance improvements.',
        'force_update': False,
        'files': {
            'README.txt': 'Release 1.1.0\nUpdated package with fixes.',
        },
    },
    {
        'version': '2.0.0',
        'release_notes': 'Major upgrade with new features.',
        'force_update': True,
        'files': {
            'README.txt': 'Release 2.0.0\nMajor feature release.',
        },
    },
]

SAMPLE_DEVICES = [
    {
        'device_id': 'device-001',
        'current_version': '1.0.0',
        'hostname': 'device-001.local',
        'ip': '192.168.1.101',
        'app_name': 'device-updater',
        'port': 8080,
        'last_seen': datetime.now(timezone.utc),
    },
    {
        'device_id': 'device-002',
        'current_version': '1.1.0',
        'hostname': 'device-002.local',
        'ip': '192.168.1.102',
        'app_name': 'device-updater',
        'port': 8081,
        'last_seen': datetime.now(timezone.utc),
    },
]


def calculate_sha256(file_path: str) -> str:
    sha256_hash = hashlib.sha256()
    with open(file_path, 'rb') as f:
        for chunk in iter(lambda: f.read(4096), b''):
            sha256_hash.update(chunk)
    return sha256_hash.hexdigest()


def create_release_file(release: dict) -> str:
    os.makedirs(RELEASE_DIR, exist_ok=True)
    filename = f"ota-update-{release['version']}.zip"
    path = os.path.join(RELEASE_DIR, filename)
    if not os.path.exists(path):
        with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
            for name, content in release['files'].items():
                z.writestr(name, content)
    return path


def seed_database() -> None:
    print('Seeding database...')
    Base.metadata.create_all(bind=engine)

    session = SessionLocal()
    try:
        added_releases = 0
        updated_releases = 0
        for release_data in SAMPLE_RELEASES:
            file_path = create_release_file(release_data)
            sha256 = calculate_sha256(file_path)
            size_bytes = os.path.getsize(file_path)

            existing = session.query(Release).filter(Release.version == release_data['version']).first()
            if existing:
                existing.filename = os.path.basename(file_path)
                existing.sha256 = sha256
                existing.release_notes = release_data['release_notes']
                existing.force_update = release_data['force_update']
                existing.size_bytes = size_bytes
                existing.uploaded_at = datetime.now(timezone.utc)
                updated_releases += 1
            else:
                session.add(
                    Release(
                        version=release_data['version'],
                        filename=os.path.basename(file_path),
                        sha256=sha256,
                        release_notes=release_data['release_notes'],
                        force_update=release_data['force_update'],
                        size_bytes=size_bytes,
                        uploaded_at=datetime.now(timezone.utc),
                    )
                )
                added_releases += 1

        added_devices = 0
        updated_devices = 0
        for device_data in SAMPLE_DEVICES:
            existing = session.query(Device).filter(Device.device_id == device_data['device_id']).first()
            if existing:
                existing.current_version = device_data['current_version']
                existing.hostname = device_data['hostname']
                existing.ip = device_data['ip']
                existing.app_name = device_data['app_name']
                existing.port = device_data['port']
                existing.last_seen = device_data['last_seen']
                updated_devices += 1
            else:
                session.add(Device(**device_data))
                added_devices += 1

        session.commit()
        print(f'Releases added: {added_releases}, updated: {updated_releases}')
        print(f'Devices added: {added_devices}, updated: {updated_devices}')
        print('Sample data seeding complete.')
    finally:
        session.close()


if __name__ == '__main__':
    seed_database()
