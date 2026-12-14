from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager
from db import migrate,db
from providers import source,catalog,allowed_domains
from fastapi import HTTPException,Request
from pydantic import BaseModel,ConfigDict

@asynccontextmanager
async def lifespan(app):
 migrate()
 allowed_domains()
 source.scan()
 yield

app=FastAPI(lifespan=lifespan)

@app.get("/api/health")
def health():
 with db() as c: c.execute("select 1 from chapters")
 return {"status":"ok"}

class Empty(BaseModel):
 model_config=ConfigDict(extra="forbid")

@app.middleware("http")
async def local_only(request:Request,call_next):
 from starlette.responses import Response
 if request.url.hostname not in ("localhost","127.0.0.1","testserver") or (request.method=="POST" and (request.headers.get("content-type")!="application/json" or request.headers.get("sec-fetch-site","same-origin")!="same-origin")):
  return Response(status_code=403)
 return await call_next(request)

@app.get("/api/catalog")
def index():
 return catalog()

@app.get("/api/search")
def search(q:str=""):
 return [source.get_series(t) for t in source.search(q)]

@app.post("/api/scan")
def scan(body:Empty):
 try: source.scan()
 except (OSError,ValueError) as e:raise HTTPException(400,"Import impossible, vérifiez les chemins et permissions.") from e
 return catalog()

app.mount("/",StaticFiles(directory="dist",html=True,check_dir=False))
