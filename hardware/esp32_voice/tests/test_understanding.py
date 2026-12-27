import json
import unittest
from contextlib import nullcontext
from datetime import date
from types import SimpleNamespace
from unittest.mock import Mock

from intents import talk_reply
from question_text import clean_question
from understanding import MAX_FILES, Understood, filed, understand


def model(**fields):
    text = json.dumps({'loai': 'hoi', 'chu_de': 'huu_tri', 'xay_ra': '', 'cau_hoi_doc_lap': 'Câu hỏi?', 'truy_van': [],
                       'y_hoi': ['tien'], 'nguoi': 'bạn', 'du_kien': {}, **fields}, ensure_ascii=False)
    return raw_model(text)


def raw_model(text='', error=None):
    reply = SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=text))])
    return SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=Mock(return_value=reply, side_effect=error))))


def read(question, turns=(), **fields):
    return understand(question, list(turns), model(**fields), lambda level: nullcontext(), date(2026, 12, 23))


class UnderstandingTests(unittest.TestCase):
    def test_reads_named_facts(self):
        found = read('nữ góp bảo hiểm 25 năm, bình quân 8tr, hưu nhiêu',
                     cau_hoi_doc_lap='Tôi là nữ, đóng bảo hiểm xã hội 25 năm, lương bình quân 8 triệu đồng. Lương hưu bao nhiêu tiền?',
                     du_kien={'gioi': 'nữ', 'dong_thang': 300, 'luong': 8000000}, truy_van=['mức lương hưu hằng tháng'])
        self.assertEqual((found.kind, found.topic, found.asks, found.person), ('hoi', 'huu_tri', ('tien',), 'bạn'))
        self.assertEqual(found.facts, {'gioi': 'nữ', 'dong_thang': 300, 'luong': 8000000})
        self.assertEqual(found.queries[-1], 'mức lương hưu hằng tháng')

    def test_number_nobody_said_is_dropped(self):
        # Gốc của "57 triệu", "16 năm": số lấy từ câu mẫu hoặc tự nghĩ ra.
        found = read('nữ đóng 25 năm thì hưu nhiêu', cau_hoi_doc_lap='Tôi là nữ, đóng bảo hiểm xã hội 25 năm. Lương hưu bao nhiêu?',
                     du_kien={'gioi': 'nữ', 'dong_thang': 300, 'luong': 7000000})
        self.assertNotIn('luong', found.facts)

    def test_rewritten_question_with_an_unsaid_number_is_replaced_by_the_own_words(self):
        # 23/12: "đến 5.2016 được 2 năm 7 tháng" bị viết thành "đóng từ 2013", bỏ cả bài đọc thì mất luôn mốc 2017.
        found = read('nữ sinh con năm 2017 được gì', chu_de='thai_san', xay_ra='2017', du_kien={'gioi': 'nữ', 'dong_thang': 192},
                     cau_hoi_doc_lap='Tôi là nữ, đóng bảo hiểm xã hội 16 năm, sinh con năm 2017. Được hưởng gì?')
        self.assertEqual((found.question, found.happened, found.facts), ('nữ sinh con năm 2017 được gì', '2017', {'gioi': 'nữ'}))

    def test_numbers_from_earlier_turns_count_as_said(self):
        found = read('11 củ', turns=[('đóng thất nghiệp ba mươi tháng được gì', 'Bạn được 3 tháng. Lương bao nhiêu?')],
                     chu_de='that_nghiep', du_kien={'dong_thang': 30, 'luong': 11000000},
                     cau_hoi_doc_lap='Tôi đóng bảo hiểm thất nghiệp 30 tháng, lương đóng bảo hiểm 11 triệu đồng. Trợ cấp bao nhiêu tiền?')
        self.assertEqual(found.facts, {'dong_thang': 30, 'luong': 11000000})

    def test_periods_keep_their_own_pay(self):
        found = read('cty A 15 năm lương 10 triệu, cty B 15 năm lương 5 triệu, hưu tính sao',
                     cau_hoi_doc_lap='Tôi đóng 15 năm lương 10 triệu đồng, 15 năm lương 5 triệu đồng. Lương hưu tính thế nào?',
                     du_kien={'ky_dong': [{'thang': 180, 'luong': 10000000}, {'thang': 180, 'luong': 5000000}], 'dong_thang': 360})
        self.assertEqual(found.facts['dong_thang'], 360)
        self.assertEqual([item['luong'] for item in found.facts['ky_dong']], [10000000, 5000000])

    def test_month_and_year_written_together(self):
        found = read('đóng tới 5.2016 thì nghỉ, sinh con 2/9/2017', chu_de='thai_san', y_hoi=['dieu_kien'],
                     cau_hoi_doc_lap='Tôi đóng bảo hiểm xã hội đến tháng 5/2016 thì nghỉ, sinh con ngày 2/9/2017. Tôi có được hưởng thai sản không?',
                     du_kien={'gioi': 'nữ', 'dong_den': '2016-05', 'sinh_con': '2017-09'})
        self.assertEqual(found.facts, {'gioi': 'nữ', 'dong_den': '2016-05', 'sinh_con': '2017-09-02'})

    def test_the_legal_window_is_not_an_invented_number(self):
        self.assertIsNotNone(read('em đóng 8 tháng trước khi sinh có được không', chu_de='thai_san', y_hoi=['dieu_kien'],
                                  cau_hoi_doc_lap='Tôi đã đóng 8 tháng trong 12 tháng trước khi sinh thì có được hưởng thai sản không?',
                                  du_kien={'dong_truoc_sinh': 8}))

    def test_wrong_types_and_unknown_fields_are_dropped(self):
        found = read('nữ 45 tuổi hưu nhiêu', cau_hoi_doc_lap='Tôi là nữ, 45 tuổi. Lương hưu bao nhiêu?',
                     du_kien={'gioi': 'female', 'tuoi': '45', 'la': 1, 'sinh': 'không rõ', 'mo': 'có', 'con_thu': None}, y_hoi='tien')
        self.assertEqual((found.facts, found.asks), ({'tuoi': 45}, ('tien',)))

    def test_small_talk_keeps_the_words_said(self):
        found = read('dở ẹc', loai='che', cau_hoi_doc_lap='', y_hoi=[])
        self.assertEqual((found.kind, found.question, found.queries), ('che', 'dở ẹc', ['dở ẹc']))

    def test_two_people_are_kept_apart(self):
        found = read('bố tôi 60 tuổi, mẹ tôi 58 tuổi có hưu chưa', nguoi='bố bạn', y_hoi=['dieu_kien'],
                     cau_hoi_doc_lap='Bố tôi 60 tuổi, mẹ tôi 58 tuổi thì đã được nhận lương hưu chưa?',
                     du_kien={'gioi': 'nam', 'tuoi': 60}, nguoi_thu_hai={'nguoi': 'mẹ bạn', 'gioi': 'nữ', 'tuoi': 58})
        self.assertEqual((found.other.person, found.other.facts), ('mẹ bạn', {'gioi': 'nữ', 'tuoi': 58}))
        self.assertIsNone(read('nữ hưu nhiêu').other)

    def test_every_earlier_turn_is_sent_with_short_answers(self):
        llm = model()
        turns = [(f'câu {index}', 'đáp ' * 400) for index in range(9)]
        understand('thế thì sao', turns, llm, lambda level: nullcontext(), date(2026, 12, 23))
        sent = llm.chat.completions.create.call_args.kwargs['messages']
        self.assertIn('23/12/2026', sent[0]['content'])
        self.assertIn('câu 0', sent[1]['content'])
        self.assertLess(len(sent[1]['content']), 6000)

    def test_failure_returns_none(self):
        for llm in (None, raw_model('không phải JSON'), raw_model(error=RuntimeError('503')), raw_model('{"loai": "hoi"}')):
            with self.subTest(llm=llm):
                self.assertIsNone(understand('hưu nhiêu', [], llm, lambda level: nullcontext(), date(2026, 12, 23)))


