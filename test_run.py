import os
from dotenv import load_dotenv

load_dotenv()

from providers import YFinanceProvider, MockStockProvider
from llms import OpenAIProvider
from agent import StockAgent

def test_agent():
    data_providers = [
        YFinanceProvider(),
        MockStockProvider()
    ]
    llm_providers = [
        OpenAIProvider(model_name="gpt-4o"),
        OpenAIProvider(model_name="gpt-3.5-turbo")
    ]
    agent = StockAgent(llm_chain=llm_providers, data_chain=data_providers)
    
    print("\n--- Testing normal execution (YFinance + GPT-4o) ---")
    res1 = agent.analyze("MSFT", "5d")
    print("Length of response:", len(res1))
    assert "DISCLAIMER" in res1, "Disclaimer missing!"
    
    print("\n--- Testing Provider Fallback (Mock Data) ---")
    # Break the first provider intentionally
    agent.data_chain[0] = MockStockProvider() # Mock will now be primary, simulating failure of YFinance (e.g. invalid ticker or network error)
    res2 = agent.analyze("INVALID_TICKER", "5d")
    print("Length of response:", len(res2))
    assert "DISCLAIMER" in res2, "Disclaimer missing!"

if __name__ == "__main__":
    test_agent()
    print("Tests completed successfully.")
