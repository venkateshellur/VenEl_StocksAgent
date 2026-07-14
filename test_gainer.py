import yfinance as yf

tickers = ["AAPL", "MSFT", "NVDA", "GOOGL", "AMZN", "META", "TSLA"]
data = yf.download(tickers, period="1d", group_by="ticker", auto_adjust=True)

gains = {}
for ticker in tickers:
    if ticker in data:
        try:
            # Check if Open and Close exist for this ticker in the multiindex dataframe
            o = data[ticker]['Open'].iloc[-1]
            c = data[ticker]['Close'].iloc[-1]
            gain = ((c - o) / o) * 100
            gains[ticker] = gain
        except Exception as e:
            pass

print("Gains:", gains)
if gains:
    print("Top gainer:", max(gains, key=gains.get))
