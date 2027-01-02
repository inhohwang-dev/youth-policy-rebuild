# 계약 테스트 (구현체가 생기면 추가)

부품 종류마다 "모든 구현체가 통과해야 하는 테스트"를 한 벌 두고, registry에 등록된 구현체 전부에 똑같이 돌린다.
새 구현체를 추가해도 기존 것과 같은 약속(schema.py 자료형, base.py 인터페이스)을 지킨다는 근거가 된다.

- `test_loader_contract.py`: 쪽 번호 1부터, 빈 쪽 유지, 버전 기록

예정: `test_chunker_contract.py`(메타데이터 보존, overlap),
`test_vectorstore_contract.py`(hard filter 결과가 FilterSpec.match_hard와 같음, 저장·불러오기 후 동일 결과)
