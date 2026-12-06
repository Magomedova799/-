
import uuid
from pathlib import Path

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    UploadFile,
    File,
    Form,
    Request
)

from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.dependencies import (
    get_db,
    get_current_user,
    get_optional_user
)

from app.models.lesson import Lesson
from app.models.course import Course
from app.models.user import User
from app.models.lesson_test import LessonTest
from app.models.test_question import TestQuestion
from app.models.test_attempt import TestAttempt
from app.models.assignment import Assignment
from app.models.purchase import Purchase

from app.schemas.lesson import LessonRead, LessonUpdate


router = APIRouter(prefix="/lessons", tags=["Уроки"])
templates = Jinja2Templates(directory="templates")


# ПРОВЕРКА ДОСТУПА К КУРСУ
def has_course_access(
    course: Course,
    current_user: User | None,
    db: Session
) -> bool:

    if course.price is None or course.price <= 0:
        return True

    if current_user and current_user.id == course.user_id:
        return True

    if not current_user:
        return False

    purchase = db.query(Purchase).filter(
        Purchase.user_id == current_user.id,
        Purchase.course_id == course.id,
        Purchase.status == "paid"
    ).first()

    return purchase is not None


# СТРАНИЦА СОЗДАНИЯ УРОКА
@router.get("/create-page")
def lesson_create_page(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    courses = db.query(Course).filter(
        Course.user_id == current_user.id
    ).all()

    return templates.TemplateResponse(
        request=request,
        name="lesson_create.html",
        context={
            "courses": courses,
            "user": current_user
        }
    )

# СОЗДАНИЕ УРОКА
@router.post("/create")
async def create_lessons(
    course_id: int = Form(...),
    title: str = Form(...),
    content: str = Form(...),
    position: int = Form(...),
    video_url: str | None = Form(None),
    image: UploadFile | None = File(None),
    video: UploadFile | None = File(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    course = db.query(Course).filter(
        Course.id == course_id,
        Course.user_id == current_user.id
    ).first()

    if course is None:
        raise HTTPException(
            status_code=404,
            detail="Курс не найден или у вас нет доступа"
        )

    image_url = None

    # Загрузка изображения

    if image and image.filename:
        allowed_types = {
            "image/jpeg": ".jpg",
            "image/png": ".png",
            "image/webp": ".webp"
        }

        if image.content_type not in allowed_types:
            raise HTTPException(
                status_code=400,
                detail="Разрешены только JPG, PNG и WEBP"
            )

        extension = allowed_types[image.content_type]
        filename = f"{uuid.uuid4()}{extension}"

        upload_dir = Path("static/uploads/lessons/photos")
        upload_dir.mkdir(parents=True, exist_ok=True)

        file_path = upload_dir / filename
        file_path.write_bytes(await image.read())

        image_url = f"/static/uploads/lessons/photos/{filename}"

    # Загрузка видео

    if video and video.filename:
        if video.content_type != "video/mp4":
            raise HTTPException(
                status_code=400,
                detail="Разрешены только видео MP4"
            )

        max_size = 100 * 1024 * 1024

        upload_dir = Path("static/uploads/lessons/videos")
        upload_dir.mkdir(parents=True, exist_ok=True)

        filename = f"{uuid.uuid4()}.mp4"
        file_path = upload_dir / filename

        file_size = 0

        try:
            with file_path.open("wb") as file:
                while True:
                    chunk = await video.read(1024 * 1024)

                    if not chunk:
                        break

                    file_size += len(chunk)

                    if file_size > max_size:
                        raise HTTPException(
                            status_code=413,
                            detail="Видео не должно превышать 100 МБ"
                        )

                    file.write(chunk)

        except Exception:
            if file_path.exists():
                file_path.unlink()
            raise

        video_url = f"/static/uploads/lessons/videos/{filename}"

    lesson = Lesson(
        course_id=course_id,
        title=title,
        content=content,
        position=position,
        image_url=image_url,
        video_url=video_url
    )

    db.add(lesson)
    db.commit()
    db.refresh(lesson)

    return RedirectResponse(
        url=f"/tests/create-page?lesson_id={lesson.id}",
        status_code=303
    )

# ПОЛУЧЕНИЕ ВСЕХ ДОСТУПНЫХ УРОКОВ
@router.get("/all", response_model=list[LessonRead])
def get_lessons(
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user)
):
    lessons = db.query(Lesson).order_by(
        Lesson.id.desc()
    ).all()

    accessible_lessons = []

    for lesson in lessons:
        course = db.query(Course).filter(
            Course.id == lesson.course_id
        ).first()

        if course and has_course_access(course, current_user, db):
            accessible_lessons.append(lesson)

    return accessible_lessons


# ПОЛУЧЕНИЕ УРОКА ПО ID
@router.get("/{lesson_id}", response_model=LessonRead)
def get_lesson_by_id(
    lesson_id: int,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user)
):
    lesson = db.query(Lesson).filter(
        Lesson.id == lesson_id
    ).first()

    if lesson is None:
        raise HTTPException(404, "Урок не найден")

    course = db.query(Course).filter(
        Course.id == lesson.course_id
    ).first()

    if course is None:
        raise HTTPException(404, "Курс не найден")

    if not has_course_access(course, current_user, db):
        raise HTTPException(
            status_code=403,
            detail="Для доступа к уроку необходимо оплатить курс"
        )

    return lesson


# ПОЛУЧЕНИЕ УРОКОВ КУРСА
@router.get("/course/{course_id}", response_model=list[LessonRead])
def get_lessons_by_course(
    course_id: int,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user)
):
    course = db.query(Course).filter(
        Course.id == course_id
    ).first()

    if course is None:
        raise HTTPException(404, "Курс не найден")

    if not has_course_access(course, current_user, db):
        raise HTTPException(
            status_code=403,
            detail="Для доступа к урокам необходимо оплатить курс"
        )

    lessons = db.query(Lesson).filter(
        Lesson.course_id == course_id
    ).order_by(
        Lesson.position.asc()
    ).all()

    return lessons


