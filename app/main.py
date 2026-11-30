from fastapi import FastAPI, HTTPException
import uvicorn
from pydantic import BaseModel, EmailStr, Field

app = FastAPI()

class UserInfo(BaseModel):

    name: str = Field(
        min_length=3,
        max_length=50
    )

    email: EmailStr
    phone: str | None = None
    age: int = Field(
        ge=18,
        le=60
    )

@app.get("/")
def home():
    return {
        "message": "Welcome to Knoxy API"
    }

@app.get("/health")
def health_check():
    return {
        "message": "System Healthy!!!!!!"
    }

users: dict[str, UserInfo] = {}
@app.post("/user/register")
def register_user(user: UserInfo):
    if user.email in users:
        raise HTTPException(status_code=400, detail="Email already registered")
    users[user.email] = user
    return(user)

@app.get("/user/{user_email}")
def get_user(user_email: EmailStr):
    if user_email not in users:
        raise HTTPException(status_code=404, detail="User not found")
    return users[user_email]

if __name__ == "__main__":
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)