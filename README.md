# GPU 없이 내 PC에서 한국어 문서 검색하기

**목표**는 “이사했는데 택배 받을 곳을 바꾸고 싶어요”로 배송지 변경 문서를 찾고, `SHIP-2048`로 본문의 오류 처리 절차를 찾는 것입니다. 같은 문서를 서로 다른 두 방법으로 검색하고 결과를 합칩니다. Python 코드의 모든 내용 있는 줄에 한국어 주석을 달았습니다.

[컬리 김태훈 개발자의 글](https://helloworld.kurly.com/blog/2026-delivery-domain-rag) 중 **3단계**를 바탕으로 만든 독립 실습입니다. 원문은 로컬 실행을 명시하고, CPU/GPU 선택과 가중치 로딩 코드는 공개하지 않았습니다. 여기서는 CPU 전용 PyTorch와 Sentence Transformers의 `device="cpu"`를 사용합니다.

- **의미 검색**은 요약·별칭·키워드를 E5로 임베딩하고 sqlite-vec에서 가까운 3건을 찾습니다.
- **본문 검색**은 본문 전체를 SQLite FTS5에 넣고 BM25로 최대 2건을 찾습니다.
- **결합**은 의미 검색 순서를 유지합니다. 양쪽에 있는 문서는 한 번만 보여 주고 본문에만 있는 문서는 뒤에 붙입니다.
- **실습 범위**는 RAG에서 답변 근거를 찾는 부분입니다. 컬리에서는 LLM이 만든 요약을 사람이 검토했습니다. 여기서는 직접 작성한 가상 문서와 요약을 씁니다. 생성 LLM, 유료 API 키, 별도 DB 서버는 필요 없습니다.

## 0. 설치하고 처음 실행하기

Python **3.12 64비트**와 Git을 준비하세요. 아래 설치 명령은 Windows x64와 Linux x86-64용입니다. 처음에는 패키지와 모델 다운로드에 인터넷이 필요합니다. 실습은 저장소 최상위 폴더에서 실행합니다.

### Windows PowerShell

**Microsoft Visual C++ Redistributable v14 (x64)**

이 실습의 `torch==2.8.0+cpu` Windows x64 패키지는 [Visual C++ 런타임 DLL을 사용합니다](https://github.com/pytorch/pytorch/blob/v2.8.0/torch/__init__.py#L234-L248). [Microsoft의 최소 호환 조건](https://learn.microsoft.com/ko-kr/cpp/windows/latest-supported-vc-redist)은 프로그램을 빌드한 MSVC 도구와 같거나 더 최신인 런타임입니다. [PyTorch 2.8.0 빌드 설정](https://github.com/pytorch/pytorch/blob/v2.8.0/.ci/pytorch/windows/internal/vs2022_install.ps1)은 `VC.Redist.14.Latest`를 지정하며, 이 CPU 패키지의 정확한 최소 빌드 번호는 확인되지 않았습니다. 이 실습에서는 **최신 v14 x64**를 권장합니다.

**1. 설치 여부와 업데이트 확인**

```powershell
winget list --id "Microsoft.VCRedist.2015+.x64" --exact --source winget  # 설치된 버전과 업데이트 가능 여부를 확인합니다.
```

- **설치된 버전만 표시**되면 아래 설치 과정을 건너뛰고 가상환경을 만드세요.
- **업데이트 가능한 버전도 표시**되면 아래 업데이트 명령을 사용하세요.
- **일치하는 패키지가 없으면** Windows 키 + R → `appwiz.cpl` → **프로그램 및 기능**에서 `Microsoft Visual C++`을 검색하세요. **Redistributable (x64)** 항목의 **버전**이 `14.`로 시작하는지 확인하세요. x86만 있으면 x64도 설치해야 합니다.

**2. 필요한 경우에만 설치 또는 업데이트**

**같은 항목에 `x64`와 버전 `14.x`가 모두 표시되는지** 확인하세요. 예를 들어 `appwiz.cpl`에서 다음과 같이 보이면 기존 항목은 그대로 두고 **`winget install`**로 v14 x64를 추가하세요.

| 프로그램 및 기능에 표시된 항목 | 실행할 명령 |
|---|---|
| Visual C++ 2015 **x86** (14.0.23026.0)만 있음 | `winget install` |
| **x64**가 있지만 2010 (10.x), 2012 (11.x) 등 구버전만 있음 | `winget install` |
| 2015 **x86** (14.x)과 2012 **x64** (11.x)가 함께 있고 **x64 14.x**는 없음 | `winget install` |

위 세 경우 모두 아래 명령을 한 번만 실행하세요.

```powershell
winget install --id "Microsoft.VCRedist.2015+.x64" --exact --source winget  # x64 런타임을 설치합니다.
```

업데이트가 표시된 경우에는 다음 명령만 실행하세요.

```powershell
winget upgrade --id "Microsoft.VCRedist.2015+.x64" --exact --source winget  # 기존 x64 런타임을 업데이트합니다.
```

<details>
<summary>WinGet이 없거나 설치된 x64 런타임을 인식하지 못할 때</summary>

`appwiz.cpl`에서 위와 같이 확인하세요. 설치나 업데이트가 필요하면 아래 블록을 PowerShell에 한 번에 붙여 넣으세요. Microsoft 공식 설치 창이 열리면 **설치** 또는 **업데이트**를 선택하세요.

```powershell
& {  # 오류가 발생하면 설치 블록 전체를 중단합니다.
    $installer = Join-Path $env:TEMP "vc_redist.x64.exe"  # 임시 폴더에 설치 파일을 저장합니다.
    Invoke-WebRequest -UseBasicParsing -Uri "https://aka.ms/vc14/vc_redist.x64.exe" -OutFile $installer -ErrorAction Stop  # Microsoft에서 x64 설치 파일을 받습니다.
    $signature = Get-AuthenticodeSignature -FilePath $installer  # 다운로드한 파일의 디지털 서명을 읽습니다.
    if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch '(^|,\s*)CN=Microsoft Corporation(,|$)') { throw "Microsoft 서명을 확인할 수 없습니다." }  # 발행자가 확인되지 않으면 중단합니다.
    Start-Process -FilePath $installer -Wait  # 설치 창이 닫힐 때까지 기다립니다.
}  # 설치 블록을 마칩니다.
```

</details>

재부팅 요청이 나오면 재부팅하세요. 최신 버전에서도 Visual C++ 누락 경고가 계속되면 `appwiz.cpl`에서 해당 x64 항목을 선택해 **변경 → 복구**를 실행하세요.

가상환경의 python.exe를 직접 실행하므로 스크립트 실행 정책을 바꿀 필요가 없습니다. 이미 복제한 폴더를 열었다면 첫 두 줄은 건너뜁니다.

```powershell
git clone https://github.com/kwangyeon1/local-embedding-to-save.git  # 실습 저장소를 내려받습니다.
cd local-embedding-to-save  # README와 requirements.txt가 있는 폴더로 이동합니다.
py -3.12 -m venv .venv  # 이 프로젝트만 쓸 파이썬 환경을 만듭니다.
.\.venv\Scripts\python.exe -m pip install --upgrade pip  # 설치 도구를 갱신합니다.
.\.venv\Scripts\python.exe -m pip install torch==2.8.0+cpu --index-url https://download.pytorch.org/whl/cpu  # CPU 전용입니다.
.\.venv\Scripts\python.exe -m pip install -r requirements.txt  # 검색과 메모리 측정에 필요한 패키지를 받습니다.
```

아래 여섯 줄을 **한 줄씩** 실행하세요. 오류가 나면 그 단계에서 멈추고 하단의 해결 방법을 확인하세요.

```powershell
.\.venv\Scripts\python.exe -m lab.step01.check  # FTS5와 sqlite-vec이 열리는지 확인합니다.
.\.venv\Scripts\python.exe -m lab.step02.model  # 모델을 내려받고 CPU와 RAM을 확인합니다.
.\.venv\Scripts\python.exe -m lab.step03.documents  # 무엇을 벡터로 만들고 무엇을 본문으로 넣는지 봅니다.
.\.venv\Scripts\python.exe -m lab.step04.index  # 예시 5건의 벡터와 본문을 SQLite에 저장합니다.
.\.venv\Scripts\python.exe -m lab.step05.search "SHIP-2048"  # 두 검색 결과를 따로 봅니다.
.\.venv\Scripts\python.exe -m lab.step06.hybrid  # 한 번 로드한 모델로 여러 번 질문합니다.
```

### Linux Bash

```bash
git clone https://github.com/kwangyeon1/local-embedding-to-save.git  # 저장소를 내려받습니다.
cd local-embedding-to-save  # 실습 폴더로 이동합니다.
python3.12 -m venv .venv  # 별도 파이썬 환경을 만듭니다.
source .venv/bin/activate  # 아래 python 명령이 가상환경을 사용하게 합니다.
python -m pip install --upgrade pip  # 설치 도구를 갱신합니다.
python -m pip install torch==2.8.0+cpu --index-url https://download.pytorch.org/whl/cpu  # CPU 전용 PyTorch를 받습니다.
python -m pip install -r requirements.txt  # 나머지 라이브러리를 설치합니다.
python -m lab.step01.check  # SQLite 확장을 점검합니다.
python -m lab.step02.model  # 모델을 준비하고 메모리를 확인합니다.
python -m lab.step03.documents  # 두 채널의 입력을 비교합니다.
python -m lab.step04.index  # 문서를 색인합니다.
python -m lab.step05.search "SHIP-2048"  # 각 채널을 따로 조회합니다.
python -m lab.step06.hybrid  # 대화형 검색을 시작합니다.
```

**다음번에는 6단계만** 실행하세요. 원본 문서가 바뀌면 4단계부터 다시 실행합니다. Linux에서 터미널을 다시 열었다면 먼저 가상환경을 활성화하세요.

## 1. SQLite 기능 검사 · [check.py](lab/step01/check.py)

`FTS5 OK / sqlite-vec v0.1.6`이 표시되면 준비됐습니다. 이 단계는 메모리 안에 빈 임시 DB를 만들어 두 확장을 확인한 뒤 닫습니다. 실제 검색 파일은 4단계에서 만듭니다.

## 2. E5 가중치와 RAM 확인 · [model.py](lab/step02/model.py)

`intfloat/multilingual-e5-small`은 문장을 숫자 384개로 바꾸는 AI 모델입니다. 첫 실행에 Hugging Face에서 해당 버전의 파일을 `.local/<모델 버전>/`으로 받습니다. 이후 로더는 로컬 파일만 열고, 입력 문장은 PC의 CPU에서 계산합니다. 질문이나 문서를 외부 임베딩 API로 전송하는 코드는 없습니다.

| 어느 시점인가 | 이 실습의 실행 예시 | 해석 |
|---|---:|---|
| 라이브러리 로딩 후 | 449.8 MiB | Python, PyTorch 등까지 포함한 RSS |
| 파라미터 텐서 크기 | 448.8 MiB | 모델 파라미터의 개수 × 각 원소의 바이트 수 |
| 모델 로딩 후 | 831.7 MiB | 프로세스 전체 RSS |
| 첫 질문 처리 후 | 871.7 MiB | 384차원 벡터 하나를 만든 직후의 RSS |

Linux x86-64, Python 3.12, PyTorch 2.8 CPU, OMP 스레드 2개로 2단계를 실행한 한 번의 관측값입니다. RSS는 그 순간 물리 메모리에 상주하는 페이지를 셉니다. 파일 매핑이나 공유 페이지도 영향을 줍니다. **표를 합산하지 마세요.** 최고 사용량이나 최소 요구 RAM을 측정한 수치도 아닙니다. Windows와 입력 길이에 따라 달라집니다.

가중치 파일은 디스크에 남고 프로그램이 실행되는 동안 모델이 RAM을 사용합니다. 명령을 새로 실행할 때마다 새 프로세스가 모델을 다시 엽니다. 6단계 대화 중에는 한 번 로드한 모델을 계속 씁니다. 프로그램이 끝나면 프로세스 메모리는 해제되며 운영체제는 일부 파일을 캐시할 수 있습니다.

## 3. 한 문서를 두 가지 입력으로 나누기 · [documents.py](lab/step03/documents.py)

[예시 JSON](examples/documents.json)의 첫 항목을 확인하세요. `path`는 출처를 구별하는 고유 이름입니다. 실제로 읽는 원문은 같은 항목의 `body`입니다.

| 필드 | 사용처 |
|---|---|
| `summary`, `aliases`, `keywords` | 세 값을 합쳐 `passage: `를 붙이고 문서당 벡터 하나 생성 |
| `body` | 전체 문자열을 FTS5에 색인하고 본문 미리보기로 사용 |
| `path` | 검색 결과에 표시할 고유 출처 |

질문에는 `query: `를 붙입니다. 한국어도 이 접두사를 씁니다. E5 입력이 특수 토큰 포함 512토큰을 넘으면 코드가 알려 줍니다. 요약을 줄이거나 주제를 나누세요. 본문 전체를 E5에 넣지 않으므로 본문 끝의 코드도 FTS5에서 검색할 수 있습니다. 반대로 요약에서 빠진 주제는 의미 검색에서 놓칠 수 있습니다.

## 4. 벡터와 원문 저장 · [index.py](lab/step04/index.py)

완료 시 `5건 저장 완료`와 `.local/search.sqlite3` 경로가 보입니다. SQLite 파일 하나 안에서 같은 문서 ID로 세 표를 연결합니다.

| 표 | 첫 번째 문서에서 저장하는 내용 |
|---|---|
| `docs` | id 1, 출처 delivery/delay.md, 한 줄 요약 |
| `vectors` | rowid 1, 정규화된 float32 벡터 384개 원소, 1,536바이트 |
| `fulltext` | rowid 1, SHIP-2048을 포함하는 본문 전체와 FTS5 색인 |

매번 전체 목록으로 임시 DB를 만들고, 성공했을 때만 이전 파일을 교체합니다. 검색 창을 먼저 닫으세요. 특히 Windows에서는 사용 중인 파일 교체가 차단될 수 있습니다.

## 5. 두 검색 결과 비교 · [search.py](lab/step05/search.py)

아래 예시는 PowerShell 기준입니다. Linux에서는 가상환경에서 첫 실행 파일을 `python`으로 바꾸세요.

```powershell
.\.venv\Scripts\python.exe -m lab.step05.search --fts "SHIP-2048"  # 가중치를 읽지 않고 본문만 검색합니다.
.\.venv\Scripts\python.exe -m lab.step05.search "이사했는데 택배 받을 곳을 바꾸고 싶어요"  # 두 채널을 비교합니다.
```

첫 명령에서는 `[SHIP-2048]`처럼 일치한 부분이 표시됩니다. 둘째 명령에서는 일치한 본문이 없어도 의미 검색으로 배송지 변경 문서를 찾습니다. sqlite-vec 코사인 거리는 작을수록 가깝고, SQLite FTS5의 BM25 값도 작을수록 상위입니다. 단위가 달라 서로 더하지 않습니다.

FTS5 기본 `unicode61`은 한국어 형태소 분석을 하지 않습니다. 예를 들어 ‘주소’와 ‘주소를’이 다를 수 있습니다. 실습은 검색어를 따옴표로 감싸 OR로 연결합니다. `SHIP-2048`은 연속된 토큰 구문으로 찾으므로 `SHIP 2048`과도 일치할 수 있습니다. 식별자 문자열의 완전 일치가 필요하면 별도 필드에서 동등 비교를 추가하세요.

## 6. 한 번 로드하고 여러 번 질문하기 · [hybrid.py](lab/step06/hybrid.py)

6단계의 질문 입력창에 아래 문장을 한 번에 하나씩 입력합니다. 빈 줄에 Enter를 누르면 종료합니다.

| 입력 | 예시 데이터로 확인한 결과 |
|---|---|
| 이사했는데 택배 받을 곳을 바꾸고 싶어요 | delivery/address.md가 의미 1위, 본문 일치 없음 |
| 주문을 취소했는데 돈이 언제 들어와요? | billing/refund.md가 의미 1위 |
| SHIP-2048 | delivery/delay.md가 본문 1위, 의미 3위로 한 번만 표시 |

실행 환경과 문서 수정에 따라 순위는 달라질 수 있습니다. 예를 들어 세 번째 질의에서 실제로 출력된 항목은 다음과 같습니다.

```text
3. delivery/delay.md | 의미 3 / 본문 1
요약 새벽 배송이 늦어지면 도착 예정 시간을 확인하고 고객에게 지연 안내를 보낸다.
근거 …알림 발송에 실패하면 [SHIP-2048] 코드를 기록하고 고객센터에 전달한다.
```

**코드를 정확히 아는 경우 5단계의 `--fts`가 편리합니다.** 6단계는 컬리 글의 결합 순서를 따르므로 본문 1위가 최종 1위가 된다는 보장은 없습니다. 의미 검색은 관계없는 질문에도 가까운 문서를 최대 세 건 반환합니다. 근거를 직접 확인하세요.

## 내 문서로 바꾸기

1. 2단계 이후 `examples/documents.json`을 `.local/documents.json`으로 복사합니다. PowerShell 명령은 아래에 있습니다.
2. 사본만 편집합니다. 한 항목에는 주제 하나만 담고, 고유한 path와 짧은 요약을 씁니다. 별칭과 키워드가 없으면 각각 빈 배열 `[]`을 넣습니다. 본문 안의 줄바꿈은 JSON에서 `\n`으로 표기합니다.
3. 3단계에서 입력을 확인하고 4단계로 다시 색인한 뒤 6단계를 실행합니다. 개인 파일이 있으면 예시 대신 그 파일만 읽습니다.
4. 예시로 돌아가려면 개인 파일의 이름을 같은 폴더 안에서 바꾼 뒤 4단계를 다시 실행합니다.

```powershell
Copy-Item examples/documents.json .local/documents.json -Confirm  # 처음 개인용 사본을 만들 때만 실행합니다.
```

`.local/`은 Git에서 제외되지만 저장된 DB와 원문은 암호화되지 않습니다. 실제 개인 문서를 공개 예시 폴더에 넣지 마세요. 이 실습은 텍스트 JSON을 사용합니다. PDF는 먼저 텍스트를 추출하고 스캔본이라면 OCR을 거쳐야 합니다.

## 검증과 문제 해결

2단계를 마친 뒤 아래 명령으로 [실제 모델을 사용하는 테스트 7개](tests/test_lab.py)를 실행합니다. 임시 DB와 공개 예시를 사용하므로 개인 색인은 바뀌지 않습니다.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v  # 마지막에 OK가 나오는지 봅니다.
```

- `No module named lab`이 나오면 저장소 루트에서 `-m` 명령으로 실행합니다. 파일을 직접 더블클릭하지 마세요.
- `torch==2.8.0+cpu`를 찾지 못하면 64비트 Python 3.12와 0단계의 CPU 전용 설치 주소를 확인합니다.
- `enable_load_extension`이 없거나 `no such module: fts5`가 나오면 SQLite 확장 로딩과 FTS5를 지원하는 Python으로 가상환경을 다시 만듭니다. Windows에서는 python.org의 64비트 Python 3.12로 시작하세요.
- 다운로드가 끊기면 인터넷에 연결하고 2단계를 다시 실행합니다. 정상 다운로드 후에는 4~6단계에서 모델을 다시 다운로드하지 않습니다.
- `UNIQUE constraint failed: docs.path`가 나오면 중복된 path를 수정합니다. 이전에 성공한 색인은 그대로 유지됩니다.

## 참고 자료

[컬리 원문](https://helloworld.kurly.com/blog/2026-delivery-domain-rag) · [E5 모델 카드](https://huggingface.co/intfloat/multilingual-e5-small) · [Sentence Transformers](https://www.sbert.net/docs/package_reference/sentence_transformer/model.html) · [sqlite-vec Python](https://alexgarcia.xyz/sqlite-vec/python.html) · [최근접 검색](https://alexgarcia.xyz/sqlite-vec/features/knn.html) · [SQLite FTS5](https://www.sqlite.org/fts5.html)
