from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models import User
from app.schemas import UserOut

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/search", response_model=list[UserOut])
def search_users(
    q: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[User]:
    query = q.strip().lower()
    if len(query) < 2:
        return []
    return (
        db.query(User)
        .filter(User.id != user.id)
        .filter((User.email.ilike(f"%{query}%")) | (User.name.ilike(f"%{query}%")))
        .order_by(User.name)
        .limit(20)
        .all()
    )
