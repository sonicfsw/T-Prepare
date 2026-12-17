"""Run with backend on PYTHONPATH. Only synthetic choices."""
from itertools import product
from core.services.documents import normalize_question,FALLBACK_ANSWERS
pool = ["", " a ", "a", "A", " b ", "yes", " yes ", *FALLBACK_ANSWERS, None]
total = 0
for answer in ["yes", "a", *FALLBACK_ANSWERS]:
    for choices in product(pool,repeat=4):
        item = {"correct_answer":" "+answer+" ", "wrong_answers":list(choices)}
        result = normalize_question(item,0)
        wrong = result["wrong_answers"]
        expected = list(dict.fromkeys(v.strip() for v in choices if v and v.strip() not in ("",answer)))[:3]
        assert wrong[:len(expected)] == expected
        assert len(wrong)==3 and len({answer,*wrong})==4
        assert result["correct_answer"]==answer and normalize_question(result,0)==result
        total+=1
print("cases",total,"passed",total,"failed",0)
