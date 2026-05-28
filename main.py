import os
from typing import Optional
from fastapi import FastAPI, Query
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from backend.data_service import get_garbage_flow, get_garbage_types

app = FastAPI(title="全市垃圾流向可视化看板", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/")
async def root():
    index_path = os.path.join(STATIC_DIR, "index.html")
    return FileResponse(index_path)


@app.get("/api/v1/garbage/flow")
async def api_garbage_flow(
    type: Optional[str] = Query(None, description="垃圾类型筛选，如：厨余垃圾、可回收物、其他垃圾、有害垃圾")
):
    result = get_garbage_flow(type)
    return result


@app.get("/api/v1/garbage/types")
async def api_garbage_types():
    types = get_garbage_types()
    return {"types": types}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8081, reload=True)
