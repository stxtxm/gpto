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
    # Try going via Google first to avoid direct CAPTCHA triggers
    try:
        await page.goto("https://www.google.com", timeout=30000, wait_until="load")
        await asyncio.sleep(2)
        
        # Look for search box and search for chatgpt
        search_box = await page.locator("textarea[name='q'], input[name='q']").first
        if await search_box.count() > 0:
            await search_box.fill("chatgpt")
            await asyncio.sleep(1)
            await search_box.press("Enter")
            await asyncio.sleep(3)
            
            # Look for the chatgpt.com link in results and click it
            chatgpt_link = page.locator("a[href*='chatgpt.com']:has-text('ChatGPT')").first
            if await chatgpt_link.count() > 0:
                await chatgpt_link.click()
                await asyncio.sleep(3)
            else:
                # Fallback to direct navigation if Google approach fails
                await page.goto(CHATGPT_URL, timeout=60000, wait_until="load")
                await asyncio.sleep(3)
        else:
            # Fallback to direct navigation if search box not found
            await page.goto(CHATGPT_URL, timeout=60000, wait_until="load")
            await asyncio.sleep(3)
    except Exception as e:
        print(f"Error in Google approach, falling back to direct: {e}")
        # Fallback to direct navigation
        await page.goto(CHATGPT_URL, timeout=60000, wait_until="load")
        await asyncio.sleep(3)
    
    await _handle_cloudflare(page)
    await _dismiss_dialogs(page)


async def _handle_cloudflare(page: Page, timeout: int = 300):
    """Handle Cloudflare challenges and CAPTCHAs with simple waiting."""
    for i in range(timeout):
        title = await page.title()
        text = await page.evaluate("() => document.body?.innerText?.substring(0, 1000) || ''")
        html_start = await page.evaluate("() => document.documentElement.innerHTML.substring(0, 3000) || ''")

        is_challenged = (
            "Checking your browser" in text or
            "cloudflare" in title.lower() or
            "Just a moment" in text or
            "Just a moment" in title or
            "Verify you are human" in text or
            "I'm not a robot" in text or
            "hCaptcha" in text or
            "CAPTCHA" in text or
            "Enable JavaScript and cookies" in text or
            "Please stand by, while we are checking your browser" in text or
            "Before you continue..." in text or
            "turnstile" in html_start.lower()
        )

        if not is_challenged:
            try:
                challenge_frames = await page.locator("iframe[title*=\"challenge\" i], iframe[title*=\"captcha\" i], iframe[title*=\"hcaptcha\" i]").count()
                if challenge_frames > 0:
                    is_challenged = True
            except:
                pass

        if not is_challenged:
            if "chatgpt.com" in page.url:
                try:
                    input_present = await page.locator("div#prompt-textarea, textarea, div[contenteditable='true']").count() > 0
                    if input_present:
                        return
                except:
                    pass

            url_is_chatgpt = "chatgpt.com" in page.url
            is_blank = page.url in ("about:blank", "")
            if url_is_chatgpt and not is_blank:
                await asyncio.sleep(1)
                continue
            return

        await asyncio.sleep(1)

        if i > 0 and i % 30 == 0:
            elapsed = i
            print(f"Still handling Cloudflare/CAPTCHA challenge... ({elapsed}s elapsed)")

    await page.screenshot(path="/app/screenshots/cloudflare_timeout.png")
    raise RuntimeError(f"Failed to bypass Cloudflare/CAPTCHA after {timeout} seconds")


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
        return False
    return True


async def ask_chatgpt(page: Page, prompt: str, timeout: int = 120_000) -> str:
    on_chatgpt = await _recover_page(page)
    if not on_chatgpt:
        raise RuntimeError(
            f"Browser is on {page.url} instead of chatgpt.com. "
            "Please open http://localhost:6080/vnc.html, navigate to chatgpt.com, "
            "solve the Cloudflare CAPTCHA, and log in."
        )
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
    result = await _extract_latest_response(page)
    if result == "Error: Could not extract response":
        raise RuntimeError("Failed to extract ChatGPT response")
    return result


async def login(page: Page, timeout: int = 600_000):  # 10 minutes
    await page.goto(CHATGPT_URL)
    start_time = asyncio.get_event_loop().time()
    
    while True:
        # Dismiss any dialogs that might appear
        await _dismiss_dialogs(page)
        
        # Check if we are on a challenge/CAPTCHA page
        title = await page.title()
        text = await page.evaluate("() => document.body?.innerText?.substring(0, 1000) || ''")
        
        is_challenged = (
            "Checking your browser" in text or
            "cloudflare" in title.lower() or
            "Just a moment" in text or
            "Verify you are human" in text or
            "I'm not a robot" in text or
            "hCaptcha" in text or
            "CAPTCHA" in text or
            "Enable JavaScript and cookies" in text or
            "Please stand by, while we are checking your browser" in text or
            "Before you continue..." in text
        )
        
        # Also check for challenge-related iframes
        if not is_challenged:
            try:
                challenge_frames = await page.locator("iframe[title*=\"challenge\" i], iframe[title*=\"captcha\" i], iframe[title*=\"hcaptcha\" i]").count()
                if challenge_frames > 0:
                    is_challenged = True
            except:
                pass
        
        if is_challenged:
            # We are on a challenge page, wait a bit and let the user solve it
            await asyncio.sleep(2)
            # Progress indicator every 10 seconds
            elapsed = int(asyncio.get_event_loop().time() - start_time)
            if elapsed % 10 == 0:
                print(f"Waiting for challenge to be solved... ({elapsed}s elapsed)", file=sys.stderr)
            continue
        
        # Not on a challenge page, check if we are logged in (input box present)
        try:
            input_present = await page.locator("div#prompt-textarea, textarea, div[contenteditable='true']").count() > 0
            if input_present:
                print("Login successful!", file=sys.stderr)
                return
        except:
            pass
        
        # If we are not on chatgpt.com, try to go back
        if "chatgpt.com" not in page.url:
            await page.goto(CHATGPT_URL)
            await asyncio.sleep(2)
        
        # Wait a bit before checking again
        await asyncio.sleep(2)
        
        # Check for timeout
        if asyncio.get_event_loop().time() - start_time > timeout / 1000:
            await page.screenshot(path="/app/screenshots/login_timeout.png")
            print("Login timed out.", file=sys.stderr)
            return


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
        turns = page.locator("section[data-testid*='conversation-turn']")
        tcount = await turns.count()
        for i in range(tcount - 1, -1, -1):
            turn = turns.nth(i)
            role = await turn.get_attribute("data-message-author-role")
            if role == "assistant":
                text = await turn.inner_text()
                if text.strip():
                    return text.strip()
    except Exception:
        pass
    try:
        return await page.locator("article").last.inner_text().strip()
    except Exception:
        return "Error: Could not extract response"
