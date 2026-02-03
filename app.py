import streamlit as st
import os
import sys
import pandas as pd
from dotenv import load_dotenv
from pykrx import stock
from google import genai
import json
from datetime import datetime
import asyncio
from pathlib import Path

# =====================
# Path Setup
# =====================
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

# =====================
# ENV
# =====================
load_dotenv()

GEMINI_KEY = os.getenv("GEMINI_API_KEY")
DART_KEY = os.getenv("DART_API_KEY")

# API 키 검증
if not GEMINI_KEY:
    st.error("⚠️ GEMINI_API_KEY 환경변수가 설정되지 않았습니다.")
    st.stop()

if not DART_KEY:
    st.error("⚠️ DART_API_KEY 환경변수가 설정되지 않았습니다.")
    st.stop()

# =====================
# Database Initialization
# =====================
# sqlite 디렉토리 생성
db_dir = Path(__file__).parent / "sqlite"
db_dir.mkdir(exist_ok=True)
os.environ["DB_PATH"] = str(db_dir / "dart.db")

client = genai.Client(api_key=GEMINI_KEY)

# =====================
# Import dart_mcp tools
# =====================
try:
    from dart_mcp.tools import (
        get_financial_stmt,
        get_stock_summary,
        get_debt_summary,
        get_investment_summary,
        get_people_summary,
        get_company_financial_stmt_list,
        get_krx_ticker_info,
        get_krx_stock_data,
        generate_analysis_questions,
        get_analysis_categories,
    )
    from dart_mcp.api_clients.dart.corp_list import get_corp_list
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity
except ImportError as e:
    st.error(f"❌ dart_mcp 도구를 불러올 수 없습니다: {e}")
    st.stop()

# =====================
# Cached Company Search Function
# =====================
@st.cache_data(ttl=3600)  # 1시간 캐시
def get_company_list_cached():
    """DART에서 기업 목록을 조회하고 캐시"""
    try:
        with st.spinner("DART에서 기업 정보를 조회 중입니다..."):
            companies = get_corp_list()
            return companies
    except Exception as e:
        st.error(f"❌ 기업 정보 조회 실패: {str(e)}")
        return []

def search_companies_by_name(corp_name: str, k: int = 10):
    """캐시된 기업 데이터에서 기업명으로 검색"""
    companies = get_company_list_cached()
    
    if not companies:
        return []
    
    # 기업명 필터링
    search_term = corp_name.lower()
    filtered = [c for c in companies if search_term in c.get("corp_name", "").lower()]
    
    if len(filtered) <= k:
        return filtered
    
    # TF-IDF 기반 유사도 검색 (더 나은 결과)
    try:
        candidate_names = [c.get("corp_name", "") for c in filtered]
        vectorizer = TfidfVectorizer(analyzer='char')
        tfidf_matrix = vectorizer.fit_transform(candidate_names + [corp_name])
        similarity = cosine_similarity(tfidf_matrix[-1:], tfidf_matrix[:-1]).flatten()
        
        # 유사도 순서대로 정렬
        top_indices = (-similarity).argsort()[:k]
        return [filtered[i] for i in top_indices]
    except:
        # 유사도 계산 실패 시 그냥 첫 k개 반환
        return filtered[:k]

# =====================
# Initialize Cache on Startup
# =====================
def init_company_cache():
    """앱 시작 시 기업 정보 캐시 로드"""
    with st.spinner("📥 기업 정보를 로드 중입니다..."):
        companies = get_company_list_cached()
        if companies:
            st.success(f"✅ {len(companies)}개 기업 정보 로드 완료!")
            return True
        else:
            st.warning("⚠️ 기업 정보를 불러올 수 없습니다.")
            return False

# =====================
# Streamlit Config
# =====================
st.set_page_config(layout="wide", page_title="OpenDART + pykrx Analysis")
st.title("📊 OpenDART + pykrx MCP")
st.markdown("Gemini AI를 활용한 금융 데이터 분석")

# =====================
# Helper functions for async
# =====================
def run_async(coro):
    """비동기 함수를 실행하기 위한 헬퍼 함수"""
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    return loop.run_until_complete(coro)