class RecallTests(unittest.TestCase):
    def test_what_the_asker_said_is_told_back(self):
        # m1 23/12: "lúc nãy em nói lương em bao nhiêu ấy nhỉ" bị trả lời bằng cả bài thai sản.
        found = Understood('nhac', 'thai_san', 'lương em bao nhiêu nhỉ', ['x'], (), '', 'bạn',
                           {'gioi': 'nữ', 'sinh': '1992-08', 'dong_thang': 36, 'luong': 7_500_000, 'sinh_con': '2027-04'})
        self.assertEqual(talk_reply(found), 'Bạn đã nói: nữ, sinh tháng 8 năm 1992, đóng 3 năm, lương 7.500.000 đồng, sinh con tháng 4 năm 2027. '
                                            'Số nào chưa đúng thì bạn nói lại nhé.')
        self.assertEqual(talk_reply(Understood('nhac', 'khac', 'x', ['x'], person='bố bạn', facts={'tuoi': 61, 'luong': 9_000_000})),
                         'Bạn đã nói về bố bạn: 61 tuổi, lương 9.000.000 đồng. Số nào chưa đúng thì bạn nói lại nhé.')
        self.assertIn('chưa nghe', talk_reply(Understood('nhac', 'khac', 'x', ['x'])))

    def test_facts_are_kept_when_the_asker_wants_them_back(self):
        llm = model(loai='nhac', chu_de='thai_san', cau_hoi_doc_lap='Lương của tôi là bao nhiêu?', du_kien={'luong': 7_500_000})
        found = understand('lúc nãy em nói lương bao nhiêu nhỉ', [('lương đóng 7 triệu rưỡi', 'Vâng.')], llm, lambda _: nullcontext(), date(2026, 12, 23))
        self.assertEqual((found.kind, found.facts), ('nhac', {'luong': 7_500_000}))

    def test_first_words_without_a_question_are_only_a_story(self):
        # m7 23/12: "mình đóng bảo hiểm tự nguyện được 5 năm" bị đem tra luật rồi báo không tìm thấy.
        def first(**fields):
            return understand('mình đóng bảo hiểm tự nguyện được 5 năm', [], model(chu_de='tu_nguyen', **fields), lambda _: nullcontext(), date(2026, 12, 23)).kind
        self.assertEqual(first(cau_hoi_doc_lap='Tôi đóng bảo hiểm xã hội tự nguyện được 5 năm.', du_kien={'dong_thang': 60}), 'ke')
        self.assertEqual(first(cau_hoi_doc_lap='Tôi đóng tự nguyện 5 năm. Tôi được hưởng gì?', du_kien={'dong_thang': 60}), 'hoi')
        self.assertEqual(first(cau_hoi_doc_lap='Cho tôi biết điều kiện hưởng chế độ tuất.'), 'hoi')

    def test_age_and_years_paid_are_already_a_question(self):
        def told(**fields):
            return understand('bố tôi 61 tuổi đóng 19 năm', [], model(loai='ke', cau_hoi_doc_lap='Bố tôi 61 tuổi, đóng 19 năm.', nguoi='bố bạn', **fields),
                              lambda _: nullcontext(), date(2026, 12, 23))
        found = told(du_kien={'gioi': 'nam', 'tuoi': 61, 'dong_thang': 228})
        self.assertEqual((found.kind, found.sum, found.asks), ('hoi', 'luong_huu', ('dieu_kien',)))
        self.assertEqual(told(du_kien={'gioi': 'nam', 'tuoi': 61}).kind, 'ke')

    def test_relatives_of_the_dead_are_read(self):
        found = understand('bố tôi 70 tuổi không có lương thì được gì', [('mẹ tôi mất, đang lĩnh lương hưu', 'Vâng.')], model(
            chu_de='tu_tuat', bai_tinh='tu_tuat', y_hoi=['tuat_thang'], nguoi='mẹ bạn',
            du_kien={'gioi': 'nữ', 'da_huu': True, 'than_nhan': [{'nguoi': 'bố bạn', 'quan_he': 'vo_chong', 'gioi': 'nam', 'tuoi': 70}, {'nguoi': 'em bạn', 'quan_he': 'con', 'tuoi': 12}]}),
            lambda _: nullcontext(), date(2026, 12, 23))
        self.assertEqual((found.sum, found.asks), ('tu_tuat', ('tuat_thang',)))
        # Tuổi không ai nói thì bỏ.
        self.assertEqual(found.facts, {'gioi': 'nữ', 'da_huu': True, 'than_nhan': [{'nguoi': 'bố bạn', 'quan_he': 'vo_chong', 'gioi': 'nam', 'tuoi': 70},
                                                                                  {'nguoi': 'em bạn', 'quan_he': 'con'}], 'hoi_ai': ['bố bạn']})

    def test_a_death_told_with_its_facts_is_answered(self):
        found = understand('bố em mất tháng 3 năm nay, bố đang có lương hưu', [], model(
            loai='ke', chu_de='tu_tuat', xay_ra='2026-03', cau_hoi_doc_lap='Bố tôi mất tháng 3 năm 2026.', nguoi='bố bạn', du_kien={'da_huu': True}),
            lambda _: nullcontext(), date(2026, 12, 23))
        self.assertEqual((found.kind, found.sum, found.asks), ('hoi', 'tu_tuat', ('tien',)))
        found = understand('em có con nhỏ 5 tuổi', [('chồng em mất, đóng 9 năm', 'Vâng.')], model(
            loai='ke', chu_de='tu_tuat', bai_tinh='tu_tuat', y_hoi=['tuat_thang'], cau_hoi_doc_lap='Chồng tôi mất, tôi có con 5 tuổi.', du_kien={'dong_thang': 108}),
            lambda _: nullcontext(), date(2026, 12, 23))
        self.assertEqual((found.kind, found.asks), ('hoi', ('tuat_thang',)))

    def test_ordinary_details_are_not_special(self):
        for detail in ('sinh thường', 'đã mất', 'đã nghỉ việc'):
            found = understand('vợ tôi sinh thường, bố tôi đã mất', [], model(du_kien={'gioi': 'nữ', 'dac_biet': detail}), lambda _: nullcontext(), date(2026, 12, 23))
            self.assertNotIn('dac_biet', found.facts, detail)
        found = understand('tôi tự ý bỏ việc', [], model(du_kien={'dac_biet': 'tự ý bỏ việc'}), lambda _: nullcontext(), date(2026, 12, 23))
        self.assertEqual(found.facts, {'dac_biet': 'tự ý bỏ việc'})

    def test_new_slots_keep_only_what_was_said(self):
        said_ = 'thẻ 80 phần trăm, hóa đơn 9 triệu trong đó 3 triệu ngoài phạm vi, nghỉ sớm 2 năm 5 tháng, 31 tuần 6 ngày, bình quân 8 năm cuối 9 triệu'
        facts = understand(said_, [], model(bai_tinh='vien_phi', du_kien={
            'muc_huong': 80, 'tong_hoa_don': 9_000_000, 'ngoai_pham_vi': 3_000_000, 'trong_pham_vi': 5_500_000, 'vien': 'dung_noi',
            'som_thang': 29, 'tuan_thai': 31, 'le_ngay': 0.25, 'binh_quan': [{'nam_cuoi': 8, 'luong': 9_000_000}, {'nam_cuoi': 6, 'luong': 4_400_000}],
            'luong_cac_thang': [9_000_000, 3_000_000], 'ben_tra': 'cong_ty', 'khu_vuc': 'nha_nuoc', 'theo_luc_do': True}),
            lambda _: nullcontext(), date(2026, 12, 23)).facts
        self.assertEqual(facts, {'muc_huong': 80, 'tong_hoa_don': 9_000_000, 'ngoai_pham_vi': 3_000_000, 'vien': 'dung_noi', 'som_thang': 29, 'non': True,
                                 'le_ngay': 0.25, 'binh_quan': [{'nam_cuoi': 8, 'luong': 9_000_000}], 'luong_cac_thang': [9_000_000, 3_000_000],
                                 'ben_tra': 'cong_ty', 'khu_vuc': 'nha_nuoc', 'theo_luc_do': True})

    def test_periods_that_do_not_add_up_are_dropped(self):
        facts = understand('đóng 25 năm, 8 năm cuối 10 triệu, 6 năm cuối 9 triệu', [], model(du_kien={
            'dong_thang': 300, 'ky_dong': [{'thang': 96, 'luong': 10_000_000}, {'thang': 72, 'luong': 9_000_000}]}), lambda _: nullcontext(), date(2026, 12, 23)).facts
        self.assertEqual(facts, {'dong_thang': 300})

    def test_tens_said_the_everyday_way(self):
        facts = understand('chú đóng hai chục năm, lương bảy triệu hai trăm năm chục ngàn', [], model(
            cau_hoi_doc_lap='Tôi đóng 20 năm, lương 7.250.000 đồng. Được bao nhiêu?', du_kien={'dong_thang': 240, 'luong': 7_250_000}), lambda _: nullcontext(), date(2026, 12, 23))
        self.assertEqual((facts.facts, facts.question), ({'dong_thang': 240, 'luong': 7_250_000}, 'Tôi đóng 20 năm, lương 7.250.000 đồng. Được bao nhiêu?'))

    def test_impossible_and_half_day_numbers(self):
        def facts(question, **told):
            return understand(question, [], model(du_kien=told), lambda _: nullcontext(), date(2026, 12, 23)).facts
        self.assertEqual(facts('em đóng âm hai năm', sai_so='đóng âm 2 năm'), {'sai_so': 'đóng âm 2 năm'})
        self.assertEqual(facts('con sinh ngày 5 âm lịch', sai_so='sinh âm lịch'), {})
        self.assertEqual(facts('nghỉ ốm 3 ngày rưỡi', ngay_nghi=3.5), {'ngay_nghi': 3, 'le_ngay': 0.5})
        self.assertEqual(facts('sinh lúc 33 tuần', tuan_thai=33), {})

    def test_busy_server_is_tried_once_more(self):
        inner, calls = model(), []

        class Busy:
            chat = property(lambda self: self)
            completions = property(lambda self: self)

            def create(self, **kwargs):
                calls.append(1)
                if len(calls) == 1:
                    raise RuntimeError('503')
                return inner.chat.completions.create(**kwargs)
        self.assertIsNotNone(understand('Tôi đóng 20 năm', [], Busy(), lambda _: nullcontext(), date(2026, 12, 23)))
        self.assertEqual(len(calls), 2)


