import sys  # 명령행 질문과 대화형 실행을 구분합니다.
from contextlib import closing  # 검색 세션 종료 시 DB 파일을 닫습니다.

from lab.step02.model import load_model, memory  # 같은 모델을 재사용하고 RSS를 확인합니다.
from lab.step05.search import detail, keyword, open_index, semantic  # 5단계 검색 함수를 조합합니다.


def merge(vectors, words):  # 서로 다른 단위의 점수를 더하지 않고 순위를 사용합니다.
    hits = {}  # 파이썬 딕셔너리는 최초 삽입 순서를 유지합니다.
    for rank, (key, distance) in enumerate(vectors, 1):  # 가까운 순서대로 의미 검색 결과를 넣습니다.
        hits[key] = {"vec_rank": rank, "distance": distance}  # 문서 ID를 중복 제거 기준으로 씁니다.
    for rank, (key, score, snippet) in enumerate(words, 1):  # 본문 상위 두 건을 이어서 확인합니다.
        hit = hits.setdefault(key, {})  # 이미 있는 문서는 원래 위치를 유지합니다.
        hit.update(fts_rank=rank, bm25=score, snippet=snippet)  # 두 검색에 모두 걸리면 양쪽 정보를 남깁니다.
    return hits  # 최대 다섯 건을 의미 검색 우선순위로 돌려줍니다.


def search(db, model, question):  # 질문 하나를 두 채널로 검색합니다.
    if not question.strip():  # 공백만 들어오면 임베딩을 만들지 않습니다.
        return []  # 빈 목록으로 처리합니다.
    vectors = semantic(db, model, question)  # 요약에서 의미가 가까운 세 건을 가져옵니다.
    words = keyword(db, question)  # 본문에서 키워드가 일치한 두 건까지 가져옵니다.
    results = []  # 화면이나 후속 프로그램에 전달할 목록입니다.
    for key, hit in merge(vectors, words).items():  # 합친 순서대로 각 문서를 한 번만 조회합니다.
        path, summary, body = detail(db, key)  # 출처와 요약과 본문을 함께 읽습니다.
        hit.setdefault("snippet", body[:120])  # 키워드 일치 구간이 없으면 본문 앞부분을 씁니다.
        results.append(dict(path=path, summary=summary, **hit))  # 순위와 근거를 함께 저장합니다.
    return results  # 생성 모델에 넘길 수도 있는 검색 결과입니다.


def display(db, model, question):  # 한 질문의 결과를 사람이 읽기 좋게 출력합니다.
    for i, hit in enumerate(search(db, model, question), 1):  # 최종 순위를 1부터 셉니다.
        vec = hit.get("vec_rank", "-")  # 의미 검색에 없으면 대시로 표시합니다.
        fts = hit.get("fts_rank", "-")  # 본문 검색에 없을 때도 구분합니다.
        print(f"\n{i}. {hit['path']} | 의미 {vec} / 본문 {fts}")  # 각 채널의 순위를 함께 보여 줍니다.
        print("요약", hit["summary"])  # 검색된 문서가 어떤 주제인지 알려 줍니다.
        print("근거", hit["snippet"])  # 실제 본문에서 가져온 내용을 보여 줍니다.
    memory("검색 후")  # 반복 질문 후의 메모리도 비교합니다.


def main():  # 모델을 프로세스당 한 번만 로드하는 진입점입니다.
    with closing(open_index()) as db:  # 여러 질문에서 같은 DB 연결을 씁니다.
        model = load_model()  # 반복문에 들어가기 전에 가중치를 준비합니다.
        if len(sys.argv) > 1:  # 명령행에 질문을 넣으면 한 번만 검색합니다.
            display(db, model, " ".join(sys.argv[1:]))  # 띄어쓰기가 있는 질문을 복원합니다.
            return  # 검색 후 프로세스를 종료합니다.
        while True:  # 질문을 계속 입력할 수 있게 합니다.
            try:  # 터미널 입력 종료도 처리합니다.
                question = input("\n질문 (종료는 Enter) > ").strip()  # 양 끝의 공백을 없앱니다.
                if not question:  # 내용 없이 엔터만 누르면 끝냅니다.
                    break  # 반복문을 나가 연결을 정리합니다.
                display(db, model, question)  # 한 번 불러온 모델로 질문만 임베딩합니다.
            except ValueError as error:  # 입력이 너무 길면 다시 물어볼 수 있게 합니다.
                print(error)  # 길이 제한을 사용자에게 알려 줍니다.
            except (EOFError, KeyboardInterrupt):  # 입력 스트림이 끝나거나 Ctrl+C를 누른 경우입니다.
                break  # 진행 중인 세션을 종료합니다.


if __name__ == "__main__":  # 테스트에서 가져올 때는 입력 대기를 시작하지 않습니다.
    main()  # 6단계 검색을 실행합니다.
