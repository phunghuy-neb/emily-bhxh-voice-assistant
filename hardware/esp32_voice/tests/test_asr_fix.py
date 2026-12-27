import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


class SpokenAbbreviationTests(unittest.TestCase):
    """Người hỏi hay nói tắt "bê hát xê hát"; ASR chép thành chuỗi chữ cái (đo 29/11)."""

    def fix(self, text):
        from asr_fix import fix_terms
        return fix_terms(text)

    def test_spelled_social_insurance_becomes_the_term(self):
        for heard in ('bê hát xê hát một lần', 'bể hát xé hát một lần', 'b h x h một lần',
                      'bhxh một lần', 'bhch một lần', 'BHXH một lần', 'bể hát chảy hát một lần'):
            with self.subTest(heard=heard):
                self.assertEqual(self.fix(heard), 'bảo hiểm xã hội một lần')

    def test_spelled_health_and_unemployment_insurance(self):
        self.assertEqual(self.fix('đóng b h y t hộ gia đình'), 'đóng bảo hiểm y tế hộ gia đình')
        self.assertEqual(self.fix('thẻ bê hát y tê hết hạn'), 'thẻ bảo hiểm y tế hết hạn')
        self.assertEqual(self.fix('bay hát y tế hộ gia đình'), 'bảo hiểm y tế hộ gia đình')
        self.assertEqual(self.fix('bê hát tê en được mấy tháng'), 'bảo hiểm thất nghiệp được mấy tháng')
        self.assertEqual(self.fix('b h t n được mấy tháng'), 'bảo hiểm thất nghiệp được mấy tháng')

    def test_app_name(self):
        self.assertEqual(self.fix('tra trên ứng dụng v s s id'), 'tra trên ứng dụng VssID')
        self.assertEqual(self.fix('tra trên vê ét ét ai đi'), 'tra trên VssID')

    def test_near_homophones_of_benefit_names(self):
        self.assertEqual(self.fix('nghị ốm được mấy ngày'), 'nghỉ ốm được mấy ngày')
        self.assertEqual(self.fix('thay sàn được nghỉ mấy tháng'), 'thai sản được nghỉ mấy tháng')
        self.assertEqual(self.fix('nhì thai sản bao lâu'), 'nghỉ thai sản bao lâu')

    def test_misheard_words_from_voice_trial(self):
        # Thử 20 câu bằng giọng tổng hợp 30/11: ASR nghe nhầm các từ này.
        cases = {
            'giờ nghỉ việc thì có sút một lần được không': 'giờ nghỉ việc thì có rút một lần được không',
            'sút bảo hiểm xã hội': 'rút bảo hiểm xã hội',
            'người thứ hai trong nhà thì đóng bỏ nhiều.': 'người thứ hai trong nhà thì đóng bao nhiêu.',
            'đóng bảo hiểm vào nhiều mỗi tháng': 'đóng bảo hiểm bao nhiêu mỗi tháng',
            'làm sao trắc cứu quá trình đóng': 'làm sao tra cứu quá trình đóng',
            'trên ứng dụng về ét ét ai đi': 'trên ứng dụng VssID',
            'đóng truyện ứng dụng v s s ai đi': 'đóng trên ứng dụng VssID',
            'vậy lương hữu của tôi được bao nhiêu phần trăm': 'vậy lương hưu của tôi được bao nhiêu phần trăm',
        }
        for heard, fixed in cases.items():
            with self.subTest(heard=heard):
                self.assertEqual(self.fix(heard), fixed)

    def test_real_uses_of_those_words_stay(self):
        for text in ('đóng vào nhiều quỹ khác nhau', 'bỏ nhiều thời gian', 'về quê', 'đá sút bóng'):
            with self.subTest(text=text):
                self.assertEqual(self.fix(text), text)

    def test_ordinary_words_are_left_alone(self):
        for text in ('nghị định một trăm năm mươi tám', 'tôi thay sàn nhà', 'bể bơi', 'hát karaoke',
                     'bao nhiêu tuổi thì được nghỉ hưu'):
            with self.subTest(text=text):
                self.assertEqual(self.fix(text), text)


