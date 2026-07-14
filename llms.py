import os
from openai import OpenAI
from interfaces import ILLMProvider

from typing import List, Dict

class OpenAIProvider(ILLMProvider):
    def __init__(self, model_name: str = "gpt-4o"):
        self.model_name = model_name
        api_key = os.getenv("OPENAI_COURCERA_API_KEY") or os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("OPENAI_API_KEY environment variable is not set.")
        self.client = OpenAI(api_key=api_key)

    def generate_analysis(self, messages: List[Dict[str, str]]) -> str:
        # print(f"[LLM] Using model: {self.model_name}")
        response = self.client.chat.completions.create(
            model=self.model_name,
            messages=messages,
        )
        return response.choices[0].message.content