# =====================
# Sidebar - 입력 설정
# =====================
with st.sidebar:
    st.header("⚙️ 조회 설정")
    
    # 회사명으로 검색
    st.subheader("1️⃣ 기업 검색")
    company_name = st.text_input("기업명 검색", "삼성전자", key="company_search_input")
    
    search_col1, search_col2 = st.columns([3, 1])
    with search_col1:
        search_button = st.button("🔍 기업 검색", key="company_search_button")
    
    selected_corp_code = None
    selected_stock_code = None
    
    # 검색 결과 세션 상태 초기화
    if "search_results" not in st.session_state:
        st.session_state.search_results = []
    
    if search_button and company_name:
        try:
            # 캐시된 데이터에서 검색 (캐시 제거됨)
            results = search_companies_by_name(company_name, k=10)
            st.session_state.search_results = results
            
            if results:
                st.success(f"✅ {len(results)}개의 기업을 찾았습니다.")
            else:
                st.warning(f"⚠️ '{company_name}'에 해당하는 기업을 찾을 수 없습니다.")
        except Exception as e:
            st.error(f"❌ 기업 검색 실패: {str(e)}")
    
    # 검색 결과가 있으면 선택 박스 표시
    if st.session_state.search_results:
        corp_options = {
            f"{r.get('corp_name', '')} ({r.get('stock_code', 'N/A')})": {
                'corp_code': r.get('corp_code', ''),
                'stock_code': r.get('stock_code', '')
            }
            for r in st.session_state.search_results
        }
        selected_name = st.selectbox("기업 선택", list(corp_options.keys()), key="company_select_box")
        selected_info = corp_options[selected_name]
        selected_corp_code = selected_info['corp_code']
        selected_stock_code = selected_info['stock_code']
        
        st.session_state.selected_corp_code = selected_corp_code
        st.session_state.selected_corp_name = selected_name.split(" (")[0]
        st.session_state.selected_stock_code = selected_stock_code
        
        # KRX 매칭 정보 표시
        st.info(f"📌 기업: {st.session_state.selected_corp_name}\n🔗 DART코드: {selected_corp_code}\n📈 KRX종목: {selected_stock_code}")
    
    # 기존 선택 유지 및 수동 입력
    if "selected_corp_code" in st.session_state and st.session_state.selected_corp_code:
        selected_corp_code = st.session_state.selected_corp_code
        selected_stock_code = st.session_state.get('selected_stock_code', '')
        st.info(f"📌 기업: {st.session_state.get('selected_corp_name', '')}\n🔗 DART: {selected_corp_code}\n📈 KRX: {selected_stock_code}")
    
    st.divider()
    
    # 주가 조회 설정 (자동 매칭 또는 수동 입력)
    st.subheader("2️⃣ 주가 조회 설정")
    
    # 자동 매칭된 종목코드 사용 또는 수동 입력
    if selected_stock_code and selected_stock_code != 'N/A':
        ticker = st.text_input("종목코드 (KRX)", selected_stock_code, disabled=True)
        st.caption("✅ 자동 매칭된 종목코드")
    else:
        ticker = st.text_input("종목코드 (KRX)", "005930")
    
    col1, col2 = st.columns(2)
    with col1:
        start_date = st.text_input("시작일자 (YYYYMMDD)", "20250101")
    with col2:
        end_date = st.text_input("종료일자 (YYYYMMDD)", "20260130")
    
    st.divider()
    
    # 재무 조회 설정
    st.subheader("3️⃣ 재무제표 조회 설정")
    bsns_year = st.text_input("사업연도", "2025")
    reprt_code = st.selectbox(
        "보고서 구분",
        ["11011", "11012", "11013", "11014"],
        format_func=lambda x: {
            "11011": "사업보고서",
            "11012": "반기보고서",
            "11013": "분기보고서(1분기)",
            "11014": "분기보고서(3분기)"
        }.get(x)
    )
    
    fs_div = st.selectbox(
        "재무제표 구분",
        ["OFS", "CFS"],
        format_func=lambda x: "개별 재무제표" if x == "OFS" else "연결 재무제표"
    )

# =====================
# Session State
# =====================
if "krx_df" not in st.session_state:
    st.session_state.krx_df = None
if "krx_data" not in st.session_state:
    st.session_state.krx_data = None
if "financial_data" not in st.session_state:
    st.session_state.financial_data = None
if "stock_summary" not in st.session_state:
    st.session_state.stock_summary = None
if "debt_summary" not in st.session_state:
    st.session_state.debt_summary = None
if "gemini_result" not in st.session_state:
    st.session_state.gemini_result = None
if "selected_corp_code" not in st.session_state:
    st.session_state.selected_corp_code = None
