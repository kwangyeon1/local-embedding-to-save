from contextlib import closing  # 데이터베이스 연결을 확실히 닫습니다.
from pathlib import Path  # 임시 폴더 안에 파일 경로를 만듭니다.
from tempfile import TemporaryDirectory  # 성공한 색인만 실제 DB로 옮깁니다.

from lab.step01.check import DB, connect  # 검색 DB 경로와 sqlite-vec 연결 함수를 가져옵니다.
from lab.step02.model import encode, load_model, memory  # CPU 임베딩과 RAM 측정 기능을 씁니다.
from lab.step03.documents import passage, read_docs  # 검증한 문서와 요약 입력을 가져옵니다.


def build(docs, model, target=DB):  # 예시와 개인 문서 모두 같은 함수로 색인합니다.
    target.parent.mkdir(parents=True, exist_ok=True)  # DB를 둘 폴더가 없으면 만듭니다.
    with TemporaryDirectory(dir=target.parent) as folder:  # 실패해도 이전 DB는 유지합니다.
        temp = Path(folder) / "new.sqlite3"  # 새 색인을 별도 파일에서 완성합니다.
        with closing(connect(temp)) as db, db:  # 정상 종료하면 커밋하고 연결을 닫습니다.
            db.execute("CREATE TABLE docs(id INTEGER PRIMARY KEY, path TEXT UNIQUE, summary TEXT)")  # 출처를 저장합니다.
            db.execute("CREATE VIRTUAL TABLE vectors USING vec0(v float[384] distance_metric=cosine)")  # 요약 벡터용입니다.
            db.execute("CREATE VIRTUAL TABLE fulltext USING fts5(body, tokenize='unicode61')")  # 전체 본문을 색인합니다.
            for i, doc in enumerate(docs, 1):  # 한 문서에 공통 ID 하나를 줍니다.
                print(f"[{i}/{len(docs)}] {doc['path']}")  # 진행 상황과 오류가 난 문서를 파악합니다.
                blob = encode(model, passage(doc), "passage")  # 본문을 제외한 짧은 내용만 벡터로 만듭니다.
                db.execute("INSERT INTO docs VALUES (?, ?, ?)", (i, doc["path"], doc["summary"]))  # 원문 위치를 남깁니다.
                db.execute("INSERT INTO vectors(rowid, v) VALUES (?, ?)", (i, blob))  # 같은 ID로 벡터를 넣습니다.
                db.execute("INSERT INTO fulltext(rowid, body) VALUES (?, ?)", (i, doc["body"]))  # 본문 전체를 넣습니다.
        temp.replace(target)  # DB를 닫은 뒤 이전 색인을 새 파일로 교체합니다.


if __name__ == "__main__":  # 4단계만 독립적으로 실행할 수 있게 합니다.
    docs = read_docs()  # 가중치를 읽기 전에 입력 형식부터 검사합니다.
    model = load_model()  # 문서 수와 무관하게 한 번만 로드합니다.
    build(docs, model)  # 두 종류의 색인을 한 파일에 저장합니다.
    print(f"{len(docs)}건 저장 완료 → {DB}")  # 검색에 사용할 파일을 보여 줍니다.
    memory("색인 완료 후")  # 문서를 모두 처리한 시점의 RSS를 봅니다.
