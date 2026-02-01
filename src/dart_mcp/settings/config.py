import os
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict
from dart_mcp.db.sqlite import SQLiteDB

class _Settings(BaseSettings):
    BASE_URL: str = "https://opendart.fss.or.kr/api"
    DART_API_KEY: str
    DB_PATH: str = ""  # 동적으로 설정
    COMPANY_LIST_TABLE: str = "dart_corp_list"

    model_config = SettingsConfigDict(
        env_file_encoding="utf-8",
        extra="ignore",
    )
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # DB_PATH가 설정되지 않으면 동적으로 설정
        if not self.DB_PATH:
            # 프로젝트 루트 기준으로 sqlite 디렉토리 생성
            db_dir = Path(__file__).parent.parent.parent.parent / "sqlite"
            db_dir.mkdir(exist_ok=True)
            self.DB_PATH = str(db_dir / "dart.db")


Settings = _Settings()
DB_INSTANCE = SQLiteDB(db_path=Settings.DB_PATH)
