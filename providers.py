import yfinance as yf
from interfaces import IStockProvider
from typing import Dict, Any
import random
import datetime
import pandas as pd
import numpy as np

class YFinanceProvider(IStockProvider):
    def get_stock_data(self, ticker: str, period: str = "1mo") -> Dict[str, Any]:
        stock = yf.Ticker(ticker)
        
        # Use 5-minute intervals for live 1-day trends
        interval = "5m" if period == "1d" else "1d"
        history = stock.history(period=period, interval=interval)
        
        if history.empty:
            raise ValueError(f"No data found for {ticker} using period {period}.")
            
        current_price = history['Close'].iloc[-1]
        historical_prices = history['Close'].to_dict()
        
        if period == "1d":
            # Show hours/minutes for intraday
            formatted_history = {k.strftime("%H:%M"): v for k, v in historical_prices.items()}
            actual_period = f"{len(formatted_history)} intra-day data points"
        else:
            formatted_history = {str(k.date()): v for k, v in historical_prices.items()}
            actual_period = f"{len(formatted_history)} trading days"
        
        warning = None
        if len(formatted_history) == 0:
            warning = "No historical data could be retrieved for the requested timeline."
            
        try:
            info = stock.info
            company_name = info.get("longName", ticker)
            previous_close = info.get("previousClose")
        except Exception:
            company_name = ticker
            previous_close = None

        # Fetch recent news as objects
        recent_news = []
        try:
            news_items = stock.news[:5]
            for item in news_items:
                content = item.get("content", {})
                if content:
                    title = content.get("title", "")
                    if title:
                        recent_news.append({
                            "title": title,
                            "summary": content.get("summary", ""),
                            "publisher": content.get("provider", {}).get("displayName", ""),
                            "url": content.get("canonicalUrl", {}).get("url", ""),
                            "pubDate": content.get("pubDate", "")
                        })
        except Exception:
            pass # News is not critical, skip if fails
            
        # Indicators
        prices_series = history['Close']
        prices_list = prices_series.tolist()
        
        def calc_sma(data, window_size):
            sma = []
            for i in range(len(data)):
                if i < window_size - 1:
                    sma.append(None)
                else:
                    sma.append(sum(data[i - j] for j in range(window_size)) / window_size)
            return sma
            
        # MACD
        ema12 = prices_series.ewm(span=12, adjust=False).mean()
        ema26 = prices_series.ewm(span=26, adjust=False).mean()
        macd_line = ema12 - ema26
        signal_line = macd_line.ewm(span=9, adjust=False).mean()
        
        # RSI
        delta = prices_series.diff()
        gain = delta.clip(lower=0)
        loss = -1 * delta.clip(upper=0)
        avg_gain = gain.rolling(window=14, min_periods=1).mean()
        avg_loss = loss.rolling(window=14, min_periods=1).mean()
        rs = avg_gain / avg_loss
        rsi = 100 - (100 / (1 + rs))
        
        def safe_list(series):
            return [None if pd.isna(x) else float(x) for x in series]
            
        return {
            "provider": "YFinance",
            "name": company_name,
            "price": float(current_price),
            "previous_close": float(previous_close) if previous_close else None,
            "historical_data": formatted_history,
            "sma20_data": calc_sma(prices_list, 20),
            "sma50_data": calc_sma(prices_list, 50),
            "macd_line": safe_list(macd_line),
            "macd_signal": safe_list(signal_line),
            "rsi_data": safe_list(rsi),
            "recent_news": recent_news,
            "requested_period": period,
            "actual_period": actual_period,
            "warning": warning
        }

    def get_macro_news(self) -> list:
        macro_news = []
        try:
            # URTH is the iShares MSCI World ETF, an excellent proxy for global macro news
            proxy = yf.Ticker("URTH")
            news_items = proxy.news[:5]
            for item in news_items:
                content = item.get("content", {})
                if content:
                    title = content.get("title", "")
                    if title:
                        macro_news.append({
                            "title": title,
                            "summary": content.get("summary", ""),
                            "publisher": content.get("provider", {}).get("displayName", ""),
                            "url": content.get("canonicalUrl", {}).get("url", ""),
                            "pubDate": content.get("pubDate", "")
                        })
        except Exception:
            pass
        return macro_news

    def get_prediction(self, ticker: str, days: int) -> Dict[str, Any]:
        try:
            # Fetch 6mo of data to get a solid trend line for regression
            stock = yf.Ticker(ticker)
            history = stock.history(period="6mo", interval="1d")
            if history.empty:
                return {"error": "No historical data for prediction."}
            
            # Use a 2nd degree polynomial (quadratic) to capture recent curve/momentum
            prices = history['Close'].values
            x = np.arange(len(prices))
            coeffs = np.polyfit(x, prices, 2) # y = ax^2 + bx + c
            
            # Predict future prices
            last_date = history.index[-1].date()
            future_dates = []
            future_prices = []
            
            for i in range(1, days + 1):
                # We skip weekends for dates (very naive, but good enough for viz)
                next_date = last_date + datetime.timedelta(days=i)
                # If weekend, add offset
                if next_date.weekday() >= 5:
                    days_to_add = 7 - next_date.weekday()
                    next_date += datetime.timedelta(days=days_to_add)
                
                last_date = next_date
                future_x = len(prices) + i - 1
                pred_y = coeffs[0] * (future_x**2) + coeffs[1] * future_x + coeffs[2]
                future_dates.append(str(next_date))
                future_prices.append(float(pred_y))
            
            return {
                "dates": future_dates,
                "prices": future_prices
            }
        except Exception as e:
            return {"error": str(e)}

    def get_timeframe_suggestions(self, ticker: str) -> Dict[str, str]:
        try:
            stock = yf.Ticker(ticker)
            history = stock.history(period="max", interval="1d")
            if history.empty:
                return {}
            
            prices = history['Close'].values
            
            def calc_signal(days_lookback: int) -> str:
                if len(prices) < days_lookback:
                    return "N/A"
                slice_prices = prices[-days_lookback:]
                current_price = slice_prices[-1]
                start_price = slice_prices[0]
                
                pct_change = ((current_price - start_price) / start_price) * 100
                
                if pct_change > 5:
                    return "BUY"
                elif pct_change < -5:
                    return "SELL"
                else:
                    return "HOLD"
                    
            return {
                "1 Month": calc_signal(21),
                "3 Months": calc_signal(63),
                "6 Months": calc_signal(126),
                "1 Year": calc_signal(252),
                "5 Years": calc_signal(1260),
                "Max": calc_signal(len(prices))
            }
        except Exception:
            return {}