if "selected_corp_name" not in st.session_state:
    st.session_state.selected_corp_name = None
if "selected_stock_code" not in st.session_state:
    st.session_state.selected_stock_code = None
if "single_question_result" not in st.session_state:
    st.session_state.single_question_result = None
if "multiple_questions_results" not in st.session_state:
    st.session_state.multiple_questions_results = []
if "selected_questions" not in st.session_state:
    st.session_state.selected_questions = []
if "question_results" not in st.session_state:
    st.session_state.question_results = {}
if "generated_questions" not in st.session_state:
    st.session_state.generated_questions = []

# =====================
# Main Layout
# =====================
tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs(["📈 KRX 주가", "📋 재무제표", "📊 주식 요약", "💳 부채 정보", "❓ 질문 분석", "🤖 Gemini 분석"])

# =====================
# TAB 1: KRX 주가 조회
# =====================
with tab1:
    st.subheader("📈 KRX 주가 데이터 조회")
    
    col1, col2 = st.columns([2, 1])
    with col1:
        krx_button = st.button("🔄 KRX 주가 조회", key="krx_button")
    with col2:
        if st.session_state.selected_stock_code and st.session_state.selected_stock_code != 'N/A':
            krx_auto_button = st.button("🔗 자동 매칭 조회", key="krx_auto_button")
        else:
            krx_auto_button = False
    
    if krx_button or krx_auto_button:
        try:
            with st.spinner("KRX 데이터를 조회 중입니다..."):
                # 날짜 포맷 검증
                try:
                    datetime.strptime(start_date, "%Y%m%d")
                    datetime.strptime(end_date, "%Y%m%d")
                except ValueError:
                    st.error("❌ 날짜 형식이 잘못되었습니다. YYYYMMDD 형식으로 입력하세요.")
                    st.stop()
                
                # get_krx_stock_data 함수 호출
                krx_result = run_async(get_krx_stock_data(ticker, start_date, end_date))
                
                if krx_result and krx_result.get("status") == "success":
                    st.session_state.krx_data = krx_result
                    st.success("✅ KRX 데이터 조회 완료")
                    
                    # 데이터프레임 생성
                    if krx_result.get("data"):
                        df = pd.DataFrame(krx_result["data"])
                        st.session_state.krx_df = df
                        st.dataframe(df, use_container_width=True)
                        
                        # 기본 통계
                        col1, col2, col3, col4 = st.columns(4)
                        with col1:
                            st.metric("최고가", f"₩{krx_result['summary']['최고가']:,.0f}")
                        with col2:
                            st.metric("최저가", f"₩{krx_result['summary']['최저가']:,.0f}")
                        with col3:
                            st.metric("평균 거래량", f"{krx_result['summary']['평균거래량']:,.0f}")
                        with col4:
                            st.metric("최종 종가", f"₩{krx_result['summary']['최종종가']:,.0f}")
                        
                        # 차트
                        if '종가' in df.columns:
                            st.line_chart(df['종가'], use_container_width=True)
                else:
                    st.warning(f"⚠️ 데이터를 조회할 수 없습니다: {krx_result.get('error', '알 수 없는 오류')}")
        
        except Exception as e:
            st.error(f"❌ KRX 조회 실패: {str(e)}")

# =====================
# TAB 2: 재무제표 조회
# =====================
with tab2:
    st.subheader("📋 DART 재무제표 조회")
    
    if st.button("🔄 재무제표 조회", key="financial_button"):
        if not st.session_state.selected_corp_code:
            st.warning("⚠️ 먼저 사이드바에서 기업을 검색하고 선택하세요.")
        else:
            try:
                with st.spinner("재무제표를 조회 중입니다..."):
                    financial_data = run_async(
                        get_financial_stmt(
                            corp_code=st.session_state.selected_corp_code,
                            bsns_year=bsns_year,
                            reprt_code=reprt_code,
                            fs_div=fs_div
                        )
                    )
                    
                    if financial_data:
                        st.session_state.financial_data = financial_data
                        st.success("✅ 재무제표 조회 완료")
                        
                        # DataFrame으로 변환
                        df_financial = pd.DataFrame(financial_data)
                        st.dataframe(df_financial, use_container_width=True)
                        
                        # JSON 뷰
                        with st.expander("📋 상세 JSON 데이터"):
                            st.json(financial_data[:10] if len(financial_data) > 10 else financial_data)
                    else:
                        st.warning("⚠️ 조회된 재무제표 데이터가 없습니다.")
            
            except Exception as e:
                st.error(f"❌ 재무제표 조회 실패: {str(e)}")

