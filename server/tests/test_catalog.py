from hujimoto.domain.checking.catalog import GROUPS, ready_systems


def test_groups_and_only_fujimoto_runs():
    assert [group.key for group in GROUPS] == [
        "breakout",
        "chart",
        "structure",
        "scale",
        "quant",
        "wave",
        "macro",
    ]
    assert [system.name for system in ready_systems()] == ["후지모토 시게루"]
    names = [system.name for group in GROUPS for system in group.systems]
    assert names == [
        "래리 윌리엄스",
        "니콜라스 다바스",
        "리처드 데니스",
        "윌리엄 에크하르트",
        "마크 미너비니",
        "데이비드 라이언",
        "댄 쟁거",
        "후지모토 시게루",
        "존 볼린저",
        "코테가와 타카시",
        "조지프 그랜빌",
        "제럴드 아펠",
        "웰스 와일더",
        "알렉산더 엘더",
        "리처드 와이코프",
        "제시 리버모어",
        "하야시 테루타로",
        "야마자키 타네지",
        "짐 사이먼스",
        "에드워드 소프",
        "클리프 애스니스",
        "데이비드 쇼",
        "제임스 발타자르",
        "랠프 넬슨 엘리엇",
        "W. D. 갠",
        "톰 드마크",
        "스탠리 드러켄밀러",
        "앤디 크리거",
        "빅터 스페란데오",
    ]
