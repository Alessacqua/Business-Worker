"""
API interne du worker vidéo (appelée par n8n).

  POST /jobs              -> ajoute une vidéo à la file d'attente
  GET  /jobs/{id}         -> état : queued | processing | uploading | done | error
  GET  /jobs/{id}/video   -> télécharge le .mp4 (gardé KEEP_DAYS jours)
  GET  /health            -> pour vérifier que le worker tourne

Une seule vidéo est fabriquée à la fois (file d'attente intégrée, sans Redis).
Chaque requête doit porter l'en-tête  X-API-Key: <API_KEY>.
"""
from __future__ import annotations

import json
import os
import queue
import shutil
import subprocess
import threading
import time
import traceback
import urllib.request
from datetime import datetime
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from render import render
from validator import validate_scenario

DATA = Path(os.environ.get("DATA_DIR", "/data"))
JOBS, OUTPUT, WORK = DATA / "jobs", DATA / "output", DATA / "work"
API_KEY = os.environ.get("API_KEY", "")
RCLONE_REMOTE = os.environ.get("RCLONE_REMOTE", "")      # ex : gdrive:usine-videos
KEEP_DAYS = float(os.environ.get("KEEP_DAYS", "3"))
for d in (JOBS, OUTPUT, WORK):
    d.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="Usine – worker vidéo", version="1.0")
q: "queue.Queue[str]" = queue.Queue()
lock = threading.Lock()


# --------------------------------------------------------------- modèles ---
class Chart(BaseModel):
    type: str = "bar"
    title: str | None = None
    labels: list[str]
    values: list[float]
    unit: str = ""
    source: str | None = None


class SegmentIn(BaseModel):
    text: str = Field(min_length=1)
    accent: str | None = None
    image: str | None = None
    chart: Chart | None = None


class JobIn(BaseModel):
    id: str | None = None
    account: str = "default"
    hook: str | None = None
    segments: list[SegmentIn] = Field(min_length=1)
    voice: str | None = None
    speed: float = 1.0
    music: str | None = None
    accent_color: str | None = None
    callback_url: str | None = None     # webhook n8n appelé à la fin
    meta: dict = {}                     # libre : ex. id de ligne NocoDB


# ---------------------------------------------------------------- outils ---
def check_key(x_api_key: str = Header(default="")):
    if not API_KEY or x_api_key != API_KEY:
        raise HTTPException(401, "Clé API manquante ou invalide")


def status_path(job_id: str) -> Path:
    return JOBS / job_id / "status.json"


def read_status(job_id: str) -> dict:
    p = status_path(job_id)
    if not p.exists():
        raise HTTPException(404, "Job inconnu")
    return json.loads(p.read_text())


def write_status(job_id: str, **fields) -> dict:
    with lock:
        p = status_path(job_id)
        st = json.loads(p.read_text()) if p.exists() else {"id": job_id}
        st.update(fields, updated_at=datetime.now().isoformat(timespec="seconds"))
        p.write_text(json.dumps(st, ensure_ascii=False, indent=2))
        return st


def callback(url: str | None, payload: dict) -> None:
    if not url:
        return
    try:
        req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                     headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=20).read()
    except Exception as e:  # le rendu reste valable même si le webhook échoue
        write_status(payload["id"], callback_error=str(e)[:300])


def cleanup_old_outputs() -> None:
    limit = time.time() - KEEP_DAYS * 86400
    for f in OUTPUT.glob("*.mp4"):
        if f.stat().st_mtime < limit:
            f.unlink(missing_ok=True)


