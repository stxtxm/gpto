import asyncio
import sys
from playwright.async_api import Page, Locator

from src.config import CHATGPT_URL

TEXTAREA_SELECTORS = [
    "div#prompt-textarea",
    "textarea#prompt-textarea",
    "textarea[placeholder*='Message']",
    "textarea",
    "div[contenteditable='true']",
    "div[role='textbox']",
]

SEND_BUTTON_SELECTORS = [
    "button[data-testid='send-button']",
    "button[aria-label='Send prompt']",
]

RESPONSE_SELECTORS = [
    "div[data-message-author-role='assistant']",
    "section[data-testid*='conversation-turn']:last-child",
]

DISMISS_TEXT_PATTERNS = [
    "Not now",
    "Not Now",
    "Maybe later",
    "Maybe Later",
    "Dismiss",
    "Close",
    "Got it",
    "Skip",
    "×",
    "✕",
    "Later",
    "Continue",
    "Decline",
    "No thanks",
    "No, thanks",
]


async def _goto_chatgpt(page: Page):
    await page.goto(CHATGPT_URL, timeout=60000, wait_until="load")
    await asyncio.sleep(3)
    await _handle_cloudflare(page)
    await _dismiss_dialogs(page)


async def _handle_cloudflare(page: Page, timeout: int = 60):
    for _ in range(timeout):
        title = await page.title()
        text = await page.evaluate("() => document.body?.innerText?.substring(0, 500) || ''")
        if "Checking your browser" in text or "cloudflare" in title.lower() or "Just a moment" in text:
            await asyncio.sleep(1)
            continue
        return
    await page.screenshot(path="/app/screenshots/cloudflare_timeout.png")


async def _dismiss_dialogs(page: Page):
    try:
        dialogs = page.locator("[role='dialog']")
        count = await dialogs.count()
        for i in range(count):
            dialog = dialogs.nth(i)
            visible = await dialog.is_visible()
            if not visible:
                continue
            inner = await dialog.inner_text()
            for pattern in DISMISS_TEXT_PATTERNS:
                if pattern.lower() in inner.lower():
                    btn = dialog.locator("button").filter(has_text=pattern).first
                    if await btn.is_visible():
                        await btn.click()
                        await asyncio.sleep(1)
                        break
    except Exception:
        pass


async def _recover_page(page: Page):
    url = page.url
    if url in ("about:blank", "") or "chatgpt.com" not in url:
        await _goto_chatgpt(page)
        return True
    return False


async def ask_chatgpt(page: Page, prompt: str, timeout: int = 120_000) -> str:
    await _recover_page(page)
    await _handle_cloudflare(page)
    await _dismiss_dialogs(page)
    await _ensure_logged_in(page)

    textarea = await _find_visible(page, TEXTAREA_SELECTORS)
    if not textarea:
        textarea = await _find_existing(page, TEXTAREA_SELECTORS)
    if not textarea:
        raise RuntimeError("Could not find ChatGPT input field")
    await textarea.click()
    await asyncio.sleep(0.3)
    await textarea.fill(prompt)
    await asyncio.sleep(0.5)

    send_btn = await _find_visible(page, SEND_BUTTON_SELECTORS)
    if send_btn:
        await send_btn.click()
    else:
        await page.keyboard.press("Enter")

    await _wait_for_response(page, timeout)
    return await _extract_latest_response(page)


async def login(page: Page, timeout: int = 300_000):
    await _goto_chatgpt(page)
    print("Navigate to http://localhost:6080 to log in to ChatGPT.", file=sys.stderr)
    try:
        await page.wait_for_selector("div#prompt-textarea", timeout=timeout)
        print("Login successful!", file=sys.stderr)
    except Exception:
        print("Login timed out.", file=sys.stderr)


async def _ensure_logged_in(page: Page):
    for _ in range(30):
        has_input = await page.evaluate(
            "() => !!document.querySelector('div#prompt-textarea, textarea, div[contenteditable]')"
        )
        if has_input:
            return
        await asyncio.sleep(1)
    has_login = await page.evaluate(
        "() => Array.from(document.querySelectorAll('button')).some(b => /log in|sign in/i.test(b.textContent))"
    )
    await page.screenshot(path="/app/screenshots/login_failed.png")
    if has_login:
        raise RuntimeError(
            f"Not logged in to ChatGPT (current URL: {page.url}). "
            "Open http://localhost:6080 and log in to chatgpt.com."
        )
    raise RuntimeError(
        f"ChatGPT not accessible (current URL: {page.url}). "
        "Open http://localhost:6080 to check the browser state."
    )


async def _find_visible(page: Page, selectors: list[str], timeout: int = 5000) -> Locator | None:
    for selector in selectors:
        try:
            loc = page.locator(selector).first
            if await loc.is_visible(timeout=timeout):
                return loc
        except Exception:
            continue
    return None


async def _find_existing(page: Page, selectors: list[str], timeout: int = 5000) -> Locator | None:
    for selector in selectors:
        try:
            loc = page.locator(selector).first
            if await loc.count() > 0:
                return loc
        except Exception:
            continue
    return None


async def _wait_for_response(page: Page, timeout: int):
    deadline = timeout / 1000
    elapsed = 0
    last_text = ""
    stable_count = 0
    while elapsed < deadline:
        text = await _extract_latest_response(page)
        if text and text != "Error: Could not extract response":
            if text == last_text:
                stable_count += 1
            else:
                stable_count = 0
                last_text = text
            if stable_count >= 4 and len(text) > 3:
                await asyncio.sleep(2)
                return
        await asyncio.sleep(0.5)
        elapsed += 0.5


async def _extract_latest_response(page: Page) -> str:
    for selector in RESPONSE_SELECTORS:
        try:
            loc = page.locator(selector)
            count = await loc.count()
            if count == 0:
                continue
            last = loc.nth(count - 1)
            text = await last.inner_text()
            if text.strip():
                return text.strip()
        except Exception:
            continue
    try:
        return await page.locator("article").last.inner_text().strip()
    except Exception:
        return "Error: Could not extract response"
