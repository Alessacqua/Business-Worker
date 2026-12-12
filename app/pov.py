"""
Série POV BD (kit 2) : routes ajoutées au worker, sans toucher au reste.

  POST /pov/validate      -> vérifie un scénario POV (validateur du kit, sur Modal). {"_consigne": true} renvoie la consigne à jour.
  POST /pov/jobs          -> fabrique l'épisode sur Modal (cartes T4), l'envoie sur Drive, puis appelle callback_url
  GET  /pov/jobs/{id}     -> état : queued | processing | uploading | done | error

Les vidéos POV ont leur propre file d'attente (une à la fois) : elles ne bloquent pas les autres niches.
Besoin : le paquet « modal » (requirements.txt) et MODAL_TOKEN_ID / MODAL_TOKEN_SECRET dans l'environnement.
Aucune clé dans ce fichier.
"""
from __future__ import annotations

import json
import os
import queue
import subprocess
import threading
import time
import traceback
import urllib.request
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel

DATA = Path(os.environ.get("DATA_DIR", "/data"))
POV_JOBS = DATA / "pov-jobs"
POV_OUT = DATA / "output"
API_KEY = os.environ.get("API_KEY", "")
RCLONE_REMOTE = os.environ.get("RCLONE_REMOTE", "")
MODAL_APP = os.environ.get("MODAL_APP", "pov-bd")
POV_JOBS.mkdir(parents=True, exist_ok=True)
POV_OUT.mkdir(parents=True, exist_ok=True)

router = APIRouter()
q: "queue.Queue[str]" = queue.Queue()
lock = threading.Lock()


class PovJobIn(BaseModel):
    id: str | None = None
    account: str = "pov-bd"
    scenario: dict
    voix: bool = False
    callback_url: str | None = None
    meta: dict = {}


def check_key(x_api_key: str) -> None:
    if not API_KEY or x_api_key != API_KEY:
        raise HTTPException(401, "Clé API manquante ou invalide")


def modal_fn(name: str):
    import modal  # importé ici : le worker démarre même si modal manque
    return modal.Function.from_name(MODAL_APP, name)


def status_file(job_id: str) -> Path:
    return POV_JOBS / job_id / "status.json"


def write_status(job_id: str, **fields) -> dict:
    with lock:
        p = status_file(job_id)
        st = json.loads(p.read_text()) if p.exists() else {"id": job_id}
        st.update(fields, updated_at=datetime.now().isoformat(timespec="seconds"))
        p.write_text(json.dumps(st, ensure_ascii=False, indent=2))
        return st


def callback(url: str | None, payload: dict) -> None:
    if not url:
        return
    try:
        req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=20).read()
    except Exception as e:
        write_status(payload["id"], callback_error=str(e)[:300])


def process(job_id: str) -> None:
    job = json.loads((POV_JOBS / job_id / "job.json").read_text())
    out = POV_OUT / f"{job_id}.mp4"
    t0 = time.time()
    write_status(job_id, status="processing", started_at=datetime.now().isoformat(timespec="seconds"))
    try:
        res = modal_fn("produire").remote(json.dumps(job["scenario"], ensure_ascii=False).encode(), bool(job.get("voix")))
        out.write_bytes(res["video-1080p.mp4"])
        drive_path = None
        if RCLONE_REMOTE:
            write_status(job_id, status="uploading")
            day = datetime.now().strftime("%Y-%m-%d")
            drive_path = f"{RCLONE_REMOTE}/{job.get('account', 'pov-bd')}/{day}_{job_id}.mp4"
            subprocess.run(["rclone", "copyto", str(out), drive_path], check=True, capture_output=True, text=True, timeout=1800)
        st = write_status(job_id, status="done", drive_path=drive_path, render_seconds=round(time.time() - t0, 1),
                          size_mb=round(out.stat().st_size / 1e6, 1), voix=res.get("voix"), duree_s=res.get("duree_s"))
    except subprocess.CalledProcessError as e:
        st = write_status(job_id, status="error", error=f"Envoi Drive échoué : {e.stderr[-800:]}")
    except Exception as e:
        st = write_status(job_id, status="error", error=str(e)[-1500:], trace=traceback.format_exc()[-2000:])
    callback(job.get("callback_url"), {**st, "meta": job.get("meta", {})})


def loop() -> None:
    while True:
        job_id = q.get()
        try:
            process(job_id)
        finally:
            q.task_done()


def start() -> None:
    for f in POV_JOBS.glob("*/status.json"):  # reprise après un redémarrage
        st = json.loads(f.read_text())
        if st.get("status") in ("queued", "processing", "uploading"):
            write_status(st["id"], status="queued")
            q.put(st["id"])
    threading.Thread(target=loop, daemon=True).start()


start()


@router.post("/pov/validate")
def pov_validate(scenario: dict, x_api_key: str = Header(default="")):
    check_key(x_api_key)
    result = modal_fn("valider").remote(json.dumps(scenario, ensure_ascii=False).encode())
    if not result.get("ok"):
        raise HTTPException(422, detail=result)
    return result


@router.post("/pov/jobs")
def pov_job(job: PovJobIn, x_api_key: str = Header(default="")):
    check_key(x_api_key)
    job_id = job.id or "pov-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    job_id = "".join(c for c in job_id if c.isalnum() or c in "-_")[:80]
    if status_file(job_id).exists() and json.loads(status_file(job_id).read_text()).get("status") != "error":
        raise HTTPException(409, f"Le job {job_id} existe déjà")
    (POV_JOBS / job_id).mkdir(parents=True, exist_ok=True)
    (POV_JOBS / job_id / "job.json").write_text(json.dumps({**job.model_dump(), "id": job_id}, ensure_ascii=False, indent=2))
    write_status(job_id, status="queued", account=job.account, created_at=datetime.now().isoformat(timespec="seconds"), error=None)
    q.put(job_id)
    return {"id": job_id, "status": "queued", "position": q.qsize()}


@router.get("/pov/jobs/{job_id}")
def pov_status(job_id: str, x_api_key: str = Header(default="")):
    check_key(x_api_key)
    if not status_file(job_id).exists():
        raise HTTPException(404, "Job inconnu")
    return json.loads(status_file(job_id).read_text())
