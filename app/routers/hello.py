from fastapi import APIRouter

router = APIRouter(tags=["hello"])


@router.get("/hello")
def hello():
    return {"message": "こんにちは"}


@router.get("/greet/{name}")
def greet(name: str, lang: str = "ja"):
    if lang == "en":
        return {"message": f"Hello, {name}!"}
    return {"message": f"{name}さん、こんにちは"}


@router.get("/double/{number}")
def double(number: int):
    return {"number": number, "double": number * 2}