# =====================
# TAB 3: 주식 요약
# =====================
with tab3:
    st.subheader("📊 주식 정보 요약")
    
    if st.button("🔄 주식 요약 조회", key="stock_summary_button"):
        if not st.session_state.selected_corp_code:
            st.warning("⚠️ 먼저 사이드바에서 기업을 검색하고 선택하세요.")
        else:
            try:
                with st.spinner("주식 정보를 조회 중입니다..."):
                    stock_summary = run_async(
                        get_stock_summary(
                            corp_code=st.session_state.selected_corp_code,
                            bsns_year=bsns_year,
                            reprt_code=reprt_code
                        )
                    )
                    
                    if stock_summary:
                        st.session_state.stock_summary = stock_summary
                        st.success("✅ 주식 정보 조회 완료")
                        st.json(stock_summary)
                    else:
                        st.warning("⚠️ 조회된 주식 정보가 없습니다.")
            
            except Exception as e:
                st.error(f"❌ 주식 정보 조회 실패: {str(e)}")

# =====================
# TAB 4: 부채 정보
# =====================
with tab4:
    st.subheader("💳 부채 정보 요약")
    
    if st.button("🔄 부채 정보 조회", key="debt_summary_button"):
        if not st.session_state.selected_corp_code:
            st.warning("⚠️ 먼저 사이드바에서 기업을 검색하고 선택하세요.")
        else:
            try:
                with st.spinner("부채 정보를 조회 중입니다..."):
                    debt_summary = run_async(
                        get_debt_summary(
                            corp_code=st.session_state.selected_corp_code,
                            bsns_year=bsns_year,
                            reprt_code=reprt_code
                        )
                    )
                    
                    if debt_summary:
                        st.session_state.debt_summary = debt_summary
                        st.success("✅ 부채 정보 조회 완료")
                        st.json(debt_summary)
                    else:
                        st.warning("⚠️ 조회된 부채 정보가 없습니다.")
            
            except Exception as e:
                st.error(f"❌ 부채 정보 조회 실패: {str(e)}")

