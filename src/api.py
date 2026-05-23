import asyncio
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from contextlib import asynccontextmanager
from src.browser import AsyncBrowserManager
from src.scraper import ask_chatgpt

bm = AsyncBrowserManager()


@asynccontextmanager
async def lifespan(app: FastAPI):
    await bm.start()
    page = await bm.page()
    for p in bm._context.pages:
        if p != page:
            await p.close()
    await page.goto("about:blank", timeout=10000)
    yield
    await bm.stop()


app = FastAPI(lifespan=lifespan, title="GPTO API", version="1.0.0")


class AskRequest(BaseModel):
    prompt: str


class AskResponse(BaseModel):
    response: str


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/page")
async def page_info():
    try:
        p = await bm.page()
        info = {
            "url": p.url,
            "title": await p.title(),
            "closed": p.is_closed(),
        }
        return info
    except Exception as e:
        return {"error": str(e)}


@app.get("/screenshot")
async def screenshot():
    try:
        p = await bm.page()
        path = "/app/screenshots/debug.png"
        await p.screenshot(path=path)
        return {"screenshot": path}
    except Exception as e:
        return {"error": str(e)}


@app.get("/eval")
async def eval_js(expr: str = "document.title"):
    try:
        p = await bm.page()
        result = await p.evaluate(expr)
        return {"result": result}
    except Exception as e:
        return {"error": str(e)}


REQUEST_TIMEOUT = 120


@app.post("/ask", response_model=AskResponse)
async def ask(req: AskRequest):
    try:
        page = await bm.page()
        result = await asyncio.wait_for(
            ask_chatgpt(page, req.prompt), timeout=REQUEST_TIMEOUT
        )
        return AskResponse(response=result)
    except asyncio.TimeoutError:
        raise HTTPException(status_code=504, detail="Request timed out")
    except RuntimeError as e:
        raise HTTPException(status_code=401, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