class TranscribeAppliesFixTests(unittest.TestCase):
    def test_question_sent_to_rag_uses_fixed_terms(self):
        from unittest.mock import patch
        from pc_ai import PCAI
        from asr import Transcript
        import io, wave
        out = io.BytesIO()
        with wave.open(out, 'wb') as f:
            f.setnchannels(1); f.setsampwidth(2); f.setframerate(16000); f.writeframes(b'\x01\x00' * 1600)
        with patch('pc_ai.recognize', return_value=Transcript('bê hát xê hát một lần', -.2, .01, False)):
            result = PCAI(object(), 'unused').transcribe(out.getvalue())
        self.assertEqual(result['text'], 'bảo hiểm xã hội một lần')


class SpokenNumberTests(unittest.TestCase):
    """ASR chép số bằng chữ; bộ tính sẵn chỉ đọc chữ số (29/11: mất 3/6 loại dữ kiện qua giọng nói)."""

    def digits(self, text):
        from asr_fix import spoken_numbers
        return spoken_numbers(text)

    def test_ages_years_and_counts(self):
        cases = {
            'tôi nữ năm nay năm mươi hai tuổi đã đóng mười lăm năm': 'tôi nữ năm nay 52 tuổi đã đóng 15 năm',
            'đóng bảo hiểm thất nghiệp bốn năm thì được mấy tháng': 'đóng bảo hiểm thất nghiệp 4 năm thì được mấy tháng',
            'đóng hai mươi năm thì lương hưu bao nhiêu': 'đóng 20 năm thì lương hưu bao nhiêu',
            'đã đóng năm năm rồi': 'đã đóng 5 năm rồi',
            'tôi bảy mươi sáu tuổi không có lương hưu': 'tôi 76 tuổi không có lương hưu',
            'đóng được mười bốn năm rưỡi': 'đóng được 14 năm rưỡi',
            'sinh con thứ hai được nghỉ hai mươi tư ngày': 'sinh con thứ hai được nghỉ 24 ngày',
            'nghỉ ốm ba mươi mốt ngày': 'nghỉ ốm 31 ngày',
            # ASR hay nghe "mươi" thành "mười"; sau một chữ số thì chỉ có thể là "mươi".
            'tôi nữ năm nay năm mười hai tuổi': 'tôi nữ năm nay 52 tuổi',
            'chồng tôi sáu mười tuổi': 'chồng tôi 60 tuổi',
            # "năm mười tám tuổi" là năm người đó 18 tuổi.
            'năm mười tám tuổi tôi đi làm': 'năm 18 tuổi tôi đi làm',
        }
        for spoken, written in cases.items():
            with self.subTest(spoken=spoken):
                self.assertEqual(self.digits(spoken), written)

    def test_birth_years_and_document_numbers(self):
        self.assertEqual(self.digits('nam sinh năm một nghìn chín trăm bảy mươi thì khi nào nghỉ hưu'),
                         'nam sinh năm 1970 thì khi nào nghỉ hưu')
        self.assertEqual(self.digits('từ năm hai nghìn không trăm hai mươi sáu'), 'từ năm 2026')
        self.assertEqual(self.digits('nghị định một trăm năm mươi tám'), 'nghị định 158')
        self.assertEqual(self.digits('nghị định một trăm lẻ năm'), 'nghị định 105')

    def test_money(self):
        cases = {
            'lương tôi tám triệu rưỡi thì đóng bao nhiêu': 'lương tôi 8,5 triệu thì đóng bao nhiêu',
            'bình quân lương mười triệu': 'bình quân lương 10 triệu',
            'lương tám triệu năm trăm nghìn': 'lương 8.500.000',
            'lương tám triệu năm trăm': 'lương 8.500.000',
            'lương mười hai triệu hai': 'lương 12,2 triệu',
            'đóng tám phần trăm': 'đóng 8%',
        }
        for spoken, written in cases.items():
            with self.subTest(spoken=spoken):
                self.assertEqual(self.digits(spoken), written)

    def test_unit_after_number_is_not_read_as_five(self):
        # "năm" ngay sau một số là đơn vị năm, không phải chữ số 5 (rà soát 29/11).
        cases = {
            'tôi đóng hai năm năm tháng': 'tôi đóng 2 năm 5 tháng',
            'mười năm năm tháng': '10 năm 5 tháng',
            'đóng hai mươi năm năm tháng thì được bao nhiêu': 'đóng 20 năm 5 tháng thì được bao nhiêu',
        }
        for spoken, written in cases.items():
            with self.subTest(spoken=spoken):
                self.assertEqual(self.digits(spoken), written)

    def test_colloquial_tail_after_million(self):
        cases = {
            'lương tám triệu tư': 'lương 8,4 triệu',
            'lương năm triệu mốt thì được bao nhiêu': 'lương 5,1 triệu thì được bao nhiêu',
            'lương bảy triệu năm': 'lương 7,5 triệu',
            'lương bảy triệu năm thì đóng bao nhiêu': 'lương 7,5 triệu thì đóng bao nhiêu',
            # "năm nay" không phải phần lẻ của lương.
            'lương mười triệu năm nay': 'lương 10 triệu năm nay',
        }
        for spoken, written in cases.items():
            with self.subTest(spoken=spoken):
                self.assertEqual(self.digits(spoken), written)

    def test_years_with_zero_hundreds(self):
        self.assertEqual(self.digits('từ năm hai nghìn không trăm linh tám'), 'từ năm 2008')
        self.assertEqual(self.digits('đóng từ hai nghìn lẻ năm'), 'đóng từ 2005')
        # 22/12: "sinh năm hai nghìn không trăm linh tư" thành "2000 tư", bộ tính lấy nhầm năm sinh 2000.
        self.assertEqual(self.digits('sinh năm hai nghìn không trăm linh tư'), 'sinh năm 2004')
        self.assertEqual(self.digits('sinh năm hai nghìn không trăm lẻ tư là nam'), 'sinh năm 2004 là nam')
        self.assertEqual(self.digits('sinh năm hai nghìn lẻ tư'), 'sinh năm 2004')

    def test_words_that_are_not_numbers_stay(self):
        for text in ('bảo hiểm xã hội một lần', 'năm nay tôi nghỉ việc', 'tháng tư năm nay', 'có không',
                     'con thứ hai', 'một mình tôi nuôi con', 'hai vợ chồng', 'năm ngoái', 'mấy năm',
                     # "một năm" là "mỗi năm"; "1 năm" bị bộ đọc năm đóng hiểu là đã đóng 1 năm.
                     'nghỉ ốm tối đa bao nhiêu ngày một năm', 'lương 30 triệu một tháng',
                     'sinh ba ngày 1/11/2026', 'sinh con thứ hai ngày 30/6/2026'):
            with self.subTest(text=text):
                self.assertEqual(self.digits(text), text)

    def test_colloquial_two_digit_numbers(self):
        # Giọng thật 16/12 (S011): "sáu mốt tuổi" đến RAG vẫn là chữ, bộ tính không đọc được tuổi.
        cases = {
            'tôi nam sáu mốt tuổi': 'tôi nam 61 tuổi',
            'mẹ tôi bảy lăm tuổi': 'mẹ tôi 75 tuổi',
            'tôi năm tư tuổi rồi': 'tôi 54 tuổi rồi',
            'đã đóng hai mốt năm': 'đã đóng 21 năm',
        }
        for spoken, written in cases.items():
            with self.subTest(spoken=spoken):
                self.assertEqual(self.digits(spoken), written)

    def test_year_read_digit_by_digit(self):
        # S011: "năm hai không hai sáu" là năm 2026.
        cases = {
            'tôi nam sáu mốt tuổi năm hai không hai sáu đã nghỉ hưu được chưa':
                'tôi nam 61 tuổi năm 2026 đã nghỉ hưu được chưa',
            'từ năm hai không hai năm tôi nghỉ việc': 'từ năm 2025 tôi nghỉ việc',
            'năm hai không hai tư': 'năm 2024',
            'sinh năm một chín bảy lăm': 'sinh năm 1975',
        }
        for spoken, written in cases.items():
            with self.subTest(spoken=spoken):
                self.assertEqual(self.digits(spoken), written)

    def test_year_word_before_number_starting_with_five(self):
        # "năm" đầu là chữ năm, không phải số 5: "từ năm năm mươi lăm" là từ năm 55.
        cases = {
            'từ năm năm mươi lăm tuổi': 'từ năm 55 tuổi',
            'từ năm năm lăm': 'từ năm 55',
            'sinh năm năm lăm': 'sinh năm 55',
            'hai trăm sáu mốt': '261',
        }
        for spoken, written in cases.items():
            with self.subTest(spoken=spoken):
                self.assertEqual(self.digits(spoken), written)

    def test_two_bare_digits_before_unit_are_not_split(self):
        # S014: "nữ năm sáu tuổi" (56, hoặc 5–6 tuổi) thành "năm 6 tuổi", RAG viết lại là 46 tuổi.
        # Không đoán nghĩa: giữ cả cụm bằng chữ, không đổi một nửa.
        for text in ('tôi là nữ năm sáu tuổi đã đóng bảo hiểm', 'con tôi năm sáu tuổi',
                     'đóng hai ba năm thì sao', 'nghỉ một hai tháng'):
            with self.subTest(text=text):
                self.assertEqual(self.digits(text), text)
        self.assertEqual(self.digits('tôi là nữ năm sáu tuổi đã đóng bảo hiểm xã hội mười sáu năm'),
                         'tôi là nữ năm sáu tuổi đã đóng bảo hiểm xã hội 16 năm')
        # "thông tư số hai tám" là số 28, không đổi một nửa thành "hai 8".
        self.assertEqual(self.digits('thông tư số hai tám năm hai nghìn không trăm hai mươi mốt'),
                         'thông tư số hai tám năm 2021')

    def test_year_noun_before_a_count_still_converts(self):
        # "năm" còn là danh từ: "mỗi năm ba tháng" là mỗi năm 3 tháng (lời đáp đã lưu, lộ trình tuổi hưu).
        self.assertEqual(self.digits('tăng theo lộ trình mỗi năm ba tháng'), 'tăng theo lộ trình mỗi năm 3 tháng')

    def test_digit_by_digit_reading_is_not_cut_into_a_contracted_number(self):
        # "hai không hai tư" không có "năm" đứng trước: giữ nguyên, không thành "hai không 24".
        for text in ('luật bảo hiểm xã hội hai không hai tư', 'mã số một không hai lăm'):
            with self.subTest(text=text):
                self.assertEqual(self.digits(text), text)

    def test_unit_between_numbers_still_converts(self):
        self.assertEqual(self.digits('đóng hai năm sáu tháng'), 'đóng 2 năm 6 tháng')
        self.assertEqual(self.digits('sinh con thứ hai sáu tháng'), 'sinh con thứ hai 6 tháng')

    def test_contracted_tens_after_hundred_or_thousand(self):
        # 19/12: "hai nghìn hai sáu" (2026) thành "2002 sáu"; sau "trăm", "nghìn" thì "hai sáu" là 26.
        for spoken, written in (('lương hưu năm hai nghìn hai sáu là bao nhiêu', 'lương hưu năm 2026 là bao nhiêu'),
                                ('năm hai nghìn không trăm hai sáu', 'năm 2026'),
                                ('mức một trăm hai sáu nghìn đồng', 'mức 126 nghìn đồng'),
                                ('hai nghìn hai trăm', '2200'),
                                ('ba trăm hai lăm', '325')):
            with self.subTest(spoken=spoken):
                self.assertEqual(self.digits(spoken), written)

    def test_two_bare_digits_before_the_word_year_are_not_split(self):
        # "đóng năm sáu năm" là 5–6 năm: không thành "đóng năm 6 năm".
        self.assertEqual(self.digits('tôi đã đóng năm sáu năm'), 'tôi đã đóng năm sáu năm')
        self.assertEqual(self.digits('tăng theo lộ trình mỗi năm ba tháng'), 'tăng theo lộ trình mỗi năm 3 tháng')

    def test_transcribe_sends_digits_to_rag(self):
        from unittest.mock import patch
        from pc_ai import PCAI
        from asr import Transcript
        import io, wave
        out = io.BytesIO()
        with wave.open(out, 'wb') as f:
            f.setnchannels(1); f.setsampwidth(2); f.setframerate(16000); f.writeframes(b'\x01\x00' * 1600)
        heard = 'bê hát tê en đóng bốn năm được mấy tháng'
        with patch('pc_ai.recognize', return_value=Transcript(heard, -.2, .01, False)):
            result = PCAI(object(), 'unused').transcribe(out.getvalue())
        self.assertEqual(result['text'], 'bảo hiểm thất nghiệp đóng 4 năm được mấy tháng')