class FilledTests(unittest.TestCase):
    """Câu viết lại đã đủ số liệu mà danh sách ô bỏ sót thì lấy từ câu viết lại."""
    def test_salary_left_out_of_the_list(self):
        found = read('bình quân bảy triệu hai, 20 năm', cau_hoi_doc_lap='Tôi đóng 20 năm, lương bình quân 7.200.000 đồng. Lương hưu bao nhiêu?',
                     bai_tinh='luong_huu', du_kien={'dong_thang': 240})
        self.assertEqual(found.facts['luong'], 7_200_000)

    def test_average_of_the_last_years_left_out(self):
        found = read('8 năm là 10 triệu 8', [('đóng từ 2001, 6 năm cuối 9 triệu rưỡi', '')], bai_tinh='luong_huu', du_kien={'dong_thang': 300},
                     cau_hoi_doc_lap='Bình quân 8 năm cuối là 10.800.000 đồng và 6 năm cuối là 9.500.000 đồng. Lương hưu bao nhiêu?')
        self.assertEqual(found.facts['binh_quan'], [{'nam_cuoi': 8, 'luong': 10_800_000}, {'nam_cuoi': 6, 'luong': 9_500_000}])

    def test_one_average_of_everything_is_the_salary(self):
        found = read('bình quân 7 triệu', du_kien={'binh_quan': [{'nam_cuoi': 0, 'luong': 7_000_000}]})
        self.assertEqual(found.facts, {'luong': 7_000_000})

    def test_still_paying_until_now_is_not_a_stop(self):
        self.assertEqual(read('làm từ 1998 tới giờ', du_kien={'dong_tu': '1998', 'dong_den': '2026-12'}).facts, {'dong_tu': '1998'})

    def test_start_later_than_the_years_paid_is_dropped(self):
        found = read('đóng 20 năm, từ trước tháng 7 2025', du_kien={'dong_thang': 240, 'dong_tu': '2025-07'})
        self.assertEqual(found.facts, {'dong_thang': 240})

    def test_age_told_by_comparison(self):
        found = read('bà nhà tui nhỏ hơn 4 tuổi', [('tui sinh 1971', '')], du_kien={'gioi': 'nữ', 'sinh': '1975'})
        self.assertEqual(found.facts, {'gioi': 'nữ', 'sinh': '1975'})

    def test_quit_at_a_month_of_pregnancy(self):
        found = read('nghỉ việc từ lúc bầu 6 tháng', du_kien={'nghi_luc_thai': 6})
        self.assertEqual(found.facts, {'nghi_truoc_sinh': 3})

    def test_note_that_repeats_a_slot_is_not_special(self):
        for note in ('làm công ty tư nhân từ đầu đến cuối', 'mất vì bệnh thường', 'sinh thường, thai 31 tuần 6 ngày'):
            self.assertEqual(read('đóng 5 năm', du_kien={'dac_biet': note}).facts, {}, note)
        self.assertEqual(read('đóng 5 năm', du_kien={'dac_biet': 'sinh thường, nhận con nuôi'}).facts, {'dac_biet': 'nhận con nuôi'})

    def test_second_greeting_is_short(self):
        hello = read('alo', loai='chao')
        first = talk_reply(hello)
        self.assertNotEqual(talk_reply(hello, first), first)

    def test_old_enough_left_out_of_the_list(self):
        for text, ready in (('Cô tôi năm nay đủ tuổi nghỉ hưu, đóng 19 năm. Lương hưu bao nhiêu?', True), ('Khi nào tôi đủ tuổi nghỉ hưu?', False),
                            ('Tôi đã đủ tuổi nghỉ hưu chưa?', False)):
            found = read('đóng 19 năm', cau_hoi_doc_lap=text, bai_tinh='luong_huu', du_kien={'dong_thang': 228})
            self.assertEqual('du_tuoi' in found.facts, ready, text)

    def test_average_of_the_last_years_beside_the_whole(self):
        found = read('trường công từ 1999, sáu năm cuối chín triệu tư, cả đời năm triệu tám', bai_tinh='luong_huu', du_kien={'khu_vuc': 'nha_nuoc', 'luong': 5_800_000},
                     cau_hoi_doc_lap='Bình quân 6 năm cuối là 9.400.000 đồng, cả quá trình là 5.800.000 đồng. Lương hưu bao nhiêu?')
        self.assertEqual((found.facts['luong'], found.facts['binh_quan']), (5_800_000, [{'nam_cuoi': 6, 'luong': 9_400_000}]))

    def test_age_with_months_gives_the_birth_month(self):
        found = read('nam 61 tuổi 7 tháng, đóng 18 năm, hưu nhiêu', bai_tinh='luong_huu', du_kien={'gioi': 'nam', 'tuoi': '61 tuổi 7 tháng', 'dong_thang': 216},
                     cau_hoi_doc_lap='Tôi là nam, 61 tuổi 7 tháng, đóng 18 năm. Lương hưu bao nhiêu?')
        self.assertEqual((found.facts['sinh'], found.record['sinh']), ('1965-05', '1965-05'))
        # Lượt sau Gemini chép lại ô này từ bản ghi, năm 1965 không có trong lời nói nhưng vẫn đúng.
        later = understand('19 năm cơ', [('nam 61 tuổi 7 tháng, đóng 18 năm, hưu nhiêu', '')],
                           model(cau_hoi_doc_lap='Tôi là nam, đóng 19 năm. Lương hưu bao nhiêu?', bai_tinh='luong_huu',
                                 du_kien={'gioi': 'nam', 'sinh': '1965-05', 'dong_thang': 228}), lambda _: nullcontext(), date(2026, 12, 23), (found,))
        self.assertEqual(later.facts, {'gioi': 'nam', 'sinh': '1965-05', 'dong_thang': 228})

    def test_southern_word_for_father(self):
        for text, said in (('ba em 60 tuổi', 'bố em 60 tuổi'), ('hỏi giùm ba tui đóng 20 năm', 'hỏi giùm bố tôi đóng 20 năm'), ('ba má em nghỉ hưu rồi', 'bố mẹ em nghỉ hưu rồi'),
                           ('ba em 60 tuoi dong 20 nam', 'bố em 60 tuổi đóng 20 năm'), ('nhà có ba em bé', 'nhà có ba em bé'), ('nuôi ba con nhỏ', 'nuôi ba con nhỏ'),
                           ('nghỉ ba tháng', 'nghỉ ba tháng'), ('vợ sinh ba em được nghỉ mấy ngày', 'vợ sinh ba em được nghỉ mấy ngày')):
            self.assertEqual(clean_question(text), said)

    def test_not_going_back_is_still_the_dismissal_sum(self):
        found = read('bị đuổi ngang, không muốn làm lại nữa', chu_de='khac', bai_tinh='', du_kien={'khong_lam_lai': True}, cau_hoi_doc_lap='Tôi bị đuổi và không muốn quay lại thì sao?')
        self.assertEqual(found.sum, 'bi_duoi')

    def test_length_after_paying_some_more_years(self):
        for told in ({'dong_thang': 264}, {'dong_thang': 300, 'so_voi_thang': 264}, {'dong_thang': 264, 'so_voi_thang': 36}):
            found = read('nữ đóng 22 năm, đóng thêm 3 năm nữa thì hơn bao nhiêu', bai_tinh='luong_huu', du_kien={'gioi': 'nữ', **told},
                         cau_hoi_doc_lap='Tôi là nữ, đóng 22 năm. Nếu đóng thêm 3 năm nữa thì lương hưu tăng thêm bao nhiêu?')
            self.assertEqual((found.facts['dong_thang'], found.facts['so_voi_thang']), (300, 264))

    def test_years_in_the_hard_job_are_years_paid(self):
        found = read('thợ hầm lò 20 năm, 60 tuổi', bai_tinh='luong_huu', du_kien={'gioi': 'nam', 'tuoi': 60, 'nghe': 'ham_lo', 'nghe_thang': 240})
        self.assertEqual(found.facts['dong_thang'], 240)


