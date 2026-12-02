# format respons seragam untuk semua endpoint
from typing import Any
from fastapi.responses import JSONResponse


def ok(data: Any) -> dict:
    return {"ok": True, "data": data}


def fail(message: str, status: int = 400) -> JSONResponse:
    return JSONResponse({"ok": False, "error": message}, status_code=status)


def not_ready(feature: str, pic: str) -> JSONResponse:
    return fail(f"fitur {feature} belum dibuat (PIC {pic})", 501)
