"""
KRX 종목코드 관련 유틸리티

설계 원칙:
- KRX 종목코드와 OpenDART 기업코드 간의 매핑
- pykrx를 활용한 KRX 데이터 조회
"""

from typing import Optional, Dict, Any
from pykrx import stock
import logging

logger = logging.getLogger(__name__)


def match_krx_ticker_with_corp_code(
    corp_name: str, stock_code: Optional[str] = None
) -> Optional[Dict[str, Any]]:
    """
    기업명과 KRX 종목코드를 기반으로 KRX 데이터 매칭
    
    Args:
        corp_name (str): 기업명 (예: "삼성전자")
        stock_code (str, optional): KRX 종목코드 (예: "005930")
    
    Returns:
        Dict[str, Any]: 매칭 정보
        {
            "corp_name": "기업명",
            "stock_code": "종목코드",
            "matched": True/False
        }
    """
    try:
        # stock_code가 제공된 경우 직접 사용
        if stock_code:
            # stock_code 유효성 확인 (간단한 검증)
            if isinstance(stock_code, str) and len(stock_code) == 6 and stock_code.isdigit():
                return {
                    "corp_name": corp_name,
                    "stock_code": stock_code,
                    "matched": True,
                    "source": "provided"
                }
        
        # stock_code가 없으면 기업명으로 KRX에서 검색
        # pykrx에서 지원하는 기능을 활용하여 종목코드 찾기
        # (주: pykrx 라이브러리에서 직접 검색하는 기능이 제한적이므로 부분 구현)
        
        logger.warning(f"기업명 '{corp_name}'에 대한 자동 종목코드 검색은 stock_code 제공 필요")
        
        return {
            "corp_name": corp_name,
            "stock_code": stock_code,
            "matched": bool(stock_code),
            "source": "not_matched"
        }
    
    except Exception as e:
        logger.error(f"KRX 종목코드 매칭 실패: {str(e)}")
        return {
            "corp_name": corp_name,
            "stock_code": stock_code,
            "matched": False,
            "error": str(e)
        }


def get_krx_data(
    ticker: str, start_date: str, end_date: str
) -> Optional[Dict[str, Any]]:
    """
    KRX 주가 데이터 조회
    
    Args:
        ticker (str): KRX 종목코드 (6자리)
        start_date (str): 시작일자 (YYYYMMDD)
        end_date (str): 종료일자 (YYYYMMDD)
    
    Returns:
        Dict[str, Any]: {
            "ticker": "종목코드",
            "start_date": "시작일자",
            "end_date": "종료일자",
            "data": DataFrame (딕셔너리로 변환),
            "count": "데이터 개수"
        }
    """
    try:
        df = stock.get_market_ohlcv(start_date, end_date, ticker)
        
        if df.empty:
            return {
                "ticker": ticker,
                "start_date": start_date,
                "end_date": end_date,
                "data": None,
                "count": 0,
                "status": "no_data"
            }
        
        return {
            "ticker": ticker,
            "start_date": start_date,
            "end_date": end_date,
            "data": df.reset_index().to_dict('records'),
            "count": len(df),
            "status": "success",
            "summary": {
                "최고가": float(df['고가'].max()),
                "최저가": float(df['저가'].min()),
                "평균거래량": float(df['거래량'].mean()),
                "최종종가": float(df['종가'].iloc[-1])
            }
        }
    
    except Exception as e:
        logger.error(f"KRX 데이터 조회 실패 (종목: {ticker}): {str(e)}")
        return {
            "ticker": ticker,
            "start_date": start_date,
            "end_date": end_date,
            "data": None,
            "count": 0,
            "status": "error",
            "error": str(e)
        }