class Talk:
    """Một cuộc trò chuyện: mỗi lượt đưa lời người hỏi và những ô Gemini đọc được."""
    def __init__(self):
        self.turns, self.files, self.sent = [], (), None

    def say(self, words, answer='', **fields):
        llm = model(cau_hoi_doc_lap=fields.pop('full', words), **fields)
        found = understand(words, self.turns, llm, lambda level: nullcontext(), date(2026, 12, 23), self.files)
        self.sent = json.loads(llm.chat.completions.create.call_args.kwargs['messages'][1]['content'])
        self.turns.append((words, answer))
        self.files = filed(self.files, found)
        return found


class FileTests(unittest.TestCase):
    """Mỗi người, mỗi chuyện một hồ sơ; máy giữ và ghép, không trông vào Gemini chép lại."""
    BIRTH = dict(chu_de='thai_san', bai_tinh='thai_san', y_hoi=['dieu_kien'])

    def test_dates_in_any_list_are_the_same_dates(self):
        # 23/12 #128: Gemini ghi "01/2026 đến 06/2026" vào ky_dong nên mất cả hai mốc.
        for name in ('ky_dong', 'cac_dot'):
            found = read('em đóng từ tháng 01 đến hết tháng 06/2026, sinh 15/02/2027', **self.BIRTH,
                         du_kien={'gioi': 'nữ', 'sinh_con': '2027-02-15', name: [{'tu': '2026-01', 'den': '2026-06'}]})
            self.assertEqual((found.facts['dong_tu'], found.facts['dong_den'], found.facts['sinh_con']), ('2026-01', '2026-06', '2027-02-15'))

    def test_facts_left_out_by_the_reading_are_kept(self):
        talk = Talk()
        talk.say('em sinh 15/02/2027, đóng từ 02/2026 đến 07/2026', **self.BIRTH,
                 du_kien={'gioi': 'nữ', 'sinh_con': '2027-02-15', 'dong_tu': '2026-02', 'dong_den': '2026-07'})
        found = talk.say('sinh ngày 15/03/2027 thì sao', ho_so=1, **self.BIRTH, du_kien={'sinh_con': '2027-03-15'})
        self.assertEqual(found.facts, {'gioi': 'nữ', 'sinh_con': '2027-03-15', 'dong_tu': '2026-02', 'dong_den': '2026-07'})

    def test_a_count_made_for_the_old_date_is_dropped(self):
        talk = Talk()
        talk.say('em đóng 6 tháng trước sinh, sinh 15/02/2027', **self.BIRTH, du_kien={'gioi': 'nữ', 'sinh_con': '2027-02-15', 'dong_truoc_sinh': 6})
        found = talk.say('sinh 15/03/2027 thì sao', ho_so=1, **self.BIRTH, du_kien={'sinh_con': '2027-03-15', 'dong_truoc_sinh': 6})
        self.assertNotIn('dong_truoc_sinh', found.facts)

    def test_new_dates_beat_the_old_total(self):
        talk = Talk()
        pension = dict(bai_tinh='luong_huu', y_hoi=['dieu_kien'])
        talk.say('nam 64 tuổi đóng 14 năm', **pension, du_kien={'gioi': 'nam', 'tuoi': 64, 'dong_thang': 168})
        found = talk.say('sổ ghi từ 01/2010 đến 01/2026', ho_so=1, **pension, du_kien={'dong_tu': '2010-01', 'dong_den': '2026-01', 'dong_thang': 168})
        self.assertNotIn('dong_thang', found.facts)
        self.assertEqual((found.facts['tuoi'], found.facts['dong_tu']), (64, '2010-01'))

    def test_back_to_the_first_person_after_someone_else(self):
        talk, fund = Talk(), dict(chu_de='tai_nan_lao_dong', bai_tinh='tai_nan')
        talk.say('tôi suy giảm 30%, lương 8 triệu, đóng 8 năm', **fund, du_kien={'suy_giam': 30, 'luong': 8_000_000, 'dong_thang': 96})
        talk.say('đồng nghiệp 31%, còn lại giống tôi', **fund, nguoi='đồng nghiệp bạn', du_kien={'suy_giam': 31, 'luong': 8_000_000, 'dong_thang': 96})
        talk.say('lương người đó 10 triệu', ho_so=2, **fund, nguoi='đồng nghiệp bạn', du_kien={'luong': 10_000_000})
        self.assertEqual([item['nguoi'] for item in talk.sent['cac_ho_so']], ['bạn', 'đồng nghiệp bạn'])
        found = talk.say('quay lại ca của tôi, quỹ trả nhiêu', ho_so=1, **fund, du_kien={'ben_tra': 'quy'})
        self.assertEqual(found.facts, {'suy_giam': 30, 'luong': 8_000_000, 'dong_thang': 96, 'ben_tra': 'quy'})
        # Hỏi riêng phần quỹ là của câu này, không theo sang câu sau.
        self.assertNotIn('ben_tra', talk.files[-1].record)

    def test_a_supposition_does_not_replace_the_real_file(self):
        talk, dead = Talk(), dict(chu_de='tu_tuat', bai_tinh='tu_tuat', nguoi='bố bạn')
        talk.say('bố mất 11/2026, đóng 16 năm', xay_ra='2026-11', **dead, du_kien={'dong_thang': 192})
        supposed = talk.say('giả sử mất 06/2026 thì sao', ho_so=1, gia_su=True, xay_ra='2026-06', **dead, du_kien={})
        self.assertEqual((supposed.happened, supposed.facts['dong_thang']), ('2026-06', 192))
        self.assertEqual([item.happened for item in talk.files], ['2026-11', '2026-06'])
        # Hỏi tiếp trong lúc đang giả sử thì hồ sơ thật vẫn còn nguyên.
        talk.say('khi đó hạn nộp thế nào', ho_so=2, **dead, du_kien={})
        self.assertEqual([item.happened for item in talk.files], ['2026-11', '2026-06'])
        real = talk.say('quay lại trường hợp thật', ho_so=1, **dead, du_kien={})
        self.assertEqual(real.happened, '2026-11')

    def test_the_birth_is_shared_with_the_husband(self):
        talk = Talk()
        talk.say('chị em sinh con thứ hai tháng 11/2026, đủ điều kiện, lương 8,4 triệu', nguoi='chị gái bạn', **self.BIRTH,
                 du_kien={'gioi': 'nữ', 'sinh_con': '2026-11', 'con_thu': 2, 'luong': 8_400_000, 'du_dieu_kien': True})
        found = talk.say('còn chồng chị ấy lương 12 triệu', ho_so=1, nguoi='chồng chị bạn', **self.BIRTH, du_kien={'gioi': 'nam', 'luong': 12_000_000})
        self.assertEqual(found.facts, {'gioi': 'nam', 'luong': 12_000_000, 'sinh_con': '2026-11', 'con_thu': 2, 'vo_huong': 'co'})
        self.assertEqual(len(talk.files), 2)

    def test_another_matter_of_the_same_person_starts_clean(self):
        talk = Talk()
        talk.say('tôi lương 9,6 triệu, nghỉ chăm con 5 tuổi 3 giờ', chu_de='om_dau', bai_tinh='cham_con',
                 du_kien={'gioi': 'nam', 'luong': 9_600_000, 'tuoi_con': 5, 'gio_nghi': [3]})
        found = talk.say('chính tôi ốm 5 ngày', ho_so=1, chu_de='om_dau', bai_tinh='nghi_om', du_kien={'luong': 9_600_000, 'ngay_nghi': 5})
        self.assertEqual(found.facts, {'gioi': 'nam', 'luong': 9_600_000, 'ngay_nghi': 5})
        back = talk.say('quay lại đợt chăm con', ho_so=1, chu_de='om_dau', bai_tinh='cham_con', du_kien={})
        self.assertEqual(back.facts['gio_nghi'], [3])

    def test_two_people_from_two_files(self):
        talk, child = Talk(), dict(chu_de='om_dau', bai_tinh='cham_con')
        talk.say('tôi lương 9,6 triệu, nghỉ chăm con 5 tuổi 3 giờ và 4 giờ 30 phút', **child, du_kien={'luong': 9_600_000, 'tuoi_con': 5, 'gio_nghi': [3, 4.5]})
        talk.say('vợ tôi nghỉ 2 ngày, lương 12 triệu', nguoi='vợ bạn', ho_so=1, **child, du_kien={'gioi': 'nữ', 'luong': 12_000_000, 'ngay_nghi': 2})
        found = talk.say('cộng của hai vợ chồng', ho_so=1, **child, y_hoi=['tong'], du_kien={}, nguoi_thu_hai={'ho_so': 2, 'nguoi': 'vợ bạn'})
        self.assertEqual((found.facts['gio_nghi'], found.other.facts['ngay_nghi'], found.other.facts['tuoi_con']), ([3, 4.5], 2, 5))

    def test_a_fact_taken_back_is_removed(self):
        talk = Talk()
        talk.say('vợ em sinh mổ, lương em 9 triệu', **self.BIRTH, du_kien={'gioi': 'nam', 'mo': True, 'luong': 9_000_000})
        found = talk.say('à sinh thường', ho_so=1, **self.BIRTH, du_kien={'mo': False})
        self.assertEqual(found.facts, {'gioi': 'nam', 'luong': 9_000_000})

    def test_fault_is_one_or_the_other(self):
        talk, fund = Talk(), dict(chu_de='tai_nan_lao_dong', bai_tinh='tai_nan')
        talk.say('suy giảm 30%, không hoàn toàn do tôi', **fund, du_kien={'suy_giam': 30, 'loi_mot_phan': True})
        found = talk.say('nếu hoàn toàn do tôi', ho_so=1, gia_su=True, **fund, du_kien={'loi_minh': True})
        self.assertEqual(found.facts, {'suy_giam': 30, 'loi_minh': True})

    def test_numbers_of_a_long_talk_are_still_known(self):
        talk = Talk()
        talk.say('nữ 45 tuổi đóng 19 năm lương 7 triệu', bai_tinh='luong_huu', du_kien={'gioi': 'nữ', 'tuoi': 45, 'dong_thang': 228, 'luong': 7_000_000})
        talk.turns += [('cảm ơn', 'Không có gì.')] * 45
        talk.turns = talk.turns[-40:]
        found = talk.say('vậy hưu được nhiêu', ho_so=1, bai_tinh='luong_huu', du_kien={}, full='Tôi là nữ, 45 tuổi, đóng 19 năm, lương 7 triệu đồng. Lương hưu bao nhiêu?')
        self.assertEqual(found.facts, {'gioi': 'nữ', 'tuoi': 45, 'dong_thang': 228, 'luong': 7_000_000})
        self.assertIn('19 năm', found.question)

    def test_files_are_limited(self):
        files = ()
        for index in range(MAX_FILES + 3):
            files = filed(files, Understood('hoi', 'huu_tri', '', [], person=f'người {index}', sum='luong_huu', record={'tuoi': 50}))
        self.assertEqual((len(files), files[-1].person), (MAX_FILES, f'người {MAX_FILES + 2}'))

    def test_income_and_care_of_relatives(self):
        found = read('mẹ 62 tuổi lương hưu 1 triệu lo mai táng', chu_de='tu_tuat', bai_tinh='tu_tuat', nguoi='bố bạn',
                     du_kien={'dong_thang': None, 'than_nhan': [{'nguoi': 'mẹ bạn', 'tuoi': 62, 'thu_nhap': 1_000_000, 'lo_mai_tang': True}, {'nguoi': 'em', 'thu_nhap': 77}]})
        self.assertEqual(found.facts['than_nhan'], [{'nguoi': 'mẹ bạn', 'gioi': 'nữ', 'tuoi': 62, 'thu_nhap': 1_000_000, 'lo_mai_tang': True}, {'nguoi': 'em'}])

    def test_slow_reading_gets_a_second_try_beside_it(self):
        import threading
        import understanding
        calls, free = [], threading.Event()
        quick = model(cau_hoi_doc_lap='Tôi đóng 20 năm thì sao?', bai_tinh='luong_huu', du_kien={'dong_thang': 240})

        def create(**kwargs):
            calls.append(1)
            if len(calls) == 1:
                free.wait(3)
            return quick.chat.completions.create(**kwargs)

        slow = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
        before, understanding.SECOND_TRY_S = understanding.SECOND_TRY_S, 0.05
        try:
            found = understand('đóng 20 năm', [], slow, lambda level: nullcontext(), date(2026, 12, 23))
        finally:
            understanding.SECOND_TRY_S = before
            free.set()
        self.assertEqual((found.facts, len(calls)), ({'dong_thang': 240}, 2))


