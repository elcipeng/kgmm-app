# task 12, pic belva
from fastapi import APIRouter
from app.core.responses import not_ready

router = APIRouter(prefix="/api/entity", tags=["entity"])


@router.get("/{entity_id}")
def entity(entity_id: str):
    return not_ready("entity view", "Belva")