# =====================
# TAB 5: 질문 분석 (직접 질문 + 추천 질문)
# =====================
with tab5:
    st.subheader("❓ 기업 분석 질문")
    
    if not st.session_state.selected_corp_code:
        st.warning("⚠️ 먼저 사이드바에서 기업을 검색하고 선택하세요.")
    else:
        # 현재 선택된 기업 정보 표시
        col_info1, col_info2, col_info3 = st.columns(3)
        with col_info1:
            st.info(f"📌 기업: {st.session_state.selected_corp_name}")
        with col_info2:
            st.info(f"📈 종목: {ticker}")
        with col_info3:
            st.info(f"📅 연도: {bsns_year}년")
        
        st.divider()
        
        # 질문 방식 선택 (직접 입력 vs 추천 질문)
        question_mode = st.radio(
            "질문 방식",
            ["💬 직접 질문", "💡 추천 질문 선택"],
            horizontal=True
        )
        
        st.divider()
        
        # ===== 직접 질문 모드 =====
        if question_mode == "💬 직접 질문":
            # 질문 입력 방식 선택
            input_mode = st.radio(
                "입력 방식",
                ["단일 질문", "다중 질문"],
                horizontal=True,
                key="direct_input_mode"
            )
            
            st.divider()
            
            if input_mode == "단일 질문":
                # 단일 질문 입력
                st.subheader("💬 질문 입력")
                user_question = st.text_area(
                    "분석하고 싶은 질문을 입력하세요",
                    placeholder=f"예: {st.session_state.selected_corp_name}의 최근 수익성 추이는 어떻게 되나요?",
                    height=100,
                    key="single_question"
                )
                
                col_ask, col_clear = st.columns([3, 1])
                with col_ask:
                    ask_button = st.button("🤖 질문 분석", key="ask_question", type="primary")
                with col_clear:
                    if st.button("🗑️ 초기화", key="clear_question"):
                        st.session_state.single_question_result = None
                        st.rerun()
                
                if ask_button and user_question:
                    try:
                        with st.spinner("AI가 분석 중입니다..."):
                            # 질문에 맥락 추가
                            context = f"""
너는 전문적인 금융 애널리스트다.

기업: {st.session_state.selected_corp_name}
종목코드: {ticker}
사업연도: {bsns_year}

다음 질문에 대해 【실제 데이터에만 기반하여】 답변해주세요:

질문: {user_question}

중요 지시사항:
⚠️ 반드시 아래 규칙을 따르세요:
1. 제공된 실제 데이터에만 기반하여 분석하세요
2. 데이터가 없는 부분은 "【데이터 부족】 해당 정보가 없어 분석할 수 없습니다"라고 명확히 표시하세요
3. 가정이나 추측은 절대 포함하지 마세요
4. 실제 수치, 지표, 정보가 있을 때만 답변하세요
5. 가상의 그래프, 시뮬레이션, 예상 시나리오를 포함하지 마세요
6. 데이터 범위 내에서만 답변하세요

이용 가능한 실제 데이터:
- KRX 주가 데이터: 존재하는 경우만
- DART 재무정보: 조회된 데이터만
- 업계 정보: 실제 데이터만

실제 데이터만을 기반으로 객관적이고 정직한 분석을 제공해주세요.
"""
                            
                            response = client.models.generate_content(
                                model="gemini-2.5-flash",
                                contents=context
                            )
                            
                            st.session_state.single_question_result = {
                                "question": user_question,
                                "answer": response.text,
                                "timestamp": datetime.now()
                            }
                            
                            st.success("✅ 분석 완료!")
                    
                    except Exception as e:
                        st.error(f"❌ 분석 실패: {str(e)}")
                
                # 이전 결과 표시
                if hasattr(st.session_state, 'single_question_result') and st.session_state.single_question_result:
                    st.divider()
                    st.subheader("📊 분석 결과")
                    
                    with st.container(border=True):
                        st.markdown(f"**Q: {st.session_state.single_question_result['question']}**")
                        st.divider()
                        st.markdown(st.session_state.single_question_result['answer'])
                    
                    # 결과 다운로드
                    result_text = f"""기업: {st.session_state.selected_corp_name}
종목코드: {ticker}
사업연도: {bsns_year}
분석일시: {st.session_state.single_question_result['timestamp'].strftime('%Y-%m-%d %H:%M:%S')}

{'='*80}
질문
{'='*80}

{st.session_state.single_question_result['question']}

{'='*80}
분석 결과
{'='*80}

{st.session_state.single_question_result['answer']}
"""
                    
                    st.download_button(
                        label="📥 분석 결과 다운로드",
                        data=result_text,
                        file_name=f"question_analysis_{st.session_state.selected_corp_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
                        mime="text/plain"
                    )
            
            else:  # 다중 질문
                st.subheader("💬 여러 질문 입력 (줄 바꿈으로 분리)")
                
                multiple_questions = st.text_area(
                    "분석하고 싶은 질문들을 입력하세요 (각 질문은 줄바꿈으로 구분)",
                    placeholder=f"""예시:
{st.session_state.selected_corp_name}의 최근 수익성은?
부채비율은 건전한가?
경쟁사 대비 경쟁력은?
향후 성장 가능성은?""",
                    height=150,
                    key="multiple_questions"
                )
                
                col_ask_multi, col_clear_multi = st.columns([3, 1])
                with col_ask_multi:
                    ask_multi_button = st.button("🚀 모든 질문 분석", key="ask_multiple_questions", type="primary")
                with col_clear_multi:
                    if st.button("🗑️ 초기화", key="clear_multiple_questions"):
                        st.session_state.multiple_questions_results = []
                        st.rerun()
                
                if ask_multi_button and multiple_questions:
                    try:
                        # 질문 파싱 (줄바꿈 기준)
                        questions_list = [q.strip() for q in multiple_questions.split('\n') if q.strip()]
                        
                        if not questions_list:
                            st.warning("⚠️ 유효한 질문이 없습니다.")
                        else:
                            st.session_state.multiple_questions_results = []
                            progress_bar = st.progress(0)
                            status_text = st.empty()
                            
                            with st.spinner("AI가 모든 질문을 분석 중입니다..."):
                                for idx, question in enumerate(questions_list):
                                    status_text.text(f"분석 중... ({idx + 1}/{len(questions_list)})")
                                    
                                    context = f"""
너는 전문적인 금융 애널리스트다.

기업: {st.session_state.selected_corp_name}
종목코드: {ticker}
사업연도: {bsns_year}

다음 질문에 대해 【실제 데이터에만 기반하여】 답변해주세요:

질문: {question}

중요 지시사항:
⚠️ 반드시 아래 규칙을 따르세요:
1. 제공된 실제 데이터에만 기반하여 분석하세요
2. 데이터가 없는 부분은 "【데이터 부족】 해당 정보가 없어 분석할 수 없습니다"라고 명확히 표시하세요
3. 가정이나 추측은 절대 포함하지 마세요
4. 실제 수치, 지표, 정보가 있을 때만 답변하세요
5. 가상의 그래프, 시뮬레이션, 예상 시나리오를 포함하지 마세요
6. 데이터 범위 내에서만 답변하세요

이용 가능한 실제 데이터:
- KRX 주가 데이터: 존재하는 경우만
- DART 재무정보: 조회된 데이터만
- 업계 정보: 실제 데이터만

실제 데이터만을 기반으로 객관적이고 정직한 분석을 제공해주세요.
"""
                                    
                                    response = client.models.generate_content(
                                        model="gemini-2.5-flash",
                                        contents=context
                                    )
                                    
                                    st.session_state.multiple_questions_results.append({
                                        "question": question,
                                        "answer": response.text
                                    })
                                    
                                    progress_bar.progress((idx + 1) / len(questions_list))
                            
                            status_text.empty()
                            st.success(f"✅ {len(st.session_state.multiple_questions_results)}개 질문 분석 완료!")
                    
                    except Exception as e:
                        st.error(f"❌ 분석 실패: {str(e)}")
                
                # 이전 결과 표시
                if st.session_state.multiple_questions_results:
                    st.divider()
                    st.subheader(f"📊 분석 결과 ({len(st.session_state.multiple_questions_results)}개)")
                    
                    # 탭으로 각 질문의 답변 표시
                    if len(st.session_state.multiple_questions_results) > 0:
                        # 개별 질문별 Expander
                        for idx, result in enumerate(st.session_state.multiple_questions_results, 1):
                            with st.expander(f"Q{idx}. {result['question']}", expanded=(idx == 1)):
                                st.markdown(result['answer'])
                    
                    # 전체 결과 다운로드
                    all_results_text = f"""기업: {st.session_state.selected_corp_name}
종목코드: {ticker}
사업연도: {bsns_year}
분석일시: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
총 질문 수: {len(st.session_state.multiple_questions_results)}

{'='*80}
분석 결과
{'='*80}

"""
                    
                    for idx, result in enumerate(st.session_state.multiple_questions_results, 1):
                        all_results_text += f"\n\n{'─'*80}\nQ{idx}. {result['question']}\n{'─'*80}\n\n{result['answer']}\n"
                    
                    st.download_button(
                        label="📥 모든 분석 결과 다운로드",
                        data=all_results_text,
                        file_name=f"questions_analysis_{st.session_state.selected_corp_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
                        mime="text/plain"
                    )
        
        # ===== 추천 질문 모드 =====
        else:  # 추천 질문 선택
            # 분석 카테고리 선택
            col1, col2 = st.columns([2, 1])
            with col1:
                categories = get_analysis_categories()
                selected_category = st.selectbox(
                    "분석 카테고리 선택",
                    list(categories.keys()),
                    format_func=lambda x: categories[x],
                    key="category_select"
                )
            
            with col2:
                st.write("")  # 스페이서
                st.write("")
                refresh_button = st.button("🔄 질문 새로고침", key="refresh_questions")
            
            # 질문 생성
            if refresh_button or not st.session_state.get("generated_questions"):
                questions = generate_analysis_questions(
                    corp_name=st.session_state.selected_corp_name,
                    bsns_year=bsns_year,
                    ticker=ticker,
                    analysis_type=selected_category
                )
                st.session_state.generated_questions = questions
            else:
                questions = st.session_state.get("generated_questions", [])
            
            # 질문 선택 UI
            st.subheader(f"💡 추천 질문 ({len(questions)}개)")
            
            # 전체 선택/해제 버튼
            col_select_all, col_select_none = st.columns(2)
            with col_select_all:
                if st.button("✅ 모두 선택", key="select_all_questions"):
                    st.session_state.selected_questions = [q["id"] for q in questions]
                    st.rerun()
            
            with col_select_none:
                if st.button("❌ 모두 해제", key="deselect_all_questions"):
                    st.session_state.selected_questions = []
                    st.rerun()
            
            st.divider()
            
            # 질문 목록 표시
            for question in questions:
                col_check, col_text = st.columns([0.15, 0.85])
                
                with col_check:
                    is_selected = st.checkbox(
                        "",
                        value=question["id"] in st.session_state.selected_questions,
                        key=f"q_{question['id']}"
                    )
                    
                    if is_selected and question["id"] not in st.session_state.selected_questions:
                        st.session_state.selected_questions.append(question["id"])
                    elif not is_selected and question["id"] in st.session_state.selected_questions:
                        st.session_state.selected_questions.remove(question["id"])
                
                with col_text:
                    with st.container(border=True):
                        st.markdown(f"**{question['category']}** • {question['question']}")
                        st.caption(f"📝 {question['description']}")
            
            st.divider()
            
            # 선택된 질문 분석 실행
            if st.session_state.selected_questions:
                col_run, col_count = st.columns([3, 1])
                with col_run:
                    run_button = st.button("🚀 선택된 질문 분석 시작", key="run_questions", type="primary")
                with col_count:
                    st.metric("선택된 질문", len(st.session_state.selected_questions))
                
                if run_button:
                    try:
                        with st.spinner("AI가 질문들을 분석 중입니다..."):
                            st.session_state.question_results = {}
                            progress_bar = st.progress(0)
                            
                            # 선택된 질문들 처리
                            selected_q_objects = [q for q in questions if q["id"] in st.session_state.selected_questions]
                            
                            for idx, question in enumerate(selected_q_objects):
                                # 프롬프트 구성
                                prompt = f"""너는 전문적인 금융 애널리스트다.

기업: {st.session_state.selected_corp_name}
사업연도: {bsns_year}
종목코드: {ticker}

다음 질문에 대해 【실제 데이터에만 기반하여】 답변해주세요:

질문: {question['question']}
분석 카테고리: {question['category']}

중요 지시사항:
⚠️ 반드시 아래 규칙을 따르세요:
1. 제공된 실제 데이터에만 기반하여 분석하세요
2. 데이터가 없는 부분은 "【데이터 부족】 해당 정보가 없어 분석할 수 없습니다"라고 명확히 표시하세요
3. 가정이나 추측은 절대 포함하지 마세요
4. 실제 수치, 지표, 정보가 있을 때만 답변하세요
5. 가상의 그래프, 시뮬레이션, 예상 시나리오를 포함하지 마세요
6. 데이터 범위 내에서만 답변하세요

이용 가능한 실제 데이터:
- KRX 주가 데이터: 존재하는 경우만
- DART 재무정보: 조회된 데이터만
- 업계 정보: 실제 데이터만

실제 데이터만을 기반으로 객관적이고 정직한 분석을 제공해주세요."""
                                
                                # Gemini API 호출
                                response = client.models.generate_content(
                                    model="gemini-2.5-flash",
                                    contents=prompt
                                )
                                
                                st.session_state.question_results[question["id"]] = {
                                    "question": question["question"],
                                    "category": question["category"],
                                    "answer": response.text
                                }
                                
                                # 진행률 업데이트
                                progress_bar.progress((idx + 1) / len(selected_q_objects))
                        
                        st.success(f"✅ {len(st.session_state.question_results)}개 질문 분석 완료!")
                        st.divider()
                        
                        # 결과 표시
                        st.subheader("📊 분석 결과")
                        
                        for q_id, result in st.session_state.question_results.items():
                            with st.expander(f"{result['category']} • {result['question']}", expanded=False):
                                st.markdown(result["answer"])
                        
                        # 전체 결과 다운로드
                        all_results = "\n\n".join([
                            f"{'='*80}\n"
                            f"{result['category']} • {result['question']}\n"
                            f"{'='*80}\n\n"
                            f"{result['answer']}"
                            for result in st.session_state.question_results.values()
                        ])
                        
                        st.download_button(
                            label="📥 모든 분석 결과 다운로드",
                            data=all_results,
                            file_name=f"recommended_questions_analysis_{st.session_state.selected_corp_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
                            mime="text/plain"
                        )
                    
                    except Exception as e:
                        st.error(f"❌ 질문 분석 실패: {str(e)}")
            else:
                st.info("💡 위에서 분석할 질문을 선택해주세요.")

