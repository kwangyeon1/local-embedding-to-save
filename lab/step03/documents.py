import json  # 예시 문서를 JSON에서 파이썬 객체로 읽습니다.

from lab.step01.check import LOCAL, ROOT  # 저장소와 개인 폴더의 위치를 가져옵니다.

SAMPLE = ROOT / "examples" / "documents.json"  # 처음에는 공개 예시 5건을 씁니다.
PERSONAL = LOCAL / "documents.json"  # 개인 문서를 이곳에 두면 예시 대신 사용합니다.


def read_docs(source=None):  # 테스트에서는 임의의 입력 파일을 지정할 수도 있습니다.
    source = source or (PERSONAL if PERSONAL.exists() else SAMPLE)  # 사용할 문서 목록을 고릅니다.
    docs = json.loads(source.read_text(encoding="utf-8-sig"))  # Windows의 UTF-8 BOM도 허용합니다.
    if not isinstance(docs, list) or not docs:  # 빈 목록으로 기존 DB가 교체되는 일을 막습니다.
        raise ValueError("문서 하나 이상을 JSON 배열에 넣으세요.")  # 잘못된 입력을 알려 줍니다.
    for i, doc in enumerate(docs, 1):  # 오류가 난 문서의 위치를 1부터 셉니다.
        if not isinstance(doc, dict):  # 문서마다 필드가 있는지 확인합니다.
            raise ValueError(f"{i}번째 문서는 객체여야 합니다.")  # 객체 형식을 요청합니다.
        for key in ("path", "summary", "body"):  # 경로와 요약과 본문은 필수입니다.
            if not isinstance(doc.get(key), str) or not doc[key].strip():  # 비어 있는 문자열을 거릅니다.
                raise ValueError(f"{i}번째 문서의 {key} 내용을 확인하세요.")  # 빠진 필드를 지목합니다.
        for key in ("aliases", "keywords"):  # 별칭과 키워드는 빈 배열도 가능합니다.
            values = doc.get(key)  # 두 필드를 한 번에 하나씩 검사합니다.
            if not isinstance(values, list) or not all(isinstance(x, str) for x in values):  # 형식을 검증합니다.
                raise ValueError(f"{i}번째 문서의 {key}에는 문자열 배열을 넣으세요.")  # 올바른 형식을 안내합니다.
    return docs  # 검증한 목록을 색인 단계에 넘깁니다.


def passage(doc):  # 모델이 읽을 짧은 문장을 구성합니다.
    aliases = ", ".join(doc["aliases"])  # 별칭 배열을 한 줄로 만듭니다.
    keywords = ", ".join(doc["keywords"])  # 키워드도 쉼표로 구분합니다.
    return f"{doc['summary']}\n별칭: {aliases}\n키워드: {keywords}"  # 본문은 의도적으로 제외합니다.


if __name__ == "__main__":  # 파일 형식을 눈으로 확인하는 단계입니다.
    for doc in read_docs():  # 모든 주제를 차례로 출력합니다.
        print("\n문서", doc["path"])  # 문서 식별자를 먼저 보여 줍니다.
        print("E5 입력 → passage:", passage(doc))  # 벡터로 변환할 부분을 표시합니다.
        print("FTS5 입력 →", doc["body"])  # 전체 본문은 키워드 검색에 사용합니다.
