import psutil  # 현재 파이썬 프로세스가 사용하는 물리 메모리를 측정합니다.

from lab.step01.check import LOCAL  # 1단계에서 정한 로컬 폴더를 공유합니다.

NAME = "intfloat/multilingual-e5-small"  # 한국어 검색에 쓸 다국어 임베딩 모델입니다.
REVISION = "614241f622f53c4eeff9890bdc4f31cfecc418b3"  # 색인과 질문의 모델 버전을 맞춥니다.
MODEL = LOCAL / REVISION  # 버전별로 가중치와 토크나이저를 구분합니다.
FILES = (  # 다른 실행 방식의 가중치까지 중복 다운로드하지 않습니다.
    "model.safetensors", "config.json",  # FP32 모델 가중치와 구조를 받습니다.
    "tokenizer.json", "tokenizer_config.json", "special_tokens_map.json",  # 빠른 토크나이저에 필요합니다.
    "modules.json", "1_Pooling/config.json", "sentence_bert_config.json",  # 문장 벡터 생성 방식을 읽습니다.
)  # 다운로드 목록을 마칩니다.


def prepare():  # 2단계에서만 인터넷으로 누락된 모델 파일을 받습니다.
    from huggingface_hub import hf_hub_download  # 모델 저장소의 다운로드 도구를 불러옵니다.
    for filename in FILES:  # 필요한 파일 이름을 순서대로 읽습니다.
        if not (MODEL / filename).is_file():  # 이미 받은 파일은 오프라인에서도 재사용합니다.
            print("다운로드", filename, flush=True)  # 큰 파일의 다운로드 시작을 알립니다.
            hf_hub_download(NAME, filename, revision=REVISION, local_dir=MODEL)  # 지정한 버전만 저장합니다.


def memory(label):  # 이 시점의 프로세스 전체 RSS를 출력합니다.
    rss = psutil.Process().memory_info().rss  # 현재 물리 메모리 사용량을 바이트로 읽습니다.
    print(f"{label} | RSS {rss / 1024**2:.1f} MiB")  # 1 MiB 단위로 환산합니다.


def load_model():  # 문서와 질문 모두 동일한 CPU 모델을 사용합니다.
    if not all((MODEL / name).is_file() for name in FILES):  # 누락된 파일이 있는지 확인합니다.
        raise SystemExit("모델이 없습니다. python -m lab.step02.model 을 먼저 실행하세요.")  # 복구 명령을 줍니다.
    from sentence_transformers import SentenceTransformer  # 키워드만 검색할 때는 이 라이브러리를 읽지 않습니다.
    memory("라이브러리 로딩 후")  # 모델을 읽기 전 프로세스 크기를 기록합니다.
    model = SentenceTransformer(str(MODEL), device="cpu", local_files_only=True)  # 로컬 가중치를 CPU에서 엽니다.
    size = sum(p.numel() * p.element_size() for p in model.parameters())  # 파라미터 텐서의 바이트를 합칩니다.
    print(f"장치 {model.device} | 파라미터 {size / 1024**2:.1f} MiB")  # 가중치 크기를 RSS와 구분합니다.
    memory("모델 로딩 후")  # 실제로 RAM에 상주한 페이지를 확인합니다.
    return model  # 같은 프로세스에서 여러 번 재사용할 수 있게 돌려줍니다.


def encode(model, text, role):  # 한 번에 문장 하나만 처리해서 배치 메모리를 줄입니다.
    value = f"{role}: {text.strip()}"  # E5에 문서는 passage, 질문은 query 접두사를 붙입니다.
    ids = model.tokenizer(value, truncation=False, verbose=False)["input_ids"]  # 특수 토큰을 포함해 실제 길이를 셉니다.
    if len(ids) > min(512, model.max_seq_length):  # 입력 뒷부분이 조용히 잘리는 일을 막습니다.
        raise ValueError(f"{len(ids)}토큰입니다. {role} 입력을 512토큰 이내로 줄이세요.")  # 짧게 고치도록 알립니다.
    vector = model.encode(value, normalize_embeddings=True, show_progress_bar=False)  # 길이 1로 정규화합니다.
    return vector.astype("float32").tobytes()  # 384개 실수를 sqlite-vec이 읽는 1,536바이트로 바꿉니다.


if __name__ == "__main__":  # 2단계 명령으로 실행할 때만 다운로드합니다.
    prepare()  # 첫 실행에 필요한 가중치를 디스크에 저장합니다.
    model = load_model()  # CPU 모델을 한 번 준비합니다.
    blob = encode(model, "택배가 언제 도착하나요?", "query")  # 질문 하나를 시험합니다.
    print(f"벡터 {len(blob) // 4}차원 / {len(blob)}바이트")  # float32 한 개는 4바이트입니다.
    memory("첫 질문 처리 후")  # 모델을 실제로 사용한 뒤의 RSS를 봅니다.
