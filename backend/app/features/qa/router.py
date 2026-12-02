# task 15 dan 16, pic abid
from fastapi import APIRouter
from pydantic import BaseModel
from app.core.responses import not_ready

router = APIRouter(prefix="/api/qa", tags=["qa"])


class QuestionIn(BaseModel):
    question: str


@router.post("")
def ask(body: QuestionIn):
    return not_ready("chat qa", "Abid")