# УДАЛЕНИЕ УРОКА
@router.post("/{lesson_id}/delete")
def delete_lesson(
    lesson_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    lesson = db.query(Lesson).filter(
        Lesson.id == lesson_id
    ).first()

    if lesson is None:
        raise HTTPException(404, "Урок не найден")

    course = db.query(Course).filter(
        Course.id == lesson.course_id
    ).first()

    if course is None:
        raise HTTPException(404, "Курс не найден")

    if course.user_id != current_user.id:
        raise HTTPException(
            status_code=403,
            detail="Вы не можете удалить этот урок"
        )

    tests = db.query(LessonTest).filter(
        LessonTest.lesson_id == lesson_id
    ).all()

    test_ids = [test.id for test in tests]

    if test_ids:
        db.query(TestAttempt).filter(
            TestAttempt.test_id.in_(test_ids)
        ).delete(synchronize_session=False)

        db.query(TestQuestion).filter(
            TestQuestion.test_id.in_(test_ids)
        ).delete(synchronize_session=False)

    db.query(LessonTest).filter(
        LessonTest.lesson_id == lesson_id
    ).delete(synchronize_session=False)

    db.query(Assignment).filter(
        Assignment.lesson_id == lesson_id
    ).delete(synchronize_session=False)

    db.delete(lesson)
    db.commit()

    return RedirectResponse(
        url="/profile",
        status_code=303
    )

# РЕДАКТИРОВАНИЕ УРОКА
@router.put("/{lesson_id}", response_model=LessonRead)
def update_lesson(
    lesson_id: int,
    data: LessonUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    lesson = db.query(Lesson).filter(
        Lesson.id == lesson_id
    ).first()

    if lesson is None:
        raise HTTPException(404, "Урок не найден")

    course = db.query(Course).filter(
        Course.id == lesson.course_id,
        Course.user_id == current_user.id
    ).first()

    if course is None:
        raise HTTPException(
            status_code=403,
            detail="Нет доступа к уроку"
        )

    lesson.title = data.title
    lesson.content = data.content
    lesson.position = data.position
    lesson.video_url = data.video_url

    db.commit()
    db.refresh(lesson)

    return lesson


# ПОДРОБНАЯ СТРАНИЦА УРОКА
@router.get("/page/{lesson_id}")
def lesson_page(
    lesson_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user)
):
    lesson = db.query(Lesson).filter(
        Lesson.id == lesson_id
    ).first()

    if lesson is None:
        raise HTTPException(404, "Урок не найден")

    course = db.query(Course).filter(
        Course.id == lesson.course_id
    ).first()

    if course is None:
        raise HTTPException(404, "Курс не найден")


    if not has_course_access(course, current_user, db):
        return RedirectResponse(
            url=f"/courses/page/{course.id}",
            status_code=303
        )

    tests = db.query(LessonTest).filter(
        LessonTest.lesson_id == lesson_id
    ).all()

    tests_data = []

    for test in tests:
        questions = (
            db.query(TestQuestion)
            .filter(TestQuestion.test_id == test.id)
            .order_by(TestQuestion.position)
            .all()
        )

        tests_data.append({
            "test": test,
            "questions": questions
        })

    assignments = db.query(Assignment).filter(
        Assignment.lesson_id == lesson_id
    ).order_by(
        Assignment.position.asc()
    ).all()

    return templates.TemplateResponse(
        request=request,
        name="lesson_detail.html",
        context={
            "lesson": lesson,
            "course": course,
            "current_user": current_user,
            "tests_data": tests_data,
            "assignments": assignments
        }
    )
