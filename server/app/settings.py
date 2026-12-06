"""서버 설정: server/config/*.json + 환경변수(.env). 키 값은 출력하지 않는다."""
import json
import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

SERVER_DIR = Path(__file__).resolve().parent.parent
ROOT = SERVER_DIR.parent
CONFIG_DIR = SERVER_DIR / "config"
DATA_DIR = Path(os.environ.get("APP_DATA_DIR", SERVER_DIR / "data"))
STATE_DIR = Path(os.environ.get("APP_STATE_DIR", SERVER_DIR / "state"))

load_dotenv(ROOT / ".env")


def _load(name: str) -> dict:
    with open(CONFIG_DIR / name, encoding="utf-8") as f:
        return {k: v for k, v in json.load(f).items() if not k.startswith("_")}


@dataclass
class Settings:
    mode: str = field(default_factory=lambda: os.environ.get("APP_DATA_MODE", "demo").strip().lower())
    rules: dict = field(default_factory=lambda: _load("rules.json"))
    travel: dict = field(default_factory=lambda: _load("travel.json"))
    demo: dict = field(default_factory=lambda: _load("demo.json"))
    schedule: dict = field(default_factory=lambda: _load("schedule.json"))
    # 키는 이름만 다루고 값은 어디에도 출력하지 않는다
    airkorea_key: str = field(default_factory=lambda: os.environ.get("AIRKOREA_API_KEY", ""), repr=False)
    kma_key: str = field(default_factory=lambda: os.environ.get("KMA_DATA_GO_KR_API_KEY", "")
                      or os.environ.get("AIRKOREA_API_KEY", ""), repr=False)
    kakao_rest_key: str = field(default_factory=lambda: os.environ.get("KAKAO_REST_API_KEY", ""), repr=False)
    send_remote_push: bool = field(default_factory=lambda: os.environ.get("APP_SEND_PUSH", "1") == "1")

    @property
    def is_demo(self) -> bool:
        return self.mode != "live"


settings = Settings()
