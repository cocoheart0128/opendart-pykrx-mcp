"""
KRX 데이터 조회 및 매칭 도구

역할:
- KRX 종목코드와 OpenDART 기업코드 연결
- KRX 주가 데이터 조회
"""

from typing import Any, Optional
from dart_mcp.api_clients.krx.ticker import (
    match_krx_ticker_with_corp_code,
    get_krx_data,
)


async def get_krx_ticker_info(
    corp_name: str, stock_code: Optional[str] = None
) -> dict[str, Any]:
    """
    기업명과 종목코드로 KRX 정보 조회
    
    Args:
        corp_name (str): 기업명
        stock_code (str, optional): KRX 종목코드
    
    Returns:
        dict[str, Any]: KRX 매칭 정보
    """
    return match_krx_ticker_with_corp_code(corp_name, stock_code)


async def get_krx_stock_data(
    ticker: str, start_date: str, end_date: str
) -> dict[str, Any]:
    """
    KRX 주가 데이터 조회
    
    Args:
        ticker (str): 종목코드 (6자리, 예: 005930)
        start_date (str): 시작일자 (YYYYMMDD)
        end_date (str): 종료일자 (YYYYMMDD)
    
    Returns:
        dict[str, Any]: KRX 주가 데이터
    """
    return get_krx_data(ticker, start_date, end_date)
