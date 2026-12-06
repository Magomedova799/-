from fastapi import APIRouter, Request, Depends
from sqlalchemy.orm import Session
from sqlalchemy import or_
from fastapi.templating import Jinja2Templates

from app.dependencies import get_db
from app.models.course import Course
from app.models.project import Project
from app.models.article import Article
from app.models.user import User

router = APIRouter(tags=["Search"])

templates = Jinja2Templates(directory="templates")


@router.get("/search")
def search(request: Request, q: str = "", db: Session = Depends(get_db)):

    courses = []
    projects = []
    articles = []
    users = []

    if q.strip():
        query = f"%{q.strip()}%"

        courses = db.query(Course).filter(
            or_(
                Course.title.ilike(query),
                Course.description.ilike(query)
            )
        ).all()

        projects = db.query(Project).filter(
            or_(
                Project.title.ilike(query),
                Project.description.ilike(query),
                Project.technologies.ilike(query)
            )
        ).all()

        articles = db.query(Article).filter(
            or_(
                Article.title.ilike(query),
                Article.content.ilike(query)
            )
        ).all()

        users = db.query(User).filter(
            User.username.ilike(query)
        ).all()

        return templates.TemplateResponse(
    request=request,
    name="search.html",
    context={
        "q": q,
        "courses": courses,
        "projects": projects,
        "articles": articles,
        "users": users
    }
)

