# task 14, pic aydin
from fastapi import APIRouter
from app.core.responses import not_ready

router = APIRouter(prefix="/api/search", tags=["search"])


@router.get("")
def search(q: str = ""):
    return not_ready("search", "Aydin")