class MockStockProvider(IStockProvider):
    def get_stock_data(self, ticker: str, period: str = "1mo") -> Dict[str, Any]:
        # A mock provider that generates fake data as a fallback
        print(f"[Fallback] Using MockProvider for {ticker}")
        base_price = 150.0
        current_price = base_price + random.uniform(-10, 10)
        
        historical_data = {}
        today = datetime.date.today()
        # Mocking 5 days of data
        for i in range(5, 0, -1):
            date_str = str(today - datetime.timedelta(days=i))
            historical_data[date_str] = current_price + random.uniform(-5, 5)
            
        warning = f"Mock provider only supports 5 days of data. Requested {period} could not be fully honored."
            
        return {
            "provider": "MockData",
            "name": f"{ticker} (Mock Corp)",
            "price": current_price,
            "previous_close": base_price,
            "historical_data": historical_data,
            "sma20_data": [None] * len(historical_data),
            "sma50_data": [None] * len(historical_data),
            "macd_line": [None] * len(historical_data),
            "macd_signal": [None] * len(historical_data),
            "rsi_data": [None] * len(historical_data),
            "recent_news": [{
                "title": "Mock News: Company hits new high",
                "summary": "This is a mock summary.",
                "publisher": "Mock Journal",
                "url": "https://example.com",
                "pubDate": "2026-06-20T00:00:00Z"
            }],
            "requested_period": period,
            "actual_period": "5 days",
            "warning": warning
        }

    def get_macro_news(self) -> list:
        return [{
            "title": "Mock Macro News: Global Markets Rally",
            "summary": "This is a mock summary of global events.",
            "publisher": "Global Mock News",
            "url": "https://example.com/macro",
            "pubDate": "2026-06-20T00:00:00Z"
        }]

    def get_prediction(self, ticker: str, days: int) -> Dict[str, Any]:
        # Generate some mock increasing trend
        last_price = 150.0
        dates = []
        prices = []
        today = datetime.date.today()
        for i in range(1, days + 1):
            dates.append(str(today + datetime.timedelta(days=i)))
            prices.append(last_price + (i * 0.5) + random.uniform(-1, 1))
        return {
            "dates": dates,
            "prices": prices
        }

    def get_timeframe_suggestions(self, ticker: str) -> Dict[str, str]:
        return {
            "1 Month": "BUY",
            "3 Months": "HOLD",
            "6 Months": "BUY",
            "1 Year": "SELL",
            "5 Years": "BUY",
            "Max": "HOLD"
        }
