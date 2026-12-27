import json
import tempfile
import unittest
from pathlib import Path

from eval_nhan_dang import evaluate, match_reference, normalize, number_check, word_errors


class Normalize(unittest.TestCase):
    def test_raw_mode_only_drops_punctuation_and_case(self):
        self.assertEqual(normalize('Mức trợ cấp BHXH là 45%?', expand=False),
                         ['mức', 'trợ', 'cấp', 'bhxh', 'là', '45%'])

    def test_abbreviations_match_spoken_terms(self):
        self.assertEqual(normalize('Đóng BHXH, BHYT và BHTN'),
                         normalize('đóng bảo hiểm xã hội bảo hiểm y tế và bảo hiểm thất nghiệp'))

    def test_spoken_numbers_match_digits(self):
        self.assertEqual(normalize('đóng 15 năm'), normalize('đóng mười lăm năm'))
        self.assertEqual(normalize('tỷ lệ 45%'), normalize('tỷ lệ bốn mươi lăm phần trăm'))

    def test_counting_words_stay_words(self):
        self.assertEqual(normalize('rút một lần'), ['rút', 'một', 'lần'])


class WordErrors(unittest.TestCase):
    def test_substitution_insertion_and_deletion(self):
        self.assertEqual(word_errors('a b c'.split(), 'a x c'.split()), 1)
        self.assertEqual(word_errors('a b c'.split(), 'a b c d'.split()), 1)
        self.assertEqual(word_errors('a b c'.split(), 'a c'.split()), 1)
        self.assertEqual(word_errors([], 'a'.split()), 1)


class Numbers(unittest.TestCase):
    def test_number_heard_wrong_is_missed(self):
        self.assertEqual(number_check('Tôi là nữ 56 tuổi, đóng 16 năm', 'tôi là nữ năm 6 tuổi đóng 16 năm'),
                         {'reference': ['56', '16'], 'heard': ['6', '16'], 'missed': ['56']})

    def test_spoken_number_counts_as_heard(self):
        self.assertEqual(number_check('đóng BHXH 15 năm', 'đóng bảo hiểm xã hội mười lăm năm')['missed'], [])

    def test_small_number_heard_as_word_counts_as_heard(self):
        self.assertEqual(number_check('khoản 2 Điều 1 Nghị định 162/2026', 'khoản hai điều một nghị định số 162 năm 2026')['missed'], [])
        self.assertEqual(number_check('Theo Điều 3 Nghị định 161', 'theo điều ban nghị định số 161')['missed'], ['3'])

    def test_word_already_in_reference_does_not_cover_a_figure(self):
        self.assertEqual(number_check('rút một lần theo Điều 1', 'rút một lần theo điều')['missed'], ['1'])

    def test_counting_word_is_not_a_figure(self):
        self.assertEqual(number_check('rút một lần', 'rút một lần')['reference'], [])


class MatchReference(unittest.TestCase):
    QUESTIONS = [{'id': 'T020', 'question': 'Trợ cấp một lần khi sinh con bằng bao nhiêu lần mức tham chiếu?'},
                 {'id': 'T041', 'question': 'Thời gian hưởng trợ cấp thất nghiệp tối đa là bao nhiêu tháng?'}]

    def test_picks_closest_question(self):
        item, score = match_reference('thời gian hưởng trợ cấp thất nghiệp tối đa là bao nhiêu tháng.', self.QUESTIONS)
        self.assertEqual((item['id'], round(score, 2)), ('T041', 1.0))

    def test_reordered_speech_matches_its_question(self):
        questions = [
            {'id': 'S022', 'question': 'Tôi đang đóng BHXH, vợ tôi sinh một con bằng phẫu thuật. Tôi được nghỉ chế độ mấy ngày làm việc?'},
            {'id': 'S023', 'question': 'Vợ tôi sinh đôi phải phẫu thuật, tôi đang tham gia BHXH bắt buộc. Tôi được nghỉ bao nhiêu ngày làm việc?'}]
        heard = 'vợ tôi sinh con bằng phẫu thuật tôi đang đóng bảo hiểm xã hội thì được nghỉ mấy ngày làm việc.'
        self.assertEqual(match_reference(heard, questions)[0]['id'], 'S022')

    def test_refuses_weak_match(self):
        self.assertEqual(match_reference('hôm nay trời mưa to quá', self.QUESTIONS), (None, None))


class Evaluate(unittest.TestCase):
    def test_groups_and_totals(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp / 'may.jsonl').write_text('\n'.join(json.dumps(r, ensure_ascii=False) for r in [
                {'id': 'S001', 'hoi': 'Đóng BHXH 15 năm?', 'nghe_duoc': 'đóng bảo hiểm xã hội mười lăm năm.'},
                {'id': 'S002', 'hoi': 'Nữ 56 tuổi', 'nghe_duoc': 'nữ năm 6 tuổi'}]), encoding='utf-8')
            (tmp / 'that.jsonl').write_text(json.dumps(
                {'question': 'thời gian hưởng trợ cấp thất nghiệp tối đa là bao nhiêu tháng.'},
                ensure_ascii=False), encoding='utf-8')
            (tmp / 'bo_de.json').write_text(json.dumps(MatchReference.QUESTIONS, ensure_ascii=False), encoding='utf-8')
            result = evaluate(tmp / 'may.jsonl', tmp / 'that.jsonl', tmp / 'bo_de.json')
        machine = result['summary']['giong_may']
        self.assertEqual(machine['records'], 2)
        self.assertEqual((machine['raw']['errors'], machine['raw']['words']), (8, 7))
        self.assertEqual((machine['normalized']['errors'], machine['normalized']['words']), (2, 10))
        self.assertEqual((machine['numbers']['total'], machine['numbers']['heard']), (2, 1))
        self.assertEqual(result['summary']['giong_that']['normalized']['errors'], 0)
        self.assertEqual(result['rows'][2]['id'], 'T041')


if __name__ == '__main__':
    unittest.main()
