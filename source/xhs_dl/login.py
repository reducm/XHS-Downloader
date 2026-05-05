import asyncio
import base64
import json
import logging
from typing import Optional

from playwright.async_api import Page, TimeoutError as PlaywrightTimeout

from source.xhs_dl.browser import BrowserManager
from source.xhs_dl.config import XHS_EXPLORE_URL, AUTH_STATE_FILE
from source.xhs_dl.llm import LLMClient

logger = logging.getLogger(__name__)


class LoginManager:
    def __init__(self, browser_manager: BrowserManager, llm_client: LLMClient):
        self._bm = browser_manager
        self._llm = llm_client

    async def check_login_status(self, page: Page) -> bool:
        try:
            await page.wait_for_load_state("domcontentloaded", timeout=15000)
        except PlaywrightTimeout:
            pass

        current_url = page.url

        if "/login" in current_url:
            return False

        if "xiaohongshu.com" in current_url:
            try:
                el = await page.query_selector(
                    ".user-info, .login-btn, .side-nav-user, "
                    "[class*='avatar'], [class*='user-card'], "
                    "[class*='login-container']"
                )
                if el:
                    has_login_text = await page.query_selector(
                        "text=登录"
                    )
                    if not has_login_text:
                        return True
            except Exception:
                pass

            try:
                cookie_str = ""
                state = await self._bm.context.storage_state()
                cookies = state.get("cookies", [])
                for c in cookies:
                    if "xiaohongshu.com" in c.get("domain", ""):
                        if c["name"] == "web_session":
                            return True
            except Exception:
                pass

        return False

    async def wait_for_login(self, page: Page, timeout: int = 120) -> bool:
        logger.info("等待用户扫码登录...")
        start = asyncio.get_event_loop().time()
        while (asyncio.get_event_loop().time() - start) < timeout:
            try:
                current_url = page.url
                if "xiaohongshu.com" in current_url and "/login" not in current_url:
                    await asyncio.sleep(2)
                    if await self.check_login_status(page):
                        return True
            except Exception:
                pass
            await asyncio.sleep(2)
        return False

    async def capture_qrcode_and_notify(self, page: Page) -> Optional[str]:
        logger.info("尝试截取二维码页面...")
        screenshot_path = "qrcode_screenshot.png"

        try:
            await page.screenshot(path=screenshot_path, full_page=False)
            logger.info(f"二维码截图已保存: {screenshot_path}")
        except Exception as e:
            logger.warning(f"截图失败: {e}，跳过截图，请在浏览器中直接扫码")
            return None

        try:
            with open(screenshot_path, "rb") as f:
                img_data = base64.b64encode(f.read()).decode()
            description = await self._llm.describe_image(
                img_data,
                "请描述这个二维码的位置和样式，方便用户找到并扫描",
            )
            logger.info(f"视觉模型识别结果: {description}")
        except Exception as e:
            logger.warning(f"视觉模型识别失败: {e}")

        return screenshot_path

    async def ensure_logged_in(self, force: bool = False) -> bool:
        page = self._bm.page
        if not page:
            page = await self._bm.connect(ignore_auth_state=force)

        logger.info(f"导航到小红书: {XHS_EXPLORE_URL}")
        await page.goto(XHS_EXPLORE_URL, wait_until="domcontentloaded", timeout=30000)
        await asyncio.sleep(3)

        if force:
            logger.info("强制重新登录，跳过登录状态检测")
        elif await self.check_login_status(page):
            logger.info("已登录")
            await self._bm.save_auth_state()
            return True

        if not force:
            logger.info("未登录，需要扫码登录")
        else:
            logger.info("强制重新登录")

        qrcode_path = await self.capture_qrcode_and_notify(page)

        print("\n" + "=" * 50)
        print("⚠️  登录已过期，请扫描二维码重新登录")
        if qrcode_path:
            print(f"📷 二维码截图已保存: {qrcode_path}")
        print("请在浏览器中扫描二维码完成登录...")
        print("=" * 50 + "\n")

        logged_in = await self.wait_for_login(page, timeout=120)

        if logged_in:
            logger.info("登录成功")
            await self._bm.save_auth_state()
            cookie_str = await self._bm.extract_cookies_string()
            if cookie_str:
                self._save_cookie_to_settings(cookie_str)
            return True
        else:
            logger.error("登录超时或失败")
            return False

    @staticmethod
    def _save_cookie_to_settings(cookie_str: str):
        from source.module.settings import Settings
        from source.module.static import ROOT

        settings = Settings(ROOT)
        data = settings.run()
        data["cookie"] = cookie_str
        settings.update(data)
        logger.info("Cookie 已保存到 settings.json")
