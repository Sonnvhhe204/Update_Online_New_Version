import os
import hashlib
import shutil
import threading
import webbrowser

from datetime import datetime, timedelta, timezone
from typing import Optional, List

from fastapi import (
    FastAPI,
    UploadFile,
    File,
    Form,
    HTTPException,
    Header,
    Request,
    Depends,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from pydantic import BaseModel

from sqlalchemy import (
    create_engine,
    Column,
    Integer,
    String,
    DateTime,
    Boolean,
)

from sqlalchemy.orm import declarative_base, sessionmaker, Session

# =========================================================
# CONFIG
# =========================================================

SERVER_HOST = "0.0.0.0"
SERVER_PORT = 4444

# PUBLIC_HOST = "127.0.0.1"
# BASE_URL = f"http://{PUBLIC_HOST}:{SERVER_PORT}"

PUBLIC_HOST = "fas.fsemi.vn"
BASE_URL = f"https://{PUBLIC_HOST}"

DATABASE_URL = "sqlite:///./update_server.db"

RELEASE_DIR = "releases"
STATIC_DIR = "static"

ADMIN_USERNAME = "admin"
ADMIN_PASSWORD = "password"
ADMIN_TOKEN = "SUPER_SECRET_ADMIN_TOKEN"

os.makedirs(RELEASE_DIR, exist_ok=True)
os.makedirs(STATIC_DIR, exist_ok=True)

# =========================================================
# FASTAPI
# =========================================================

app = FastAPI(
    title="OTA Update Server",
    version="1.0.0",
)

# =========================================================
# CORS
# =========================================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "*",
    ],
    allow_methods=["*"],
    allow_headers=["*"],
    allow_credentials=False,
)

# =========================================================
# STATIC
# =========================================================

app.mount(
    "/static",
    StaticFiles(directory=STATIC_DIR),
    name="static",
)

# =========================================================
# DATABASE
# =========================================================

Base = declarative_base()

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)

# =========================================================
# DATABASE MODELS
# =========================================================

class Device(Base):
    __tablename__ = "devices"

    id = Column(Integer, primary_key=True, index=True)

    device_id = Column(String, unique=True, index=True)

    current_version = Column(String)
    hostname = Column(String)
    ip = Column(String)

    app_name = Column(String)
    port = Column(Integer)

    last_seen = Column(DateTime)


class Release(Base):
    __tablename__ = "releases"

    id = Column(Integer, primary_key=True, index=True)

    version = Column(String, unique=True)

    filename = Column(String)

    sha256 = Column(String)

    release_notes = Column(String)

    force_update = Column(Boolean, default=False)

    size_bytes = Column(Integer)

    uploaded_at = Column(DateTime)

# =========================================================
# CREATE TABLES
# =========================================================

Base.metadata.create_all(bind=engine)

# =========================================================
# Pydantic Models
# =========================================================

class LoginRequest(BaseModel):
    username: str
    password: str


class DeviceReportRequest(BaseModel):
    device_id: str
    version: str

    name: Optional[str] = None
    port: Optional[int] = None

    hostname: Optional[str] = None
    ip: Optional[str] = None

    timestamp: Optional[str] = None


class DeviceCreateRequest(BaseModel):
    device_id: str
    version: Optional[str] = "0.0.0"

    name: Optional[str] = None
    port: Optional[int] = None

    hostname: Optional[str] = None
    ip: Optional[str] = None

    timestamp: Optional[str] = None

# =========================================================
# DEPENDENCY
# =========================================================

def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()

# =========================================================
# HELPERS
# =========================================================

def parse_version(version: str):
    try:
        return tuple(map(int, version.replace("v", "").split(".")))
    except:
        return (0, 0, 0)


def is_newer_version(new_version: str, current_version: str):
    return parse_version(new_version) > parse_version(current_version)


def calculate_sha256(file_path: str):
    sha256_hash = hashlib.sha256()

    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(4096), b""):
            sha256_hash.update(chunk)

    return sha256_hash.hexdigest()


def is_device_online(last_seen: Optional[datetime]):
    if not last_seen:
        return False

    return datetime.utcnow() - last_seen < timedelta(seconds=30)


def verify_admin_token(authorization: Optional[str]):
    if authorization != f"Bearer {ADMIN_TOKEN}":
        raise HTTPException(
            status_code=401,
            detail="Unauthorized",
        )


def remove_release_file(filename: str) -> bool:
    file_path = os.path.join(RELEASE_DIR, filename)

    try:
        if os.path.exists(file_path):
            os.remove(file_path)
            return True
    except OSError:
        pass

    return False


