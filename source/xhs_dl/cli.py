import asyncio
import json
import logging
import sys
from pathlib import Path

import typer

from source.xhs_dl.browser import BrowserManager
from source.xhs_dl.config import LOG_LEVEL, AUTH_STATE_FILE
from source.xhs_dl.llm import LLMClient
from source.xhs_dl.login import LoginManager

logging.basicConfig(
    level=getattr(logging, LOG_LEVEL, logging.INFO),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

app = typer.Typer(help="小红书下载工具 CLI")


@app.command()
def login(
    force: bool = typer.Option(
        False, "--force", "-f", help="强制重新登录，清除已有状态"
    ),
):
    """登录小红书，扫描二维码保存登录状态和Cookie"""
    asyncio.run(_login(force))


async def _login(force: bool = False):
    if force:
        if AUTH_STATE_FILE.exists():
            AUTH_STATE_FILE.unlink()
            logger.info(f"已清除登录状态: {AUTH_STATE_FILE}")

    bm = BrowserManager()
    llm = LLMClient()
    login_mgr = LoginManager(bm, llm)

    try:
        await bm.connect(ignore_auth_state=force)
        success = await login_mgr.ensure_logged_in(force=force)
        if success:
            typer.echo("✅ 登录成功，Cookie 已保存到 settings.json")
        else:
            typer.echo("❌ 登录失败")
            sys.exit(1)
    finally:
        await bm.close()


@app.command()
def download(
    url: str = typer.Argument(..., help="小红书作品分享链接"),
    work_path: str = typer.Option("", "--path", "-p", help="下载保存路径（默认当前目录）"),
    index: str = typer.Option("", "--index", "-i", help="下载指定序号的图片，如 '1 3 5'"),
    no_video: bool = typer.Option(False, "--no-video", help="不下载视频"),
    no_image: bool = typer.Option(False, "--no-image", help="不下载图片"),
):
    """下载小红书作品（视频/图片+元数据JSON）"""
    asyncio.run(_download(url, work_path, index, no_video, no_image))


async def _download(
    url: str,
    work_path: str,
    index_str: str,
    no_video: bool,
    no_image: bool,
):
    from source.application import XHS
    from source.module import Settings
    from source.module.static import ROOT

    cookie = _load_cookie()
    if not cookie:
        typer.echo("⚠️  未检测到 Cookie，尝试登录...")
        bm = BrowserManager()
        llm = LLMClient()
        login_mgr = LoginManager(bm, llm)
        try:
            await bm.connect()
            logged_in = await login_mgr.ensure_logged_in()
            if not logged_in:
                typer.echo("❌ 登录失败，请先运行 xhs-dl login")
                sys.exit(1)
            cookie = _load_cookie()
        finally:
            await bm.close()

    save_path = work_path or str(Path.cwd())

    settings = Settings(ROOT)
    params = settings.run()
    params["cookie"] = cookie or params.get("cookie", "")
    params["work_path"] = save_path
    params["folder_name"] = "_xhs_dl_tmp_"
    params["name_format"] = "作品ID"
    params["video_download"] = not no_video
    params["image_download"] = not no_image
    params["download_record"] = False
    params["folder_mode"] = False
    params["author_archive"] = False
    params["record_data"] = False
    params["script_server"] = False

    index_list = []
    if index_str:
        for s in index_str.split():
            try:
                index_list.append(int(s))
            except ValueError:
                pass

    async with XHS(**params) as xhs:
        xhs.download.folder = Path(save_path)
        xhs.manager.folder = Path(save_path)
        await xhs.extract_cli(
            url,
            download=True,
            index=index_list or None,
        )

    typer.echo(f"✅ 下载完成，文件保存至: {save_path}")


@app.command()
def check():
    """检查当前登录状态"""
    asyncio.run(_check())


async def _check():
    cookie = _load_cookie()
    if cookie:
        typer.echo("✅ 检测到已保存的 Cookie")
    else:
        typer.echo("❌ 未检测到 Cookie，请先运行 xhs-dl login")


def _load_cookie() -> str:
    from source.module.settings import Settings
    from source.module.static import ROOT

    settings = Settings(ROOT)
    data = settings.run()
    return data.get("cookie", "")


if __name__ == "__main__":
    app()
