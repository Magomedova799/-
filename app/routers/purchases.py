
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.dependencies import get_db, get_current_user

from app.models.purchase import Purchase
from app.models.course import Course
from app.models.user import User
from app.models.subscription import Subscription


router = APIRouter(
    prefix="/purchases",
    tags=["Покупки"]
)

templates = Jinja2Templates(directory="templates")


# СТРАНИЦА ДЕМОНСТРАЦИОННОЙ ОПЛАТЫ
@router.get("/{purchase_id}")
def purchase_page(
    purchase_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    purchase = db.query(Purchase).filter(
        Purchase.id == purchase_id,
        Purchase.user_id == current_user.id
    ).first()

    if purchase is None:
        raise HTTPException(
            status_code=404,
            detail="Покупка не найдена"
        )

    if purchase.status == "paid":
        return RedirectResponse(
            url=f"/courses/page/{purchase.course_id}",
            status_code=303
        )

    if purchase.status != "pending":
        raise HTTPException(
            status_code=400,
            detail="Покупка не ожидает оплаты"
        )

    course = db.query(Course).filter(
        Course.id == purchase.course_id
    ).first()

    if course is None:
        raise HTTPException(
            status_code=404,
            detail="Курс не найден"
        )

    return templates.TemplateResponse(
        request=request,
        name="purchase.html",
        context={
            "purchase": purchase,
            "course": course,
            "current_user": current_user
        }
    )

# ПОДТВЕРЖДЕНИЕ ДЕМОНСТРАЦИОННОЙ ОПЛАТЫ
@router.post("/{purchase_id}/pay")
def pay_purchase(
    purchase_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    purchase = db.query(Purchase).filter(
        Purchase.id == purchase_id,
        Purchase.user_id == current_user.id
    ).first()

    if purchase is None:
        raise HTTPException(
            status_code=404,
            detail="Покупка не найдена"
        )

    if purchase.status == "paid":
        return RedirectResponse(
            url=f"/courses/page/{purchase.course_id}",
            status_code=303
        )

    if purchase.status != "pending":
        raise HTTPException(
            status_code=400,
            detail="Покупка не ожидает оплаты"
        )

    course = db.query(Course).filter(
        Course.id == purchase.course_id
    ).first()

    if course is None:
        raise HTTPException(
            status_code=404,
            detail="Курс не найден"
        )

    if course.user_id == current_user.id:
        raise HTTPException(
            status_code=400,
            detail="Нельзя приобрести собственный курс"
        )

    if course.price is None or course.price <= 0:
        raise HTTPException(
            status_code=400,
            detail="Этот курс бесплатный"
        )

    try:

        subscription = db.query(Subscription).filter(
            Subscription.user_id == current_user.id,
            Subscription.course_id == course.id
        ).first()

        if subscription is None:
            subscription = Subscription(
                user_id=current_user.id,
                course_id=course.id
            )

            db.add(subscription)

        purchase.status = "paid"

        db.commit()

    except Exception:
        db.rollback()
        raise

    return RedirectResponse(
        url=f"/courses/page/{course.id}",
        status_code=303
    )
