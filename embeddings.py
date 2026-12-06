from dotenv import load_dotenv
from vector_store import MODEL
from openai import AsyncOpenAI
import os
load_dotenv()


class BaseEmbeddings:
    def __init__(self, path: str, is_api: bool):
        self.path = path
        self.is_api = is_api

    def get_embedding(self, text: str, model: str):
        raise NotImplementedError


class SiliconFlowEmbedding(BaseEmbeddings):
    def __init__(self, path: str = '', is_api: bool = True):
        super().__init__(path, is_api)
        if self.is_api:
            self.client = AsyncOpenAI(
                api_key=os.getenv("SILICONFLOW_API_KEY"),
                base_url=os.getenv("SILICONFLOW_BASE_URL", "https://api.siliconflow.cn/v1"),
            )

    async def get_embedding(self, text: str, model: str = MODEL):
        if self.is_api:
            resp = await self.client.embeddings.create(input=[text], model=model)
            return resp.data[0].embedding
        else:
            raise NotImplementedError
