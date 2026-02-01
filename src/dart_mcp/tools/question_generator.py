"""
금융 분석 질문 생성 및 관리

설계 원칙:
- 사용자 설정 기반으로 동적 질문 생성
- 다양한 카테고리의 분석 질문 제공
"""

from typing import List, Dict, Any


def generate_analysis_questions(
    corp_name: str,
    bsns_year: str,
    ticker: str,
    analysis_type: str = "all"
) -> List[Dict[str, str]]:
    """
    설정된 기업 정보 기반으로 분석 질문 생성
    
    Args:
        corp_name (str): 기업명
        bsns_year (str): 사업연도
        ticker (str): 종목코드
        analysis_type (str): 분석 유형 (all, financial, technical, competitive, fundamental)
    
    Returns:
        List[Dict[str, str]]: 질문 리스트
        [
            {
                "id": "unique_id",
                "category": "카테고리",
                "question": "질문",
                "description": "설명"
            },
            ...
        ]
    """
    
    questions = {
        "financial": [
            {
                "id": "q_revenue_trend",
                "category": "💰 수익성",
                "question": f"{corp_name}의 {bsns_year}년도 수익 추이는 어떻게 되나요?",
                "description": "매출액, 영업이익, 순이익 분석"
            },
            {
                "id": "q_profitability",
                "category": "💰 수익성",
                "question": f"{corp_name}의 수익성 지표(ROE, ROA)를 분석해주세요",
                "description": "자기자본 수익률, 총자산 수익률 분석"
            },
            {
                "id": "q_margin_analysis",
                "category": "💰 수익성",
                "question": f"{corp_name}의 {bsns_year}년도 각 이윤율을 분석해주세요",
                "description": "총이윤율, 영업이윤율, 순이윤율 분석"
            }
        ],
        "financial_stability": [
            {
                "id": "q_debt_ratio",
                "category": "🏦 안정성",
                "question": f"{corp_name}의 부채 현황과 부채비율은 건전한가요?",
                "description": "부채비율, 차입금, 이자 보상 능력 분석"
            },
            {
                "id": "q_liquidity",
                "category": "🏦 안정성",
                "question": f"{corp_name}의 유동성 지표를 분석해주세요",
                "description": "유동비율, 당좌비율, 현금비율 분석"
            },
            {
                "id": "q_asset_quality",
                "category": "🏦 안정성",
                "question": f"{corp_name}의 자산의 질은 어떤 수준인가요?",
                "description": "자산 구성, 무형자산, 감가상각 분석"
            }
        ],
        "technical": [
            {
                "id": "q_stock_price_trend",
                "category": "📈 기술적",
                "question": f"{ticker}의 최근 주가 추이와 변동성은?",
                "description": "종가, 고가, 저가, 거래량 분석"
            },
            {
                "id": "q_volatility",
                "category": "📈 기술적",
                "question": f"{ticker}의 주가 변동성과 리스크는?",
                "description": "표준편차, 변동계수 분석"
            },
            {
                "id": "q_volume_trend",
                "category": "📈 기술적",
                "question": f"{ticker}의 거래량 추이는 어떤가요?",
                "description": "거래량 변화, 거래대금 분석"
            }
        ],
        "competitive": [
            {
                "id": "q_industry_position",
                "category": "🎯 경쟁력",
                "question": f"{corp_name}의 업계 내 경쟁 지위는?",
                "description": "시장점유율, 동종사 대비 분석"
            },
            {
                "id": "q_growth_potential",
                "category": "🎯 경쟁력",
                "question": f"{corp_name}의 성장 가능성은?",
                "description": "신제품, 신규 사업, 시장 확대 가능성"
            },
            {
                "id": "q_competitive_advantage",
                "category": "🎯 경쟁력",
                "question": f"{corp_name}의 경쟁 우위 요소는?",
                "description": "브랜드, 기술, 비용 경쟁력 분석"
            }
        ],
        "fundamental": [
            {
                "id": "q_valuation",
                "category": "📊 기본",
                "question": f"{corp_name}의 현재 주가는 합리적으로 평가되고 있나요?",
                "description": "PER, PBR, 현금흐름 분석"
            },
            {
                "id": "q_dividend",
                "category": "📊 기본",
                "question": f"{corp_name}의 배당 정책은?",
                "description": "배당금, 배당수익률, 배당 안정성"
            },
            {
                "id": "q_future_outlook",
                "category": "📊 기본",
                "question": f"{corp_name}의 {int(bsns_year)+1}년 전망은?",
                "description": "향후 실적, 성장률, 리스크 요소"
            }
        ],
        "risk": [
            {
                "id": "q_financial_risk",
                "category": "⚠️ 위험",
                "question": f"{corp_name}의 재무적 위험 요소는?",
                "description": "손실, 부채 위험, 이자 비용"
            },
            {
                "id": "q_operational_risk",
                "category": "⚠️ 위험",
                "question": f"{corp_name}이 직면한 영업 위험은?",
                "description": "수급 변화, 경쟁 심화, 공급 이슈"
            },
            {
                "id": "q_external_risk",
                "category": "⚠️ 위험",
                "question": f"{corp_name}의 외부 위협 요소는?",
                "description": "경기, 규제, 환율, 지정학적 리스크"
            }
        ]
    }
    
    # 분석 유형에 따라 질문 필터링
    if analysis_type == "all":
        result = []
        for category_questions in questions.values():
            result.extend(category_questions)
        return result
    else:
        return questions.get(analysis_type, [])


def get_analysis_categories() -> Dict[str, str]:
    """분석 카테고리 반환"""
    return {
        "all": "📋 전체",
        "financial": "💰 수익성",
        "financial_stability": "🏦 안정성",
        "technical": "📈 기술적",
        "competitive": "🎯 경쟁력",
        "fundamental": "📊 기본",
        "risk": "⚠️ 위험"
    }
