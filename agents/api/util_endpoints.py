from fastapi import APIRouter
from fastapi.responses import JSONResponse

router = APIRouter()


@router.get('/healthz')
async def health():
    return JSONResponse(content={"status": "ok"})
