import os
import sys
import tempfile
import threading
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from converter import gerar_csv_shopify

app = FastAPI(title="Shopify Converter API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

JOBS = {}


def _salvar_upload(upload: UploadFile, destino_dir: str) -> str:
    caminho = os.path.join(destino_dir, upload.filename)
    with open(caminho, "wb") as f:
        f.write(upload.file.read())
    return caminho


def _rodar_job(job_id, caracteristicas_path, imagens_path, precos_path, divisor, markup_percent):
    job = JOBS[job_id]

    def progress_cb(feitos, total):
        job["progress"] = feitos
        job["total"] = total

    try:
        df_saida, erros = gerar_csv_shopify(
            caracteristicas_path,
            imagens_path,
            precos_path,
            divisor=divisor,
            markup_percent=markup_percent,
            progress_cb=progress_cb,
        )
        saida_path = os.path.join(tempfile.gettempdir(), f"shopify_export_{job_id}.csv")
        df_saida.to_csv(saida_path, index=False, sep=",", encoding="utf-8")

        job["status"] = "done"
        job["file_path"] = saida_path
        job["produtos"] = int(df_saida["Handle"].nunique())
        job["linhas"] = int(len(df_saida))
        job["erros"] = erros
    except Exception as e:
        job["status"] = "error"
        job["error"] = str(e)


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.post("/api/jobs")
def criar_job(
    caracteristicas: UploadFile = File(...),
    imagens: UploadFile = File(...),
    precos: UploadFile = File(None),
    divisor: float = Form(5.0),
    markup_percent: float = Form(20.0),
):
    job_id = str(uuid.uuid4())
    tmp_dir = tempfile.mkdtemp(prefix=f"job_{job_id}_")

    caracteristicas_path = _salvar_upload(caracteristicas, tmp_dir)
    imagens_path = _salvar_upload(imagens, tmp_dir)
    precos_path = _salvar_upload(precos, tmp_dir) if precos is not None else None

    JOBS[job_id] = {
        "status": "processing",
        "progress": 0,
        "total": 0,
        "file_path": None,
        "error": None,
    }

    thread = threading.Thread(
        target=_rodar_job,
        args=(job_id, caracteristicas_path, imagens_path, precos_path, divisor, markup_percent),
        daemon=True,
    )
    thread.start()

    return {"job_id": job_id}


@app.get("/api/jobs/{job_id}")
def status_job(job_id: str):
    job = JOBS.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job não encontrado")
    return {k: v for k, v in job.items() if k != "file_path"}


@app.get("/api/jobs/{job_id}/download")
def download_job(job_id: str):
    job = JOBS.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job não encontrado")
    if job["status"] != "done":
        raise HTTPException(status_code=409, detail="Job ainda não terminou")
    return FileResponse(
        job["file_path"],
        filename="shopify_export.csv",
        media_type="text/csv",
    )
