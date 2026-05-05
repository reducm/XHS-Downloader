import logging
from typing import Optional

from playwright.async_api import async_playwright, Browser, BrowserContext, Page
from playwright_stealth import Stealth

from source.xhs_dl.config import AUTH_STATE_DIR, AUTH_STATE_FILE

logger = logging.getLogger(__name__)

STEALTH = Stealth(
    navigator_languages=True,
    navigator_languages_override=("zh-CN", "zh", "en"),
    navigator_user_agent=True,
    navigator_vendor=True,
    navigator_vendor_override="Google Inc.",
    navigator_platform=True,
    navigator_platform_override="MacIntel",
    navigator_webdriver=True,
    webgl_vendor=True,
    webgl_vendor_override="Intel Inc.",
)


class BrowserManager:
    def __init__(self):
        self._playwright = None
        self._browser: Optional[Browser] = None
        self._context: Optional[BrowserContext] = None
        self._page: Optional[Page] = None

    async def connect(self, ignore_auth_state: bool = False) -> Page:
        self._playwright = await async_playwright().start()

        STEALTH.hook_playwright_context(self._playwright)
        logger.info("stealth 规避措施已挂载")

        self._browser = await self._playwright.chromium.launch(
            headless=False,
            args=["--disable-blink-features=AutomationControlled"],
        )

        AUTH_STATE_DIR.mkdir(parents=True, exist_ok=True)
        if not ignore_auth_state and AUTH_STATE_FILE.exists():
            logger.info(f"加载已保存的登录状态: {AUTH_STATE_FILE}")
            self._context = await self._browser.new_context(
                storage_state=str(AUTH_STATE_FILE),
                viewport={"width": 1440, "height": 900},
                locale="zh-CN",
            )
        else:
            self._context = await self._browser.new_context(
                viewport={"width": 1440, "height": 900},
                locale="zh-CN",
            )

        self._page = await self._context.new_page()
        await STEALTH.apply_stealth_async(self._page)
        return self._page

    async def save_auth_state(self):
        if not self._context:
            return
        AUTH_STATE_DIR.mkdir(parents=True, exist_ok=True)
        await self._context.storage_state(path=str(AUTH_STATE_FILE))
        logger.info(f"登录状态已保存: {AUTH_STATE_FILE}")

    @property
    def page(self) -> Optional[Page]:
        return self._page

    @property
    def context(self) -> Optional[BrowserContext]:
        return self._context

    async def close(self):
        if self._context:
            await self._context.close()
        if self._browser:
            await self._browser.close()
        if self._playwright:
            await self._playwright.stop()

    async def restart_context(self) -> Page:
        if self._context:
            await self._context.close()
        if AUTH_STATE_FILE.exists():
            self._context = await self._browser.new_context(
                storage_state=str(AUTH_STATE_FILE),
                viewport={"width": 1440, "height": 900},
                locale="zh-CN",
            )
        else:
            self._context = await self._browser.new_context(
                viewport={"width": 1440, "height": 900},
                locale="zh-CN",
            )
        self._page = await self._context.new_page()
        await STEALTH.apply_stealth_async(self._page)
        return self._page

    async def extract_cookies_string(self) -> str:
        if not self._context:
            return ""
        state = await self._context.storage_state()
        cookies = state.get("cookies", [])
        parts = []
        for c in cookies:
            if "xiaohongshu.com" in c.get("domain", ""):
                parts.append(f"{c['name']}={c['value']}")
        return "; ".join(parts)