def parse_device_timestamp(timestamp: Optional[str]) -> datetime:
    if not timestamp:
        return datetime.utcnow()

    try:
        if timestamp.endswith("Z"):
            timestamp = timestamp[:-1] + "+00:00"
        parsed = datetime.fromisoformat(timestamp)
        if parsed.tzinfo is not None:
            parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)
        return parsed
    except ValueError:
        return datetime.utcnow()

# =========================================================
# STARTUP
# =========================================================

@app.on_event("startup")
async def startup_event():

    def open_browser():
        import time

        time.sleep(1)

        try:
            webbrowser.open(f"http://{PUBLIC_HOST}:{SERVER_PORT}/static/")
        except:
            pass

    threading.Thread(
        target=open_browser,
        daemon=True,
    ).start()

# =========================================================
# ROOT
# =========================================================

@app.get("/")
async def root():
    index_path = os.path.join(STATIC_DIR, "index.html")

    if os.path.exists(index_path):
        return FileResponse(index_path)

    return {
        "message": "OTA Update Server Running"
    }

# =========================================================
# ADMIN LOGIN
# =========================================================

@app.post("/admin/login")
async def admin_login(payload: LoginRequest):

    if (
        payload.username == ADMIN_USERNAME
        and payload.password == ADMIN_PASSWORD
    ):
        return {
            "access_token": ADMIN_TOKEN,
            "token_type": "bearer",
        }

    raise HTTPException(
        status_code=401,
        detail="Invalid credentials",
    )

# =========================================================
# ADMIN DEVICES
# =========================================================

@app.get("/admin/devices")
async def list_devices(
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db),
):

    verify_admin_token(authorization)

    devices = db.query(Device).all()

    result = []

    for device in devices:

        result.append({
            "device_id": device.device_id,
            "hostname": device.hostname,
            "ip": device.ip,
            "current_version": device.current_version,
            "port": device.port,
            "last_seen": (
                device.last_seen.isoformat()
                if device.last_seen
                else None
            ),
            "online": is_device_online(device.last_seen),
        })

    return {
        "devices": result
    }

# =========================================================
# ADMIN REGISTER DEVICE

@app.post("/admin/devices")
async def register_device(
    payload: DeviceCreateRequest,
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db),
):

    verify_admin_token(authorization)

    existing = (
        db.query(Device)
        .filter(Device.device_id == payload.device_id)
        .first()
    )

    if existing:
        raise HTTPException(
            status_code=400,
            detail="Device already exists",
        )

    device = Device(
        device_id=payload.device_id,
        current_version=payload.version or "0.0.0",
        hostname=payload.hostname,
        ip=payload.ip,
        app_name=payload.name,
        port=payload.port,
        last_seen=parse_device_timestamp(payload.timestamp),
    )

    db.add(device)
    db.commit()

    return {
        "success": True,
        "message": "Device registered",
        "device_id": payload.device_id,
    }


# =========================================================
# ADMIN DELETE DEVICE

@app.delete("/admin/devices/{device_id}")
async def delete_device(
    device_id: str,
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db),
):

    verify_admin_token(authorization)

    device = (
        db.query(Device)
        .filter(Device.device_id == device_id)
        .first()
    )

    if not device:
        raise HTTPException(
            status_code=404,
            detail="Device not found",
        )

    db.delete(device)
    db.commit()

    return {
        "success": True,
        "message": "Device deleted",
        "device_id": device_id,
    }

# =========================================================
# ADMIN RELEASES
# =========================================================

@app.get("/admin/releases")
async def list_releases(
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db),
):

    verify_admin_token(authorization)

    releases = db.query(Release).all()

    result = []

    for release in releases:

        result.append({
            "id": release.id,
            "version": release.version,
            "filename": release.filename,
            "sha256": release.sha256,
            "release_notes": release.release_notes,
            "force_update": release.force_update,
            "size_bytes": release.size_bytes,
            "uploaded_at": (
                release.uploaded_at.isoformat()
                if release.uploaded_at
                else None
            ),
        })

    result.sort(
        key=lambda x: parse_version(x["version"]),
        reverse=True,
    )

    return {
        "releases": result
    }

# =========================================================
# ADMIN DELETE RELEASE

@app.delete("/admin/releases/{version}")
async def delete_release(
    version: str,
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db),
):

    verify_admin_token(authorization)

    release = (
        db.query(Release)
        .filter(Release.version == version)
        .first()
    )

    if not release:
        raise HTTPException(
            status_code=404,
            detail="Release not found",
        )

    file_deleted = remove_release_file(release.filename)

    db.delete(release)
    db.commit()

    return {
        "success": True,
        "message": "Release deleted",
        "version": version,
        "filename": release.filename,
        "file_deleted": file_deleted,
    }

