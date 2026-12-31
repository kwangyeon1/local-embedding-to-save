import sqlite3  # 중복 경로로 발생한 무결성 오류를 검사합니다.
import unittest  # 파이썬 표준 테스트 도구입니다.
from contextlib import closing  # 임시 DB 연결을 누수 없이 정리합니다.
from pathlib import Path  # 테스트 DB 경로를 만듭니다.
from tempfile import TemporaryDirectory  # 실습용 DB를 건드리지 않습니다.

from lab.step01.check import connect  # 테스트에서도 실제 sqlite-vec을 엽니다.
from lab.step02.model import encode, load_model  # 내려받은 E5 모델을 직접 사용합니다.
from lab.step03.documents import SAMPLE, passage, read_docs  # 개인 문서가 있어도 공개 예시를 고릅니다.
from lab.step04.index import build  # 실습과 동일하게 색인을 만듭니다.
from lab.step05.search import keyword  # 본문 검색 채널을 따로 확인합니다.
from lab.step06.hybrid import merge, search  # 합치기와 실제 검색을 검사합니다.


class LabTest(unittest.TestCase):  # 아래 검사를 한 번에 실행할 수 있게 묶습니다.
    @classmethod  # 모델은 전체 테스트에서 한 번만 로드합니다.
    def setUpClass(cls):  # 테스트 공통 준비 단계입니다.
        folder = TemporaryDirectory()  # 테스트 후 제거할 폴더입니다.
        cls.addClassCleanup(folder.cleanup)  # 오류가 나도 임시 폴더를 정리합니다.
        cls.path = Path(folder.name) / "test.sqlite3"  # 전용 DB 경로를 정합니다.
        cls.docs = read_docs(SAMPLE)  # 고정 예시 5건을 읽습니다.
        cls.model = load_model()  # 오프라인 CPU 모델을 엽니다.
        build(cls.docs, cls.model, cls.path)  # 실제 384차원 벡터를 저장합니다.

    def test_cpu(self):  # 모델이 CPU에 있는지 확인합니다.
        self.assertEqual(self.model.device.type, "cpu")  # GPU를 사용하면 실패합니다.
        self.assertEqual(len(encode(self.model, "조회", "query")), 1536)  # 384개 float32의 바이트 수입니다.

    def test_meaning(self):  # 표현이 다른 자연어 질문을 검증합니다.
        with closing(connect(self.path)) as db:  # 저장 후 다시 열어 영속성도 검사합니다.
            results = search(db, self.model, "이사했는데 택배 받을 곳을 바꾸고 싶어요")  # 본문 일치 없이 검색합니다.
            self.assertEqual(results[0]["path"], "delivery/address.md")  # 올바른 문서가 첫 번째여야 합니다.
            self.assertNotIn("fts_rank", results[0])  # 본문 일치가 아닌 벡터 검색으로 찾았습니다.

    def test_code(self):  # 본문에만 있는 식별자를 검색합니다.
        self.assertNotIn("SHIP-2048", passage(self.docs[0]))  # 요약에 답이 섞이지 않았는지 확인합니다.
        with closing(connect(self.path)) as db:  # 두 종류의 검색을 실행합니다.
            hits = search(db, self.model, "SHIP-2048")  # 대시를 포함한 식별자를 묻습니다.
            matches = [hit for hit in hits if hit["path"] == "delivery/delay.md"]  # 해당 문서만 모읍니다.
            self.assertEqual(len(matches), 1)  # 중복 문서가 남으면 실패합니다.
            self.assertEqual(matches[0]["fts_rank"], 1)  # 본문 검색에서는 1위여야 합니다.
            self.assertIn("[SHIP-2048]", matches[0]["snippet"])  # 일치한 본문 위치를 표시해야 합니다.

    def test_merge(self):  # 순위 결합 자체도 독립적으로 확인합니다.
        hits = merge([(3, 0.1), (1, 0.2), (4, 0.3)], [(4, -2, "A"), (2, -1, "B")])  # 겹치는 문서와 새 문서를 만듭니다.
        self.assertEqual(list(hits), [3, 1, 4, 2])  # 벡터 순서를 보존하고 새 본문 결과를 추가합니다.
        self.assertEqual((hits[4]["vec_rank"], hits[4]["fts_rank"]), (3, 1))  # 원래 두 순위가 남습니다.

    def test_special_input(self):  # 공백과 FTS 연산 기호를 처리합니다.
        with closing(connect(self.path)) as db:  # 실습과 같은 확장 연결을 사용합니다.
            self.assertEqual(keyword(db, '"* () :'), [])  # 구두점뿐이라면 빈 목록입니다.
            self.assertEqual(keyword(db, "AND OR NOT"), [])  # 예약어도 일반 단어처럼 처리합니다.
            self.assertEqual(search(db, self.model, "  "), [])  # 빈 질문은 벡터화하지 않습니다.

    def test_limit(self):  # 장문 입력이 조용히 잘리지 않게 합니다.
        with self.assertRaises(ValueError):  # 길이 초과 오류가 필요합니다.
            encode(self.model, "배송 " * 600, "passage")  # 512토큰을 넘기는 요약을 넣습니다.

    def test_rebuild(self):  # 재실행과 잘못된 입력을 모두 검사합니다.
        with TemporaryDirectory() as folder:  # 기존 테스트 자료를 보존합니다.
            path = Path(folder) / "redo.sqlite3"  # 새 DB 파일을 준비합니다.
            build(self.docs[:2], self.model, path)  # 두 건으로 시작합니다.
            build(self.docs[:1], self.model, path)  # 한 건만 남기고 다시 색인합니다.
            with self.assertRaises(sqlite3.IntegrityError):  # 중복 경로가 있으면 실패해야 합니다.
                build([self.docs[1]] * 2, self.model, path)  # 다른 문서의 경로를 반복합니다.
            with closing(connect(path)) as db:  # 직전 성공본이 보존됐는지 확인합니다.
                for table in ("docs", "vectors", "fulltext"):  # 세 표의 행 수가 같아야 합니다.
                    self.assertEqual(db.execute(f"SELECT count(*) FROM {table}").fetchone()[0], 1)  # 한 건만 남습니다.
                self.assertTrue(keyword(db, "SHIP-2048"))  # 사라지면 안 되는 문서입니다.
                self.assertFalse(keyword(db, "ADDR-108"))  # 삭제한 문서는 남지 않아야 합니다.
