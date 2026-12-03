from http import HTTPStatus

from fastapi import FastAPI, HTTPException, Request , status
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPExceptions
from fastapi.responses import JSONResponse, RedirectResponse

from app.data.cache import lifespan
from app.routers import access


from uuid import uuid4

from app.schemas import ProblemDetail

app = FastAPI(lifespan=lifespan)


@app.exception_handler(StarletteHTTPExceptions)
async def http_exception_handler(request : Request , exc : HTTPException):
    status_code = exc.status_code
    problem = ProblemDetail(
        title=HTTPStatus(status_code).phrase,
        status=status_code,
        detail=exc.detail,
        instance=request.url.path
    )

    return JSONResponse(
        status_code=status_code,
        content=problem.model_dump()
    )

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Return input-validation failures in the same RFC 7807 shape as every other error."""
    first = exc.errors()[0] if exc.errors() else {}
    field = ".".join(str(part) for part in first.get("loc", ()))
    problem = ProblemDetail(
        title="Unprocessable Content",
        status=422,
        detail=f"{field}: {first.get('msg', 'invalid input')}",
        instance=request.url.path,
    )
    return JSONResponse(status_code=422, content=problem.model_dump())


@app.middleware("http")
async def request_id_middleware(request : Request , call_next):
    id = uuid4()
    request.state.request_id = id
    response = await call_next(request)
    return response  



@app.get("/health")
async def health(request: Request):
    """Liveness + dependency check: reports whether Redis answers a PING."""
    try:
        await request.app.state.redis.ping()
    except Exception:
        return JSONResponse(status_code=503, content={"status": "degraded", "redis": "unreachable"})
    return {"status": "ok", "redis": "connected"}


@app.get("/")
async def main():
    return RedirectResponse(url="/urls" , status_code=status.HTTP_308_PERMANENT_REDIRECT)



app.include_router(access.router)
