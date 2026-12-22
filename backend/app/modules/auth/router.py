from fastapi import APIRouter

from app.db import DbSession
from app.modules.auth import service
from app.modules.auth.deps import CurrentUser
from app.modules.auth.schemas import LoginIn, TokenOut
from app.modules.passengers.schemas import UserCreate, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserOut, status_code=201)
def register(body: UserCreate, db: DbSession):
    return service.register(db, body)


@router.post("/login", response_model=TokenOut)
def login(body: LoginIn, db: DbSession):
    return service.login(db, body)


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser):
    return user
