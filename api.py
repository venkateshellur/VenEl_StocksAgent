from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import List

from dotenv import load_dotenv
load_dotenv()

from providers import YFinanceProvider, MockStockProvider
from llms import OpenAIProvider
from agent import StockAgent

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize Agent
data_providers = [YFinanceProvider(), MockStockProvider()]
llm_providers = [OpenAIProvider(model_name="gpt-4o"), OpenAIProvider(model_name="gpt-3.5-turbo")]
agent = StockAgent(llm_chain=llm_providers, data_chain=data_providers)

class AnalyzeRequest(BaseModel):
    tickers: List[str]
    period: str = "1mo"

class ChatRequest(BaseModel):
    message: str

class PredictRequest(BaseModel):
    ticker: str
    days: int

@app.post("/api/predict")
def predict(req: PredictRequest):
    # Try getting prediction from the first successful provider
    for provider in data_providers:
        try:
            res = provider.get_prediction(req.ticker, req.days)
            if "error" not in res:
                return res
        except Exception:
            continue
    raise HTTPException(status_code=500, detail="Prediction failed across all providers.")

class SuggestionRequest(BaseModel):
    ticker: str

@app.post("/api/suggestions")
def get_suggestions(req: SuggestionRequest):
    for provider in data_providers:
        try:
            res = provider.get_timeframe_suggestions(req.ticker)
            if res:
                return res
        except Exception:
            continue
    raise HTTPException(status_code=500, detail="Suggestions failed across all providers.")

@app.post("/api/analyze")
def analyze(req: AnalyzeRequest):
    result = agent.load_stocks(req.tickers, req.period)
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["error"])
    return result

@app.post("/api/analyze/data")
def analyze_data_only(req: AnalyzeRequest):
    # Lightweight endpoint that fetches data but skips the LLM chain
    agent.current_ticker = ", ".join(req.tickers)
    all_data = {}
    for ticker in req.tickers:
        try:
            data = agent._get_stock_data_with_fallback(ticker, req.period)
            all_data[ticker] = data
        except Exception as e:
            continue
            
    if not all_data:
        raise HTTPException(status_code=500, detail="Failed to fetch data")
        
    return {"success": True, "data": all_data}

@app.post("/api/chat")
def chat(req: ChatRequest):
    response = agent.chat(req.message)
    if "Error generating response" in response:
        raise HTTPException(status_code=500, detail=response)
    return {"response": response}

import subprocess

@app.post("/api/launch_console")
def launch_console():
    try:
        # For macOS, open a new Terminal window running main.py
        subprocess.Popen(["open", "-a", "Terminal", "run_agent.command"])
        return {"success": True}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

import yfinance as yf

@app.get("/api/tickers")
def get_tickers():
    tickers_dict = StockAgent.DEFAULT_TICKERS
    try:
        # Download latest price for all tickers in parallel
        data = yf.download(list(tickers_dict.keys()), period="1d", threads=True)
        closes = data['Close']
        
        result = {}
        for ticker, name in tickers_dict.items():
            try:
                # Get the last non-NaN close price for this ticker
                price_val = closes[ticker].dropna().iloc[-1]
                price = round(float(price_val), 2)
            except Exception:
                price = 0.0
                
            result[ticker] = {
                "name": name,
                "price": price
            }
        return result
    except Exception as e:
        # Fallback if download fails
        return {t: {"name": n, "price": 0.0} for t, n in tickers_dict.items()}

# Serve Frontend
import os
os.makedirs("frontend", exist_ok=True)
app.mount("/static", StaticFiles(directory="frontend"), name="static")

@app.get("/")
def read_root():
    return FileResponse("frontend/index.html")

@app.get("/api/top_gainer")
async def top_gainer():
    import yfinance as yf
    tickers = ["AAPL", "MSFT", "NVDA", "GOOGL", "AMZN", "META", "TSLA"]
    try:
        data = yf.download(tickers, period="1d", group_by="ticker", auto_adjust=True)
        gains = {}
        for ticker in tickers:
            if ticker in data:
                try:
                    o = data[ticker]['Open'].iloc[-1]
                    c = data[ticker]['Close'].iloc[-1]
                    gain = ((c - o) / o) * 100
                    gains[ticker] = gain
                except Exception:
                    pass
        if gains:
            top_ticker = max(gains, key=gains.get)
            return {"success": True, "ticker": top_ticker, "gain": float(gains[top_ticker])}
        return {"success": False, "error": "No data found"}
    except Exception as e:
        return {"success": False, "error": str(e)}