class HeardTests(unittest.TestCase):
    """Những chỗ Gemini đọc đúng ý mà ghi khác dạng, hoặc bỏ trống điều đã nằm trong câu hỏi."""
    def test_share_written_as_a_fraction(self):
        for value in (80, 0.8, '80%'):
            self.assertEqual(read('thẻ hưởng 80%', chu_de='y_te', bai_tinh='vien_phi', du_kien={'muc_huong': value}).facts, {'muc_huong': 80})
        self.assertEqual(read('suy giảm 31%', chu_de='tai_nan_lao_dong', bai_tinh='tai_nan', du_kien={'suy_giam': 0.31}).facts, {'suy_giam': 31})

    def test_who_pays_is_read_from_the_question(self):
        def payer(words, **facts):
            return read(words, chu_de='tai_nan_lao_dong', bai_tinh='tai_nan', du_kien=facts).facts.get('ben_tra')
        self.assertEqual(payer('Riêng quỹ trả một lần hay hằng tháng?'), 'quy')
        self.assertEqual(payer('Tính đủ hai phần từ quỹ giúp tôi'), 'quy')
        self.assertEqual(payer('Còn khoản công ty trả riêng thì sao?'), 'cong_ty')
        self.assertIsNone(payer('Quỹ trả bao nhiêu và công ty bồi thường bao nhiêu?'))
        self.assertIsNone(payer('Tôi làm công ty, đóng quỹ 8 năm, được bao nhiêu?'))

    def test_patient_share_is_read_from_the_question(self):
        self.assertEqual(read('Mẹ tôi còn tự trả bao nhiêu?', chu_de='y_te', bai_tinh='vien_phi', du_kien={}).facts, {'ben_tra': 'nguoi_benh'})
        self.assertEqual(read('Quỹ trả bao nhiêu?', chu_de='y_te', bai_tinh='vien_phi', du_kien={}).facts, {})

    def test_years_added_to_the_dates(self):
        talk, pension = Talk(), dict(chu_de='huu_tri', bai_tinh='luong_huu')
        talk.say('nữ đóng từ 01/2003 đến 12/2020', **pension, du_kien={'gioi': 'nữ', 'dong_tu': '2003-01', 'dong_den': '2020-12'})
        found = talk.say('Nếu tôi đóng thêm 2 năm nữa thì được bao nhiêu?', ho_so=1, gia_su=True, **pension, du_kien={'dong_den': '2022-12', 'dong_toi_huu': True})
        self.assertEqual(found.facts, {'gioi': 'nữ', 'dong_thang': 240, 'so_voi_thang': 216})

    def test_the_facts_name_the_sum(self):
        # 23/12: đủ mức thẻ và hóa đơn nhưng Gemini để trống bai_tinh, nên lời đáp tự nhẩm ra 1.187.500 đồng.
        found = read('thẻ 95%, viện phí 7 triệu, trong phạm vi 5 triệu', chu_de='y_te', bai_tinh='', du_kien={'muc_huong': 95, 'tong_hoa_don': 7_000_000, 'trong_pham_vi': 5_000_000})
        self.assertEqual(found.sum, 'vien_phi')
        self.assertEqual(read('suy giảm 30%, quỹ trả mấy', chu_de='tai_nan_lao_dong', bai_tinh='', du_kien={'suy_giam': 30}).sum, 'tai_nan')
        self.assertEqual(read('nghỉ 3 ngày chăm con 5 tuổi', chu_de='om_dau', bai_tinh='', du_kien={'tuoi_con': 5, 'ngay_nghi': 3}).sum, 'cham_con')
        self.assertEqual(read('thẻ 80% là gì', chu_de='y_te', bai_tinh='', du_kien={'muc_huong': 80}).sum, '')

    def test_the_file_names_the_sum(self):
        talk = Talk()
        talk.say('thẻ 95%, viện phí 7 triệu, trong phạm vi 5 triệu', chu_de='y_te', bai_tinh='vien_phi', du_kien={'muc_huong': 95, 'tong_hoa_don': 7_000_000, 'trong_pham_vi': 5_000_000})
        found = talk.say('Quay lại lượt khám của tôi, tôi phải tự trả bao nhiêu?', ho_so=1, chu_de='y_te', bai_tinh='', du_kien={})
        self.assertEqual((found.sum, found.facts['muc_huong'], found.facts['ben_tra']), ('vien_phi', 95, 'nguoi_benh'))
        # Hỏi thủ tục thì vẫn để luật trả lời.
        self.assertEqual(talk.say('Thế tôi nộp giấy đó ở đâu?', ho_so=1, chu_de='y_te', bai_tinh='', du_kien={}).sum, '')
        self.assertEqual(read('bé đủ 7 tuổi còn được nghỉ chăm ốm không', chu_de='om_dau', bai_tinh='', du_kien={'tuoi_con': 7}).sum, 'cham_con')

    def test_why_and_total_are_read_from_the_question(self):
        talk = Talk()
        talk.say('thẻ tôi 95%, viện phí 7 triệu', chu_de='y_te', bai_tinh='vien_phi', du_kien={'muc_huong': 95, 'tong_hoa_don': 7_000_000})
        talk.say('mẹ tôi cấp cứu, thẻ 80%', nguoi='mẹ bạn', chu_de='y_te', bai_tinh='vien_phi', du_kien={'muc_huong': 80, 'vien': 'cap_cuu'})
        for number in (0, 1):
            found = talk.say('Vì sao cách tính của tôi và mẹ khác nhau?', ho_so=number, chu_de='y_te', bai_tinh='', y_hoi=[], du_kien={})
            self.assertEqual((found.sum, found.asks[0], found.other and found.other.person), ('vien_phi', 'vi_sao', 'mẹ bạn'))
        talk, child = Talk(), dict(chu_de='om_dau', bai_tinh='cham_con')
        talk.say('tôi nghỉ 3 giờ chăm con 5 tuổi, lương 9,6 triệu', **child, du_kien={'luong': 9_600_000, 'tuoi_con': 5, 'gio_nghi': [3]})
        talk.say('vợ tôi nghỉ 2 ngày, lương 12 triệu', nguoi='vợ bạn', ho_so=1, **child, du_kien={'luong': 12_000_000, 'ngay_nghi': 2})
        found = talk.say('Cộng riêng tiền chăm con của hai vợ chồng tôi là bao nhiêu?', ho_so=1, **child, y_hoi=['tien'], du_kien={})
        self.assertEqual((found.facts['gio_nghi'], found.other and found.other.facts['ngay_nghi']), ([3], 2))

    def test_a_neighbouring_question_is_not_forced_into_the_sum(self):
        # 23/12: "thai 9 tuần bị sảy" từng ra "nghỉ 6 tháng" vì Gemini xếp vào bài sinh con.
        for sum_, topic, words in (
                ('thai_san', 'thai_san', 'thai 9 tuần bị sảy thì được nghỉ mấy ngày'), ('thai_san', 'thai_san', 'thai 15 tuần phải bỏ theo chỉ định thì nghỉ mấy ngày'),
                ('thai_san', 'thai_san', 'lương 12 triệu đi khám thai một ngày được trả bao nhiêu'), ('thai_san', 'thai_san', 'muốn đi làm lại khi con được 3 tháng rưỡi thì được không'),
                ('bi_duoi', 'khac', 'làm vỡ 2 cái ly, chủ trừ nguyên tháng lương 5 triệu, đòi lại được không'),
                ('that_nghiep', 'that_nghiep', 'đang lãnh tháng thứ 2 thì có việc mới, mấy tháng chưa lãnh có mất không'),
                ('luong_huu', 'huu_tri', 'đi bộ đội 3 năm, thời gian bộ đội có được tính hưu không'), ('luong_huu', 'huu_tri', 'mới đóng 12 năm thì có mua thêm cho đủ được không'),
                ('thai_san', 'thai_san', 'nhận con nuôi 8 tháng tuổi có được chế độ thai sản không'), ('muc_dong', 'khac', 'tiền ăn trưa 730 nghìn có tính vào lương đóng bảo hiểm không'),
                ('muc_dong', 'tu_nguyen', 'thu nhập 20 triệu thì đóng tự nguyện cao nhất bao nhiêu'), ('luong_huu', 'huu_tri', 'đủ tuổi mà mới đóng 13 năm thì làm sao có lương hưu'),
                ('that_nghiep', 'that_nghiep', 'đang hưởng thất nghiệp mà đi làm lại 1 tháng rồi nghỉ có hưởng tiếp không'), ('cham_con', 'om_dau', 'hai đứa cùng sốt, nghỉ 2 ngày có được tính 4 ngày không'),
                ('tu_tuat', 'tu_tuat', 'bố đóng 14 năm 8 tháng thì mất, gia đình đóng bù để có tuất hằng tháng được không'), ('muc_dong', 'khac', 'bán thời gian lĩnh 2 triệu thì có phải đóng bảo hiểm xã hội không'), ('cham_con', 'om_dau', 'con ốm đã nghỉ hết 20 ngày thì nghỉ thêm có lương không')):
            self.assertEqual(read(words, chu_de=topic, bai_tinh=sum_, du_kien={}).sum, '', words)
        for sum_, topic, words in (('thai_san', 'thai_san', 'vợ tôi đi làm lại từ 05/2026, sinh 12/2026 thì đủ điều kiện chưa'), ('muc_dong', 'khac', 'lương 5 triệu phải đóng bao nhiêu'),
                                   ('luong_huu', 'huu_tri', 'tôi đóng thêm 2 năm nữa thì được bao nhiêu')):
            self.assertEqual(read(words, chu_de=topic, bai_tinh=sum_, du_kien={}).sum, sum_, words)

    def test_company_share_is_read_from_the_question(self):
        self.assertEqual(read('lương 25 triệu thì công ty đóng bảo hiểm cho tôi bao nhiêu', bai_tinh='muc_dong', du_kien={'luong': 25_000_000}).facts['ben_dong'], 'cong_ty')

    def test_salary_follows_the_person(self):
        talk = Talk()
        talk.say('tôi nghỉ chăm con 6 tuổi 3 ngày, lương 7,2 triệu', chu_de='om_dau', bai_tinh='cham_con', du_kien={'tuoi_con': 6, 'ngay_nghi': 3, 'luong': 7_200_000})
        found = talk.say('tuần sau tôi ốm 4 ngày', ho_so=1, chu_de='om_dau', bai_tinh='nghi_om', du_kien={'ngay_nghi': 4})
        self.assertEqual(found.facts, {'luong': 7_200_000, 'ngay_nghi': 4})

    def test_whole_days_beside_hours(self):
        found = read('nghỉ 2 ngày trọn, thêm 2 giờ và 3 giờ ở hai ngày khác', chu_de='om_dau', bai_tinh='cham_con', du_kien={'ngay_nghi': 2, 'gio_nghi': [2, 3]})
        self.assertEqual(found.facts, {'ngay_nghi': 2, 'gio_nghi': [2, 3]})
        found = read('nghỉ 3 giờ thứ hai, 4 giờ thứ ba', chu_de='om_dau', bai_tinh='cham_con', du_kien={'ngay_nghi': 2, 'gio_nghi': [3, 4]})
        self.assertEqual(found.facts, {'gio_nghi': [3, 4]})

    def test_a_second_death_has_its_own_file(self):
        talk, dead = Talk(), dict(chu_de='tu_tuat', bai_tinh='tu_tuat')
        talk.say('bố đang hưởng lương hưu mất, mẹ lo mai táng', nguoi='bố bạn', **dead, du_kien={'da_huu': True, 'than_nhan': [{'nguoi': 'mẹ bạn', 'lo_mai_tang': True}]})
        found = talk.say('mẹ tôi cũng mất, mới đóng bắt buộc 8 tháng', nguoi='mẹ bạn', **dead, du_kien={'dong_thang': 8, 'loai_dong': 'bat_buoc'})
        self.assertEqual((found.person, found.facts.get('da_huu'), len(talk.files)), ('mẹ bạn', None, 2))

    def test_new_end_closes_the_last_spell(self):
        talk = Talk()
        spells = [{'tu': '2025-10', 'den': '2025-11'}, {'tu': '2026-05'}]
        talk.say('đóng 10/2025 đến 11/2025, đóng lại từ 05/2026, sinh 10/12/2026', **FileTests.BIRTH, du_kien={'gioi': 'nữ', 'sinh_con': '2026-12-10', 'cac_dot': spells})
        found = talk.say('à tháng cuối tôi đóng là 08/2026', ho_so=1, **FileTests.BIRTH, du_kien={'dong_den': '2026-08'})
        self.assertEqual(found.facts['cac_dot'], [{'tu': '2025-10', 'den': '2025-11'}, {'tu': '2026-05', 'den': '2026-08'}])
        self.assertNotIn('dong_den', found.facts)

    def test_relation_tells_the_gender(self):
        found = read('mẹ 62 tuổi', chu_de='tu_tuat', bai_tinh='tu_tuat', nguoi='bố bạn', du_kien={'than_nhan': [{'nguoi': 'mẹ bạn', 'quan_he': 'vợ', 'tuoi': 62}]})
        self.assertEqual(found.facts['than_nhan'], [{'nguoi': 'mẹ bạn', 'quan_he': 'vo_chong', 'gioi': 'nữ', 'tuoi': 62}])

    def test_the_dead_person_is_never_the_relative(self):
        dead = dict(chu_de='tu_tuat', bai_tinh='tu_tuat')
        for name in ('mẹ bạn', 'bạn'):
            talk = Talk()
            talk.say('bố mất 11/2026, đóng 16 năm, mẹ lo mai táng', xay_ra='2026-11', nguoi='bố bạn', **dead,
                     du_kien={'dong_thang': 192, 'than_nhan': [{'nguoi': 'mẹ bạn', 'lo_mai_tang': True}]})
            found = talk.say('mẹ còn nhận được mai táng không', ho_so=1, nguoi=name, **dead, du_kien={})
            self.assertEqual((found.person, found.facts['dong_thang'], found.happened, len(talk.files)), ('bố bạn', 192, '2026-11', 1))

    def test_same_person_same_matter_without_a_number(self):
        talk, bill = Talk(), dict(chu_de='y_te', bai_tinh='vien_phi')
        talk.say('thẻ tôi 95%, viện phí 7 triệu', **bill, du_kien={'muc_huong': 95, 'tong_hoa_don': 7_000_000})
        talk.say('mẹ tôi cấp cứu, thẻ 80%', nguoi='mẹ bạn', **bill, du_kien={'muc_huong': 80, 'vien': 'cap_cuu'})
        found = talk.say('Vì sao cách tính của tôi và mẹ khác nhau?', bai_tinh='vien_phi', chu_de='vien_phi', y_hoi=['vi_sao'], du_kien={})
        self.assertEqual((found.topic, found.facts['muc_huong'], found.other.person, found.other.facts['vien']), ('y_te', 95, 'mẹ bạn', 'cap_cuu'))
        # Số khác hẳn mà Gemini không nối vào hồ sơ nào thì là chuyện mới.
        self.assertEqual(talk.say('thẻ 100% thì sao', **bill, du_kien={'muc_huong': 100}).facts, {'muc_huong': 100})


if __name__ == '__main__':
    unittest.main()
