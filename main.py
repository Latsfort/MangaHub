from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager
from db import migrate,db

@asynccontextmanager
async def lifespan(app):
 migrate()
 yield

app=FastAPI(lifespan=lifespan)

@app.get("/api/health")
def health():
 with db() as c: c.execute("select 1 from chapters")
 return {"status":"ok"}

app.mount("/",StaticFiles(directory="dist",html=True,check_dir=False))
