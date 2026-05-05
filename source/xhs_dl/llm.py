import base64
import logging
from typing import Optional

from openai import OpenAI

from source.xhs_dl.config import (
    BASE_URL,
    API_KEY,
    VISUAL_MODEL,
    LLM_MODEL,
    BACKUP_LLM_MODEL,
)

logger = logging.getLogger(__name__)


class LLMClient:
    def __init__(self):
        self._client = OpenAI(
            base_url=BASE_URL,
            api_key=API_KEY,
        )
        self._visual_model = VISUAL_MODEL
        self._llm_model = LLM_MODEL
        self._backup_model = BACKUP_LLM_MODEL

    def chat(self, prompt: str, model: Optional[str] = None) -> str:
        model = model or self._llm_model
        logger.info(f"LLM 请求, model={model}")
        response = self._client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            stream=True,
        )
        result = ""
        for chunk in response:
            if chunk.choices and chunk.choices[0].delta.content:
                result += chunk.choices[0].delta.content
        return result

    def chat_with_backup(self, prompt: str) -> str:
        try:
            return self.chat(prompt, self._llm_model)
        except Exception as e:
            logger.warning(f"主模型请求失败: {e}, 尝试备用模型")
            return self.chat(prompt, self._backup_model)

    async def describe_image(
        self, image_base64: str, prompt: str = "请描述这张图片"
    ) -> str:
        model = self._visual_model
        logger.info(f"视觉模型请求, model={model}")
        response = self._client.chat.completions.create(
            model=model,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/png;base64,{image_base64}",
                            },
                        },
                    ],
                }
            ],
            stream=True,
        )
        result = ""
        for chunk in response:
            if chunk.choices and chunk.choices[0].delta.content:
                result += chunk.choices[0].delta.content
        return result

    async def analyze_page_screenshot(self, image_base64: str, question: str) -> str:
        return await self.describe_image(
            image_base64,
            f"这是一个网页截图。{question}",
        )
