import sqlite3  # 파이썬에 포함된 SQLite 연결 기능을 씁니다.
import sys  # 실행 중인 파이썬 버전을 확인합니다.
from contextlib import closing  # 작업이 끝나면 연결을 닫습니다.
from pathlib import Path  # 운영체제마다 다른 파일 경로를 처리합니다.

import sqlite_vec  # 벡터 검색을 SQLite에 추가하는 확장입니다.

ROOT = Path(__file__).resolve().parents[2]  # 이 파일에서 세 단계 올라가 저장소 루트를 찾습니다.
LOCAL = ROOT / ".local"  # 모델과 검색 DB를 Git에서 제외한 폴더에 보관합니다.
DB = LOCAL / "search.sqlite3"  # 4단계가 만들고 5~6단계가 읽을 파일입니다.


def connect(path):  # 메모리 DB와 디스크 DB 모두 같은 방법으로 확장을 엽니다.
    db = sqlite3.connect(path)  # 지정한 SQLite 데이터베이스에 연결합니다.
    try:  # 확장 로드에 실패하면 열린 연결을 정리합니다.
        db.enable_load_extension(True)  # 설치한 확장을 불러오는 동안만 로드를 허용합니다.
        sqlite_vec.load(db)  # 이 연결에 vec0과 벡터 함수를 등록합니다.
        db.enable_load_extension(False)  # 추가 확장 로딩을 다시 차단합니다.
    except (AttributeError, sqlite3.Error) as error:  # 확장 기능이 없는 Python도 구별합니다.
        db.close()  # 실패한 연결을 해제합니다.
        raise RuntimeError("sqlite-vec 로딩 실패. README의 환경 점검을 확인하세요.") from error  # 원인도 남깁니다.
    return db  # 호출한 코드가 이 연결을 사용하고 닫습니다.


def check():  # 실제 파일에 쓰지 않고 필요한 기능을 확인합니다.
    print("Python", sys.version.split()[0], "SQLite", sqlite3.sqlite_version)  # 두 버전을 출력합니다.
    with closing(connect(":memory:")) as db:  # 검사에만 사용할 임시 DB를 엽니다.
        db.execute("CREATE VIRTUAL TABLE test_fts USING fts5(body)")  # FTS5가 포함됐는지 검사합니다.
        db.execute("CREATE VIRTUAL TABLE test_vec USING vec0(v float[384])")  # E5 차원의 벡터 표를 시험합니다.
        print("FTS5 OK / sqlite-vec", db.execute("SELECT vec_version()").fetchone()[0])  # 버전을 보여 줍니다.


if __name__ == "__main__":  # 모듈로 가져올 때는 검사를 자동 실행하지 않습니다.
    check()  # 1단계 명령으로 실행했을 때만 검사합니다.
