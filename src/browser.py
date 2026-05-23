from playwright.async_api import async_playwright
from src.config import CHROME_PROFILE_DIR


def _stealth_script():
    return """
        Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
        Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3, 4, 5] });
        Object.defineProperty(navigator, 'languages', { get: () => ['en-US', 'en'] });
        window.chrome = { runtime: {}, loadTimes: function() {}, csi: function() {}, app: {} };
    """


class AsyncBrowserManager:
    def __init__(self):
        self._playwright = None
        self._context = None
        self._page = None

    async def start(self):
        self._playwright = await async_playwright().start()
        self._context = await self._playwright.chromium.launch_persistent_context(
            user_data_dir=CHROME_PROFILE_DIR,
            headless=False,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--window-size=1280,800",
                "--no-sandbox",
                "--disable-dev-shm-usage",
                "--disable-session-crashed-bubble",
                "--disable-restore-session-state",
            ],
            no_viewport=True,
        )
        pages = self._context.pages
        self._page = pages[0] if pages else await self._context.new_page()
        await self._apply_stealth(self._page)

    async def _apply_stealth(self, page):
        await page.add_init_script(_stealth_script())

    async def page(self):
        if self._page and not self._page.is_closed():
            return self._page
        self._page = await self._context.new_page()
        await self._apply_stealth(self._page)
        return self._page

    async def new_page(self):
        p = await self._context.new_page()
        await self._apply_stealth(p)
        return p

    async def stop(self):
        if self._context:
            await self._context.close()
        if self._playwright:
            await self._playwright.stop()
