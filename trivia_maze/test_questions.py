from pathlib import Path

from questions import load_mcq, load_open, load_banks, questions_needed


def test_load_mcq(tmp_path):
    p = tmp_path / 'm.csv'
    p.write_text('Question,Correct Answer,Wrong 1,Wrong 2,Wrong 3,USED\n'
                 'Q1?,A1,W1,W2,W3,TRUE\n,,,,,\nQ2?,A2,W1,,,FALSE\n', encoding='utf-8')
    qs = load_mcq(p)
    assert [q['question'] for q in qs] == ['Q1?', 'Q2?']          # USED ignored, blank row skipped
    assert qs[0]['choices'] == ['A1', 'W1', 'W2', 'W3'] and qs[1]['choices'] == ['A2', 'W1']
    assert qs[0]['id'] == 'mcq:1'


def test_load_open_reads_both_sets(tmp_path):
    p = tmp_path / 'o.csv'
    p.write_text(',,,,,\nSet A,,USED,Set B,,USED\nQa?,Aa,TRUE,Qb?,Ab,FALSE\nQc?,Ac,FALSE,,,\n', encoding='utf-8')
    qs = load_open(p)
    assert [(q['id'], q['answer']) for q in qs] == [('open:2_A', 'Aa'), ('open:2_B', 'Ab'), ('open:3_A', 'Ac')]


def test_missing_bank_is_empty(tmp_path):
    assert load_banks(tmp_path) == {'mcq': [], 'open': []}


def test_real_banks_load():
    banks = load_banks(Path(__file__).parent / 'banks')
    assert len(banks['mcq']) >= 1 and len(banks['open']) >= 100


def test_questions_needed():
    assert [questions_needed(m) for m in (15, 30, 60)] == [30, 60, 120]
