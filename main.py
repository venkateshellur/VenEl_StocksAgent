import sys
import plotext as plt
from typing import Dict, Any

from dotenv import load_dotenv
load_dotenv()

from providers import YFinanceProvider, MockStockProvider
from llms import OpenAIProvider
from agent import StockAgent

def plot_trend(data: Dict[str, Any], ticker: str):
    dates = list(data['historical_data'].keys())
    prices = list(data['historical_data'].values())
    
    if not dates:
        return
        
    formatted_dates = []
    for d in dates:
        parts = d.split('-')
        if len(parts) == 3:
            formatted_dates.append(f"{parts[2]}/{parts[1]}/{parts[0]}")
        else:
            formatted_dates.append(d)
        
    plt.clear_figure()
    plt.title(f"{data.get('name', ticker)} Historical Prices")
    plt.plot(formatted_dates, prices, marker="dot")
    plt.xlabel("Date")
    plt.ylabel("Price")
    plt.show()

def main():
    data_providers = [
        YFinanceProvider(),
        MockStockProvider()
    ]
    
    llm_providers = [
        OpenAIProvider(model_name="gpt-4o"),
        OpenAIProvider(model_name="gpt-3.5-turbo")
    ]
    
    agent = StockAgent(llm_chain=llm_providers, data_chain=data_providers)
    
    print("\n" + "="*50)
    print("           INTELLIGENT STOCK AGENT V3")
    print("="*50)
    print("\nIMPORTANT DISCLAIMER / EULA:")
    print("This AI tool provides suggestions based strictly on historical trends.")
    print("These are NOT guaranteed financial predictions.")
    print("Decisions made based on this analysis are purely your own responsibility.")
    consent = input("\nDo you accept these terms? (y/n): ").strip().lower()
    
    if consent not in ['y', 'yes']:
        print("You must accept the terms to use this application. Exiting...")
        sys.exit(0)
    
    print("\n" + "-" * 50)
    print("Welcome! You can now query individual stocks or compare multiple.")
    print("Type 'list' to see popular tickers, or 'quit' at any prompt to exit.")
    print("\n[WEB APP] Prefer a browser UI? Run 'uvicorn api:app' in a separate terminal")
    print("          and visit http://localhost:8000")
    print("-" * 50)
    
    while True:
        user_input = input("\nEnter a stock ticker (e.g., AAPL) or multiple to compare: ").strip()
        if user_input.upper() in ['QUIT', 'EXIT', 'Q']:
            break
        if user_input.lower() == 'list':
            print("\n" + "="*50)
            print(f"{'TICKER':<10} | {'COMPANY NAME'}")
            print("-" * 50)
            for t, name in StockAgent.DEFAULT_TICKERS.items():
                print(f"{t:<10} | {name}")
            print("="*50)
            continue
        if not user_input:
            continue
            
        tickers = [t.strip().upper() for t in user_input.split(',')]
            
        period = input("Enter the historical timeline to analyze (e.g., '1mo', '3mo', '1y', '5d'): ").strip()
        if not period:
            period = "1mo"
            
        print("\n" + "="*50)
        print(f"Loading data and generating analysis...")
        result = agent.load_stocks(tickers, period)
        
        if not result["success"]:
            print(f"\nError: {result['error']}")
            continue
            
        for warning in result["warnings"]:
            print(warning)
            
        # Draw the console graphs
        print("\n" + "-"*50)
        for ticker, data in result["data"].items():
            plot_trend(data, ticker)
        print("-" * 50 + "\n")
        
        print("\n=== INITIAL ANALYSIS ===\n")
        print(result["analysis"])
        print("="*50 + "\n")
        
        ticker_display = ", ".join(tickers)
        print(f"--- Entered Discussion Mode for {ticker_display} ---")
        print("Type 'back' to choose new stocks, or ask follow-up questions.")
        while True:
            user_msg = input(f"\n[{ticker_display} Chat] > ").strip()
            if user_msg.lower() in ['back', 'exit', 'quit']:
                break
            if not user_msg:
                continue
                
            response = agent.chat(user_msg)
            print("\n" + response + "\n")
            print("-" * 50)

if __name__ == "__main__":
    main()
