from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.db.schema.user import UserInCreate, UserInLogin, UserOutput, UserWithToken
from app.service.userService import UserService

authRouter = APIRouter()


@authRouter.post("/login", response_model=UserWithToken)
def login(loginDetail: UserInLogin, session: Session = Depends(get_db)):
    return UserService(session).login(loginDetail)


@authRouter.post("/signup", status_code=201, response_model=UserOutput)
def signup(signupDetail: UserInCreate, session: Session = Depends(get_db)):
    return UserService(session).signup(signupDetail)
