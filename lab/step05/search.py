import re  # 질문에서 검색할 단어와 하이픈이 있는 코드를 찾습니다.
import sys  # 명령줄에서 질문을 읽습니다.
from contextlib import closing  # 조회가 끝나면 파일 연결을 닫습니다.

from lab.step01.check import DB, connect  # 앞 단계에서 만든 DB를 엽니다.
from lab.step02.model import encode, load_model  # 의미 검색에서만 모델을 사용합니다.


def open_index():  # 빈 파일을 자동 생성해서 혼란이 생기는 일을 막습니다.
    if not DB.is_file():  # 디스크에 검색 파일이 있는지 검사합니다.
        raise SystemExit("먼저 python -m lab.step04.index 를 실행하세요.")  # 바로 실행할 명령을 알려 줍니다.
    return connect(DB)  # sqlite-vec이 등록된 연결을 돌려줍니다.


def semantic(db, model, question):  # 요약과 질문이 의미상 얼마나 가까운지 계산합니다.
    blob = encode(model, question, "query")  # 질문에만 query 접두사를 붙입니다.
    sql = "SELECT rowid, distance FROM vectors WHERE v MATCH ? AND k = 3 ORDER BY distance"  # 가까운 3건입니다.
    return db.execute(sql, (blob,)).fetchall()  # 문서 ID와 코사인 거리를 받습니다.


def keyword(db, question):  # 모델 없이 본문에서 단어와 식별자를 찾습니다.
    terms = re.findall(r"[^\W_]+(?:[-_][^\W_]+)*", question)  # SHIP-2048을 하나의 검색 구문으로 묶습니다.
    if not terms:  # 구두점뿐인 입력은 MATCH에 넘기지 않습니다.
        return []  # 키워드 결과가 없다고 표시합니다.
    match = " OR ".join(f'"{word}"' for word in dict.fromkeys(terms))  # 연산자도 따옴표 안에서 단어로 취급합니다.
    sql = (  # 검색어가 있는 본문 위치를 함께 보여 줍니다.
        "SELECT rowid, bm25(fulltext), snippet(fulltext, 0, '[', ']', '…', 18) "  # 일치한 부분을 표시합니다.
        "FROM fulltext WHERE fulltext MATCH ? ORDER BY bm25(fulltext), rowid LIMIT 2"  # 작은 BM25 값부터 2건입니다.
    )  # 두 문자열을 하나의 SQL 문장으로 연결합니다.
    return db.execute(sql, (match,)).fetchall()  # 값은 바인딩해서 SQL과 분리합니다.


def detail(db, doc_id):  # 두 검색 방식이 공유하는 ID로 원문을 찾습니다.
    sql = "SELECT path, summary, body FROM docs JOIN fulltext ON docs.id = fulltext.rowid WHERE docs.id = ?"  # 원문을 연결합니다.
    return db.execute(sql, (doc_id,)).fetchone()  # 출처와 요약과 전체 본문을 돌려줍니다.


if __name__ == "__main__":  # 두 검색 결과를 합치기 전에 따로 살펴봅니다.
    only_fts = sys.argv[1:2] == ["--fts"]  # 이 옵션으로 모델을 로드하지 않을 수 있습니다.
    args = sys.argv[2:] if only_fts else sys.argv[1:]  # 옵션을 빼고 질문만 남깁니다.
    question = " ".join(args).strip() or "SHIP-2048"  # 질문이 없으면 본문 전용 코드로 실험합니다.
    with closing(open_index()) as db:  # 디스크에 저장한 DB를 다시 엽니다.
        print("본문 검색 |", question)  # 키워드 검색 결과를 먼저 출력합니다.
        hits = keyword(db, question)  # BM25 기준으로 정렬된 결과를 얻습니다.
        if not hits:  # 자연어는 정확히 일치하는 단어가 없을 수도 있습니다.
            print("일치한 본문 없음")  # 빈 결과와 오류를 구분합니다.
        for doc_id, score, snippet in hits:  # 각 문서의 키워드 점수와 본문 일부를 봅니다.
            print(detail(db, doc_id)[0], "BM25", score, snippet)  # 출처와 일치 구간을 출력합니다.
        if not only_fts:  # 의미 검색이 필요할 때만 가중치를 읽습니다.
            print("요약 검색 |", question)  # 두 점수의 종류를 구분합니다.
            for doc_id, distance in semantic(db, load_model(), question):  # 상위 세 문서를 조회합니다.
                print(detail(db, doc_id)[0], f"코사인 거리 {distance:.4f}")  # 0에 가까울수록 유사합니다.
