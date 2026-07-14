from typing import List, Dict, Any
import json
from interfaces import IStockProvider, ILLMProvider

class StockAgent:
    DEFAULT_TICKERS = {
        "AAPL": "Apple Inc.",
        "MSFT": "Microsoft Corp.",
        "GOOGL": "Alphabet Inc.",
        "AMZN": "Amazon.com Inc.",
        "NVDA": "NVIDIA Corp.",
        "META": "Meta Platforms Inc.",
        "TSLA": "Tesla Inc.",
        "BRK-B": "Berkshire Hathaway",
        "JNJ": "Johnson & Johnson",
        "V": "Visa Inc.",
        "WMT": "Walmart Inc.",
        "JPM": "JPMorgan Chase",
        "PG": "Procter & Gamble",
        "UNH": "UnitedHealth Group",
        "HD": "Home Depot",
        "MA": "Mastercard Inc."
    }

    def __init__(self, llm_chain: List[ILLMProvider], data_chain: List[IStockProvider]):
        self.llm_chain = llm_chain
        self.data_chain = data_chain
        self.chat_history = []
        self.current_ticker = None
        
        self.disclaimer = (
            "\n\n***\n"
            "DISCLAIMER: This analysis is based on historical assumptions and is for "
            "informational purposes only. It is up to the user to make any financial decisions."
        )

    def _get_stock_data_with_fallback(self, ticker: str, period: str) -> dict:
        errors = []
        for provider in self.data_chain:
            try:
                return provider.get_stock_data(ticker, period)
            except Exception as e:
                errors.append(f"{provider.__class__.__name__} failed: {str(e)}")
                continue
        raise Exception(f"All data providers failed. Errors: {errors}")

    def _generate_analysis_with_fallback(self) -> str:
        errors = []
        for llm in self.llm_chain:
            try:
                return llm.generate_analysis(self.chat_history)
            except Exception as e:
                errors.append(f"{llm.__class__.__name__} failed: {str(e)}")
                continue
        raise Exception(f"All LLM providers failed. Errors: {errors}")

    def load_stocks(self, tickers: List[str], period: str = "1mo") -> Dict[str, Any]:
        """
        Headless method. Returns a dictionary:
        {
            "success": bool,
            "analysis": str,
            "data": Dict[str, Any],
            "warnings": List[str],
            "error": str (optional)
        }
        """
        self.current_ticker = ", ".join(tickers)
        all_data = {}
        warnings = []
        
        for ticker in tickers:
            try:
                data = self._get_stock_data_with_fallback(ticker, period)
                all_data[ticker] = data
                if data.get('warning'):
                    warnings.append(f"Notice for {ticker}: {data['warning']}")
            except Exception as e:
                warnings.append(f"Error fetching stock data for {ticker}: {str(e)}")
                continue

        if not all_data:
            return {"success": False, "error": "Failed to fetch data for any of the requested tickers."}

        system_prompt = (
            "You are GurAnsh, a sophisticated financial analysis AI. "
            "Given historical price data, recent stock-specific news, and broader global macro news, provide a technical "
            "trend analysis and news sentiment analysis. "
            "You MUST structure your ENTIRE output using exactly these four markdown headers (and nothing outside of them): "
            "## Highlights\n"
            "## Detailed Analysis Report\n"
            "## Summary Statement\n"
            "## Final Verdict\n"
            "Under 'Final Verdict', provide your concluding thoughts without giving a strict buy/sell command. "
            "Do not output your own disclaimer, as a strict systemic disclaimer will be appended automatically. "
            "CRITICAL: You are strictly a financial advisor. If the user asks about or brings up topics unrelated to finance, stocks, news, investments, or securities, DO NOT entertain the conversation."
        )
        
        user_prompt_parts = [
            "Based on the historical prices and recent news provided, please provide your analysis structured exactly "
            "under the four headers: Highlights, Detailed Analysis Report, Summary Statement, and Final Verdict.\n\n"
        ]
        
        # Fetch macro news using the first available data provider
        macro_news = []
        for provider in self.data_chain:
            try:
                macro_news = provider.get_macro_news()
                if macro_news:
                    break
            except Exception:
                continue
                
        if macro_news:
            macro_str = "\n".join([f"- {n['title']}: {n['summary']}" for n in macro_news])
            user_prompt_parts.append(f"GLOBAL MACRO NEWS CONTEXT:\n{macro_str}\n\n")
        
        for ticker, data in all_data.items():
            news_items = data.get('recent_news', [])
            if news_items:
                news_str = "\n".join([f"- {n['title']}: {n['summary']}" for n in news_items])
            else:
                news_str = "None available"
                
            # Try to fetch a statistical prediction to provide the agent with momentum context
            prediction_str = "Not available."
            for provider in self.data_chain:
                try:
                    pred = provider.get_prediction(ticker, 14)
                    if "error" not in pred:
                        prediction_str = f"Statistical 14-Day Projection: {json.dumps(pred['prices'], indent=2)}"
                        break
                except Exception:
                    continue

            part = (
                f"\nTicker: {ticker}\n"
                f"Current Price: {data['price']}\n"
                f"Requested Timeline: {data['requested_period']}\n"
                f"Actual Timeline Retrieved: {data['actual_period']}\n"
                f"Recent News Headlines:\n{news_str}\n"
                f"Historical Prices: {json.dumps(data['historical_data'], indent=2)}\n"
                f"{prediction_str}\n"
            )
            user_prompt_parts.append(part)
            
        user_prompt = "".join(user_prompt_parts)
        
        self.chat_history = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ]
        
        try:
            analysis = self._generate_analysis_with_fallback()
            self.chat_history.append({"role": "assistant", "content": analysis})
            final_analysis = analysis + self.disclaimer
            return {
                "success": True,
                "analysis": final_analysis,
                "data": all_data,
                "warnings": warnings
            }
        except Exception as e:
            return {"success": False, "error": f"Error generating analysis: {str(e)}"}

    def chat(self, user_message: str) -> str:
        self.chat_history.append({"role": "user", "content": user_message})
        try:
            response = self._generate_analysis_with_fallback()
            self.chat_history.append({"role": "assistant", "content": response})
            return response
        except Exception as e:
            return f"Error generating response: {str(e)}"
