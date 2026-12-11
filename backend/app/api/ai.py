from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field

from app.ai.assistant import ask_coach, ask_parent
from app.ai.payment_matching import ALLOWED_TYPES, analyse_screenshot
from app.ai.report_generator import monthly_report
from app.core.permissions import DB, CurrentCoach, CurrentUser, assert_can_view_child, child_ids_for_parent
from app.models import Child
from app.schemas.billing import EvidenceOut

router = APIRouter(prefix="/ai", tags=["ai"])


class QueryIn(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    child_id: str | None = None


class QueryOut(BaseModel):
    answer: str
    intent: str
    data: dict
    source: str
    period: str | None
    used_llm: bool


class MonthlyIn(BaseModel):
    year: int
    month: int = Field(ge=1, le=12)
    child_id: str | None = Field(default=None, description="Omit for all of your children")


@router.post("/payment/extract", response_model=EvidenceOut)
async def extract_payment(db: DB, user: CurrentUser, file: UploadFile | None = File(default=None),
                          ocr_text: str | None = Form(default=None)):
    """Preview what would be extracted from a screenshot. Stores nothing."""
    data = None
    if file is not None:
        if file.content_type not in ALLOWED_TYPES:
            raise HTTPException(415, "Upload a PNG, JPEG or WEBP screenshot")
        data = await file.read()
    elif not ocr_text:
        raise HTTPException(422, "Send a file or ocr_text")
    result, _ = analyse_screenshot(db, user, data, file.content_type if file else None, ocr_text, persist=False)
    return result


@router.post("/parent/query", response_model=QueryOut)
def parent_query(body: QueryIn, db: DB, user: CurrentUser):
    if body.child_id:
        assert_can_view_child(db, user, body.child_id)
    return ask_parent(db, user, body.question, body.child_id).as_dict()


@router.post("/coach/query", response_model=QueryOut)
def coach_query(body: QueryIn, db: DB, user: CurrentUser, coach: CurrentCoach):
    return ask_coach(db, user, coach, body.question).as_dict()


@router.post("/reports/monthly")
def monthly_reports(body: MonthlyIn, db: DB, user: CurrentUser):
    if body.child_id:
        assert_can_view_child(db, user, body.child_id)
        ids = [body.child_id]
    else:
        ids = child_ids_for_parent(db, user)
    return [monthly_report(db, db.get(Child, cid), body.year, body.month) for cid in ids]