# =====================
# TAB 6: Gemini 분석
# =====================
with tab6:
    st.subheader("🤖 Gemini AI 종합 분석")
    
    if st.button("✨ Gemini 분석 시작", key="gemini_button"):
        # 데이터 확인
        if st.session_state.krx_df is None and st.session_state.krx_data is None:
            st.warning("⚠️ KRX 주가 데이터를 먼저 조회하세요.")
        elif st.session_state.financial_data is None:
            st.warning("⚠️ DART 재무제표를 먼저 조회하세요.")
        else:
            try:
                with st.spinner("Gemini AI가 분석 중입니다..."):
                    # KRX 데이터 준비
                    if st.session_state.krx_df is not None:
                        krx_text = st.session_state.krx_df.tail(10).to_string()
                    elif st.session_state.krx_data is not None:
                        krx_df_temp = pd.DataFrame(st.session_state.krx_data.get("data", []))
                        krx_text = krx_df_temp.tail(10).to_string()
                    else:
                        krx_text = "주가 데이터 없음"
                    
                    financial_text = json.dumps(
                        st.session_state.financial_data[:15] if isinstance(st.session_state.financial_data, list) else [st.session_state.financial_data],
                        ensure_ascii=False,
                        indent=2,
                        default=str
                    )
                    
                    stock_summary_text = json.dumps(
                        st.session_state.stock_summary if st.session_state.stock_summary else {},
                        ensure_ascii=False,
                        indent=2,
                        default=str
                    )
                    
                    debt_summary_text = json.dumps(
                        st.session_state.debt_summary if st.session_state.debt_summary else {},
                        ensure_ascii=False,
                        indent=2,
                        default=str
                    )
                    
                    # 프롬프트 구성
                    prompt = f"""너는 전문적인 금융 애널리스트다. 아래의 실제 데이터만을 기반으로 상세한 재무 분석 리포트를 작성해줘.

[KRX 최근 주가 데이터]
{krx_text}

[DART 재무제표 데이터]
{financial_text}

[주식 정보 요약]
{stock_summary_text}

[부채 정보 요약]
{debt_summary_text}

중요 지시사항:
⚠️ 반드시 아래 규칙을 따르세요:
1. 위의 제공된 실제 데이터에만 기반하여 분석하세요
2. 데이터가 없는 부분은 "【데이터 부족】 해당 정보가 없어 분석할 수 없습니다"라고 명확히 표시하세요
3. 가정이나 추측은 절대 포함하지 마세요
4. 실제 수치, 지표, 정보가 있을 때만 답변하세요
5. 가상의 그래프, 시뮬레이션, 예상 시나리오를 포함하지 마세요
6. 데이터 범위 내에서만 분석하세요

다음 항목을 포함하여 분석 리포트를 작성해줘:

1. 📊 **최근 재무 상태**
   - 주요 재무지표 분석 (실제 데이터만)
   - 전기 대비 변화 추세 (데이터 있을 경우만)
   - 데이터 부족 시 명시

2. 💰 **수익성 평가**
   - 매출액, 영업이익, 순이익 분석 (실제 데이터만)
   - 이윤율 추세 분석 (데이터 있을 경우만)
   - 데이터 부족 시 명시

3. 🏦 **재무 안정성**
   - 부채비율, 유동성 지표 (실제 데이터만)
   - 자산 건전성 (데이터 있을 경우만)
   - 데이터 부족 시 명시

4. ⚠️ **투자 위험 요소**
   - 실제 데이터에서 확인되는 위험 요소
   - 객관적 근거만 제시
   - 추측 금지

5. 📈 **결론**
   - 분석된 실제 데이터 기반의 평가
   - 데이터 한계 명시
   - 향후 전망은 데이터 부족 시 분석 불가 표기

실제 데이터만을 기반으로 객관적이고 정직한 분석을 제공해줘. 데이터가 불충분하면 그 사실을 명확히 해줘."""
                    
                    # Gemini API 호출
                    response = client.models.generate_content(
                        model="gemini-2.5-flash",
                        contents=prompt
                    )
                    
                    st.session_state.gemini_result = response.text
                    
                    st.success("✅ 분석 완료!")
                    st.markdown(response.text)
                    
                    # 다운로드 버튼
                    st.download_button(
                        label="📥 분석 결과 텍스트 다운로드",
                        data=response.text,
                        file_name=f"analysis_{st.session_state.selected_corp_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
                        mime="text/plain"
                    )
            
            except Exception as e:
                st.error(f"❌ Gemini 분석 실패: {str(e)}")