# =========================================================
# ADMIN UPLOAD RELEASE
# =========================================================

@app.post("/admin/upload")
async def upload_release(
    version: str = Form(...),
    release_notes: str = Form(""),
    force_update: bool = Form(False),
    file: UploadFile = File(...),
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db),
):

    verify_admin_token(authorization)

    if not file.filename.endswith(".zip"):
        raise HTTPException(
            status_code=400,
            detail="Only ZIP files allowed",
        )

    existing = (
        db.query(Release)
        .filter(Release.version == version)
        .first()
    )

    if existing:
        raise HTTPException(
            status_code=400,
            detail="Version already exists",
        )

    filename = f"ota-update-{version}.zip"

    save_path = os.path.join(
        RELEASE_DIR,
        filename,
    )

    with open(save_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    sha256 = calculate_sha256(save_path)

    size_bytes = os.path.getsize(save_path)

    release = Release(
        version=version,
        filename=filename,
        sha256=sha256,
        release_notes=release_notes,
        force_update=force_update,
        size_bytes=size_bytes,
        uploaded_at=datetime.utcnow(),
    )

    db.add(release)
    db.commit()

    return {
        "success": True,
        "message": "Upload successful",
        "version": version,
        "url": f"{BASE_URL}/releases/{filename}",
        "sha256": sha256,
        "size_bytes": size_bytes,
    }

# =========================================================
# DEVICE REPORT
# =========================================================

@app.post("/device")
async def report_device(
    payload: DeviceReportRequest,
    request: Request,
    db: Session = Depends(get_db),
):

    client_ip = (
        request.client.host
        if request.client
        else "0.0.0.0"
    )

    device = (
        db.query(Device)
        .filter(Device.device_id == payload.device_id)
        .first()
    )

    if not device:
        raise HTTPException(
            status_code=404,
            detail="Device not registered",
        )

    device.current_version = payload.version
    device.hostname = payload.hostname
    device.ip = payload.ip or client_ip
    device.app_name = payload.name
    device.port = payload.port
    device.last_seen = parse_device_timestamp(payload.timestamp)

    db.commit()

    return {
        "success": True,
        "message": "Device updated",
    }

# =========================================================
# VERSION CHECK
# =========================================================

@app.get("/version")
async def get_version(
    device_id: Optional[str] = None,
    x_device_id: Optional[str] = Header(None),
    db: Session = Depends(get_db),
):

    final_device_id = device_id or x_device_id

    if not final_device_id:
        raise HTTPException(
            status_code=400,
            detail="device_id required",
        )

    device = (
        db.query(Device)
        .filter(Device.device_id == final_device_id)
        .first()
    )

    if not device:
        raise HTTPException(
            status_code=404,
            detail="Device not registered",
        )

    releases = db.query(Release).all()

    if not releases:
        return {
            "version": device.current_version
        }

    releases.sort(
        key=lambda x: parse_version(x.version),
        reverse=True,
    )

    latest_release = releases[0]

    if not is_newer_version(
        latest_release.version,
        device.current_version,
    ):
        return {
            "version": device.current_version
        }

    return {
        "version": latest_release.version,
        "url": f"{BASE_URL}/releases/{latest_release.filename}",
        "sha256": latest_release.sha256,
        "release_notes": latest_release.release_notes,
        "force_update": latest_release.force_update,
        "size_bytes": latest_release.size_bytes,
        "device_id": final_device_id,
        "files_exclude_from_update": [
            "settings.json",
            "fp_database.json",
            "logs/",
            "tessdata/",
        ],
    }

# =========================================================
# PUBLIC RELEASE DOWNLOAD
# =========================================================

@app.get("/releases/{filename}")
async def download_release(filename: str):

    file_path = os.path.join(
        RELEASE_DIR,
        filename,
    )

    if not os.path.exists(file_path):
        raise HTTPException(
            status_code=404,
            detail="File not found",
        )

    return FileResponse(
        path=file_path,
        filename=filename,
        media_type="application/octet-stream",
    )

# =========================================================
# MAIN
# =========================================================

if __name__ == "__main__":

    import uvicorn

    print(f"""
=========================================
OTA Update Server
=========================================

Server:
{BASE_URL}

Dashboard:
http://{PUBLIC_HOST}:{SERVER_PORT}/static/

=========================================
""")

    uvicorn.run(
        "Update:app",
        host=SERVER_HOST,
        port=SERVER_PORT,
        reload=True,
    )