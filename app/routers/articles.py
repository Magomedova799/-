
from fastapi import (
    APIRouter,
    Depends,
    Request,
    Form,
    HTTPException
)
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session, joinedload

from app.dependencies import get_db, get_current_user

from app.models.article import Article
from app.models.category import Category
from app.models.user import User
from app.dependencies import get_db, get_current_user, get_optional_user

from app.models.like import Like
from app.models.comment import Comment

router = APIRouter(
    prefix="/articles",
    tags=["Articles"]
)

templates = Jinja2Templates(directory="templates")


# =====================================
# СОЗДАНИЕ СТАТЬИ — СТРАНИЦА
# =====================================

@router.get("/create-page")
def article_create_page(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    categories = (
        db.query(Category)
        .order_by(Category.name)
        .all()
    )

    return templates.TemplateResponse(
        request=request,
        name="article_create.html",
        context={
            "user": current_user,
            "categories": categories
        }
    )
# =====================================
# СОЗДАНИЕ СТАТЬИ
# =====================================

@router.post("/create")
@router.post("/create-form")
def create_article(
    title: str = Form(...),
    content: str = Form(...),
    category_id: str = Form(""),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    title = title.strip()
    content = content.strip()

    if len(title) < 3:
        raise HTTPException(
            status_code=400,
            detail="Название должно содержать минимум 3 символа"
        )

    if len(content) < 10:
        raise HTTPException(
            status_code=400,
            detail="Текст статьи должен содержать минимум 10 символов"
        )

    category_id_value = None

    if category_id.strip():
        try:
            category_id_value = int(category_id)
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail="Некорректная категория"
            )

        category = db.query(Category).filter(
            Category.id == category_id_value
        ).first()

        if category is None:
            raise HTTPException(
                status_code=400,
                detail="Категория не найдена"
            )

    article = Article(
        title=title,
        content=content,
        category_id=category_id_value,
        user_id=current_user.id
    )

    try:
        db.add(article)
        db.commit()
        db.refresh(article)

    except Exception as e:
        db.rollback()
        print("Ошибка создания статьи:", str(e))

        raise HTTPException(
            status_code=500,
            detail="Не удалось сохранить статью"
        )

    return RedirectResponse(
        url=f"/articles/article/{article.id}",
        status_code=303
    )


# =====================================
# ПРОСМОТР СТАТЬИ
# =====================================



@router.get("/article/{article_id}")
def article_page(
    article_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user)
):
    article = db.query(Article).filter(
        Article.id == article_id
    ).first()

    if article is None:
        raise HTTPException(
            status_code=404,
            detail="Статья не найдена"
        )

    author = db.query(User).filter(
        User.id == article.user_id
    ).first()

    likes_count = db.query(Like).filter(
        Like.article_id == article_id
    ).count()

    is_liked = False

    if current_user:
        is_liked = db.query(Like).filter(
            Like.article_id == article_id,
            Like.user_id == current_user.id
        ).first() is not None

    comments = (
        db.query(Comment, User.username)
        .join(User, Comment.user_id == User.id)
        .filter(Comment.article_id == article_id)
        .order_by(Comment.created_at.desc())
        .all()
    )

    return templates.TemplateResponse(
        request=request,
        name="article_detail.html",
        context={
            "article": article,
            "author": author,
            "user": current_user,
            "current_user": current_user,
            "likes_count": likes_count,
            "is_liked": is_liked,
            "comments": comments
        }
    )
