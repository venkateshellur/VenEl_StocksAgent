from abc import ABC, abstractmethod
from typing import Dict, Any, List

class IStockProvider(ABC):
    @abstractmethod
    def get_stock_data(self, ticker: str, period: str = "1mo") -> Dict[str, Any]:
        """
        Fetches stock data.
        Returns a dictionary containing 'price', 'historical_data', 'requested_period', 'actual_period', 'warning'
        """
        pass

    @abstractmethod
    def get_macro_news(self) -> List[Dict[str, str]]:
        """
        Fetches global macroeconomic news (e.g., using a proxy ticker like URTH or ^GSPC).
        Returns a list of dictionaries with 'title', 'summary', etc.
        """
        pass

    @abstractmethod
    def get_prediction(self, ticker: str, days: int) -> Dict[str, Any]:
        """
        Returns an array of projected dates and prices.
        """
        pass

    @abstractmethod
    def get_timeframe_suggestions(self, ticker: str) -> Dict[str, str]:
        """
        Returns deterministic Buy/Hold/Sell signals for different time horizons.
        Example: {"1mo": "BUY", "3mo": "HOLD", "1y": "SELL"}
        """
        pass

class ILLMProvider(ABC):
    @abstractmethod
    def generate_analysis(self, messages: List[Dict[str, str]]) -> str:
        """
        Generates response based on the continuous conversation history.
        """
        pass
