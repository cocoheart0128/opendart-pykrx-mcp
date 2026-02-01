from mcp.server.fastmcp import FastMCP
from pykrx import stock
import requests
import os

mcp = FastMCP("opendart-pykrx-mcp")

@mcp.tool()
def krx_price(ticker: str, date: str):
    df = stock.get_market_ohlcv(date, date, ticker)
    return df.reset_index().to_dict()

@mcp.tool()
def dart_finance(corp_code: str, year: str = "2025"):
    url = "https://opendart.fss.or.kr/api/fnlttSinglAcnt.json"
    params = {
        "crtfc_key": os.getenv("DART_API_KEY"),
        "corp_code": corp_code,
        "bsns_year": year,
        "reprt_code": "11011"
    }
    return requests.get(url, params=params).json()

if __name__ == "__main__":
    mcp.run()