# ------------------------------------------------------- boucle de travail ---
def process(job_id: str) -> None:
    job = json.loads((JOBS / job_id / "job.json").read_text())
    out = OUTPUT / f"{job_id}.mp4"
    work = WORK / job_id
    t0 = time.time()
    write_status(job_id, status="processing", started_at=datetime.now().isoformat(timespec="seconds"))
    try:
        info = render(job, work, out)
        drive_path = None
        if RCLONE_REMOTE:
            write_status(job_id, status="uploading")
            day = datetime.now().strftime("%Y-%m-%d")
            drive_path = f"{RCLONE_REMOTE}/{job.get('account', 'default')}/{day}_{job_id}.mp4"
            subprocess.run(["rclone", "copyto", str(out), drive_path], check=True,
                           capture_output=True, text=True, timeout=1800)
        st = write_status(job_id, status="done", drive_path=drive_path,
                          render_seconds=round(time.time() - t0, 1), **info)
    except subprocess.CalledProcessError as e:
        st = write_status(job_id, status="error", error=f"Envoi Drive échoué : {e.stderr[-800:]}")
    except Exception as e:
        st = write_status(job_id, status="error", error=str(e)[-1500:],
                          trace=traceback.format_exc()[-2000:])
    finally:
        shutil.rmtree(work, ignore_errors=True)
        cleanup_old_outputs()
    callback(job.get("callback_url"), {**st, "meta": job.get("meta", {})})


def worker_loop() -> None:
    while True:
        job_id = q.get()
        try:
            process(job_id)
        finally:
            q.task_done()


@app.on_event("startup")
def startup() -> None:
    # reprise après un redémarrage : on remet en file les jobs non terminés
    pending = []
    for st_file in JOBS.glob("*/status.json"):
        st = json.loads(st_file.read_text())
        if st.get("status") in ("queued", "processing", "uploading"):
            pending.append((st.get("created_at", ""), st["id"]))
    for _, job_id in sorted(pending):
        write_status(job_id, status="queued")
        q.put(job_id)
    threading.Thread(target=worker_loop, daemon=True).start()


# ------------------------------------------------------------------- API ---
@app.get("/health")
def health():
    return {"ok": True, "queue": q.qsize()}


@app.post("/jobs", dependencies=[Depends(check_key)])
def create_job(job: JobIn):
    job_id = job.id or datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    job_id = "".join(c for c in job_id if c.isalnum() or c in "-_")[:80]
    if (JOBS / job_id).exists():
        st = read_status(job_id)
        if st.get("status") != "error":
            raise HTTPException(409, f"Le job {job_id} existe déjà (état : {st.get('status')})")
    (JOBS / job_id).mkdir(parents=True, exist_ok=True)
    data = job.model_dump(exclude_none=True)
    data["id"] = job_id
    (JOBS / job_id / "job.json").write_text(json.dumps(data, ensure_ascii=False, indent=2))
    write_status(job_id, status="queued", account=job.account,
                 created_at=datetime.now().isoformat(timespec="seconds"), error=None)
    q.put(job_id)
    return {"id": job_id, "status": "queued", "position": q.qsize()}


@app.get("/jobs/{job_id}", dependencies=[Depends(check_key)])
def get_job(job_id: str):
    return read_status(job_id)


@app.get("/jobs/{job_id}/video", dependencies=[Depends(check_key)])
def get_video(job_id: str):
    f = OUTPUT / f"{job_id}.mp4"
    if not f.exists():
        raise HTTPException(404, "Vidéo non disponible (pas encore prête, ou déjà supprimée)")
    return FileResponse(f, media_type="video/mp4", filename=f"{job_id}.mp4")

@app.post("/v2/validate", dependencies=[Depends(check_key)])
def validate_v2_scenario(scenario: dict, strict: bool = False):
    result = validate_scenario(scenario, strict=strict)
    if not result["valid"]:
        raise HTTPException(422, detail=result)
    return result
CATALOGUE_PATH = Path(__file__).resolve().parent.parent / "Json" / "catalogue.json"


@app.post("/v2/validate", dependencies=[Depends(check_key)])
def validate_v2_scenario(scenario: dict, strict: bool = False):
    catalogue = json.loads(CATALOGUE_PATH.read_text(encoding="utf-8")) if CATALOGUE_PATH.exists() else None
    result = validate_scenario(scenario, catalogue=catalogue, strict=strict)
    if not result["valid"]:
        raise HTTPException(422, detail=result)
    return result
  
from pov import router as pov_router
app.include_router(pov_router)
