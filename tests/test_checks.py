from evaluation.checks import check_answer, found_document, recall_at_k

ITEM = {"document": "就業規則.md", "keywords": ["前日"]}
NONE = {"document": None, "keywords": []}


def test_answer_with_citation_passes():
    assert all(check_answer(ITEM, "前日までに勤怠システムから申請します [1]。").values())


def test_citation_with_two_numbers():
    assert check_answer(ITEM, "前日までに申請します [1, 2]。")["citation"] is True


def test_missing_citation_fails():
    assert check_answer(ITEM, "前日までに申請します。")["citation"] is False


def test_dont_know_for_question_out_of_documents():
    assert check_answer(NONE, "資料には書かれていないため、分かりません。")["dont_know"] is True
    assert check_answer(NONE, "今日はカレーです。")["dont_know"] is False


def test_recall_at_k():
    rows = [{"found_document": found_document(ITEM, ["経費精算規程.md", "就業規則.md"], k)} for k in (1, 2)]
    rows.append({"found_document": found_document(NONE, [], 2)})       # 資料に無い質問は数えない
    assert recall_at_k(rows, 2) == 0.5
