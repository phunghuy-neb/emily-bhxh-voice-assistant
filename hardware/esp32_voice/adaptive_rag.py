"""Choose retrieval size and thinking level without importing the RAG backend."""
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
import logging
import os
import threading
from contextlib import nullcontext
from contextvars import copy_context
import re
import time
from dataclasses import dataclass, replace
from datetime import date

from answer_shape import clear_lead, drop_offer, result_first, right_marks
from complete_stream import heard_before, question_started, watch_text
from context_select import complete_short_articles, diversify, drop_voluntary_twins
from law_sheet import is_form
from doc_names import document_name, name_sources
from benefit_facts import (
    contribution_fact, disability_pension_fact, early_cut_fact, pension_average_fact, pension_rate_fact,
    pension_rate_rule_fact, pension_shortfall_fact, survivor_fact, voluntary_contribution_fact,
    voluntary_maternity_fact, voluntary_support_fact, withdraw_once_fact,
)
from bhyt_facts import (buys_own_card, child_card_fact, bhyt_forgot_card_fact, bhyt_multi_group_fact, bhyt_payer_fact, bhyt_rate_fact,
                        bhyt_self_referral_fact, bhyt_emergency_fact, bhyt_household_fact, bhyt_two_cards_fact, own_fault_crash_fact, private_clinic_fact, student_household_fact)
from conversation_memory import ConversationMemory
from maternity_facts import (birth_grant_fact, about_the_wife, adoption_fact, early_return_fact, father_leave_fact, infertility_fact, maternity_contribution_fact, maternity_eligibility_fact, maternity_recovery_fact, miscarriage_fact, split_couple,
                             mother_leave_fact, quit_before_birth_fact, short_of_six_months_fact, antenatal_visit_fact, sick_newborn_fact)
from participant_facts import (business_owner_with_contract_fact, commune_part_time_rate_fact, employer_any_size_fact, late_payment_fact, two_employers_fact, unpaid_by_employer_fact,
                               both_schemes_fact, evasion_fact, low_declared_pay_fact, part_time_fact, short_contract_fact,
                               unit_info_change_fact, unpaid_manager_rate_fact, voluntary_eligibility_fact,
                               voluntary_regimes_fact)
from number_check import drop_strange, strange_numbers
from query_router import ASKS_FIGURE, classify, expand_terms
from question_text import merge_follow_up, plain_wording
from understanding import Understood, filed, understand
from case_rules import case_answer, cited, fits, follow_on
from draft_check import MOST_WORDS, drafty, final_part, marked
from intents import talk_reply
from people import said_in_full, short_reply, told_only, with_known
from adaptive_prompt import FACT_HEADER, reader_wording
from case_facts import (couple_rate_fact, grown_children_fact, illness_not_accident_fact, job_found_fact, lapsed_jobless_fact, low_pension_fact,
                        missed_job_report_fact, return_book_fact, state_card_pupil_fact, surrogate_fact)
from asked_life import split_people, told_for
from asked_work import pension_verdict
from asked_daily import daily_rule_fact
from asked_rules import asked_rule_fact
from basic_rules import basic_rule_fact
from everyday_facts import (extra_years_fact, hospital_bill_fact, ill_on_unpaid_leave_fact, keep_paying_fact, replaced_card_fact, sick_note_days_fact, tenants_household_fact,
                            two_short_jobs_fact, young_child_card_fact)
from case_facts import (jobless_but_leaving_fact, leaving_month_fact, lost_book_fact, prisoner_pension_fact, survivor_age_fact, unpaid_leave_fact, wait_or_withdraw_fact, worker_left_fact,
                        working_pensioner_fact)
from accident_facts import accident_death_fact, accident_payer_fact, accident_recovery_fact, drunk_accident_fact, work_accident_fact
from article_numbers import numbered
from refusal import REFUSAL_TEXT, is_refusal
from rephrase import is_rephrase_request, rephrase
from retirement_age import asks_when, retirement_fact
from sickness_facts import sickness_rate_fact, sickness_recovery_fact
from social_pension_fact import social_pension_fact
from unemployment_fact import unemployment_fact

UNREAD_TEXT = 'Hệ thống đang chậm nên mình chưa đọc kịp câu này. Bạn gửi lại giúp mình nhé, các số liệu bạn đã kể mình vẫn giữ.'
MAX_RECORDS = 200
# FINAL_TOP_K là số đoạn cơ sở. Hỏi tiếp và suy luận lấy thêm ba đoạn, thử lại lấy thêm năm đoạn.
FINAL_TOP_K = int(os.environ.get('FINAL_TOP_K', '5'))
if FINAL_TOP_K < 1:
    raise ValueError('FINAL_TOP_K phải lớn hơn 0')
K_BY_KIND = {'lookup': FINAL_TOP_K, 'reasoning': FINAL_TOP_K + 3, 'follow_up': FINAL_TOP_K + 3}
THINKING_BY_KIND = {'lookup': 'minimal', 'reasoning': 'low', 'follow_up': 'low'}
RETRIEVE_TOP_K = 16
# Câu đủ nghĩa và một cách nói theo chữ của luật.
MAX_QUERIES = 2
RETRY_MIN_SCORE = 0.5
RETRY_K = FINAL_TOP_K + 5
# Bộ giải chạy cùng lúc với bước đọc câu hỏi, chờ thêm tối đa chừng này giây sau khi tra luật xong.
SOLVE_S = 15
SOLVE_K = 8
BIT_LONG = 160  # Quá mức một chút mà không dính bản nháp thì đọc luôn, viết lại vừa chậm vừa hay mất căn cứ.
# Bộ giải đọc trọn Điều vừa; câu hỏi chung ("ai được", "gồm những gì") đọc trọn cả Điều dài, vì thiếu một khoản là đáp sai người:
# Điều 2 Luật 41/2024 dài 8.600 ký tự, Điều 12 Luật BHYT 9.100, Điều 23 có 14 đoạn.
SUM_ARTICLES = {'max_article_chars': 4000, 'budget': 9000, 'min_present': 1}
WHOLE_ARTICLES = {'max_article_chars': 9500, 'budget': 14000, 'min_present': 1, 'max_article_chunks': 16}
# Câu có số liệu thì gần như luôn do bộ giải trả lời: đợi nó chừng này giây rồi mới tốn lượt Gemini để đọc câu theo lối cũ.
READ_LATER_S = 5
_ADDING = re.compile(r'\b(?:cộng|tổng|gộp|gom)\b', re.I)
_SOLVERS = ThreadPoolExecutor(max_workers=4, thread_name_prefix='solve')
_READERS = ThreadPoolExecutor(max_workers=4, thread_name_prefix='read')
RETRY_THINKING = 'medium'
LOG = logging.getLogger('astrobot.adaptive')
CONTEXT_LOG = logging.getLogger('astrobot.context')
# Câu generation.py trả khi Gemini lỗi: không phải câu trả lời, không lưu vào hội thoại.
SYSTEM_ERROR_PREFIX = 'Xin lỗi, hệ thống đang gặp sự cố'
# 22/5.280 câu trả lời đã lưu (28–29/11) vẫn nhắc tên mục này dù lời nhắc cấm: "Theo dữ kiện tính sẵn, ...",
# "Như vậy, theo dữ kiện tính sẵn theo luật, ...", "... 57 tuổi theo dữ kiện tính sẵn.". Câu trả lời đã ghép trọn
# trước khi chuyển đi (complete_stream) nên bỏ cụm này bằng mã.
_LABEL = (r'(?:phần\s+|mục\s+)?\[?\s*(?:phần\s+|các\s+)?dữ (?:kiện|liệu)\s+(?:đã\s+)?tính sẵn(?:\s+theo luật)?\s*\]?'
          r'(?:\s+(?:trong ngữ cảnh|dựa trên [^,.;]{1,40}))?')
_LABEL_SENTENCE = re.compile(r'(?:^|(?<=[.!?]))\s*(?:căn cứ\s+)?theo\s+' + _LABEL + r'\s*[.!?]', re.I)
_LABEL_LEAD = re.compile(r'(?:căn cứ\s+)?theo\s+(?:(?:các\s+)?quy định\s+(?:tại|trong|của|ở)\s+)?' + _LABEL + r'\s*,\s*', re.I)
# "Theo dữ kiện tính sẵn theo Luật Bảo hiểm xã hội số 41, ..." (k1_03 23/12): bỏ nhãn, giữ tên luật.
_LABEL_BEFORE_LAW = re.compile(r'(?<=theo )(?:phần\s+|mục\s+|các\s+)?dữ (?:kiện|liệu)\s+(?:đã\s+)?tính sẵn\s+(?:theo\s+(?:luật\s+(?:của|tại)\s+)?|(?:của|tại)\s+)(?=(?:Bộ luật|Luật|Nghị định|Thông tư|Quyết định)\s+\w|(?:điểm|khoản|Điều)\s)', re.I)
# "Dữ kiện tính sẵn cho thấy 3 năm 5 tháng ... cho ra kết quả này." (TT11 23/12).
_LABEL_SHOWS = re.compile(_LABEL + r'\s+(?:cho thấy|cho biết|nêu|ghi)(?:\s+rằng)?\s+', re.I)
# "Theo điểm e [DỮ KIỆN TÍNH SẴN THEO LUẬT] Văn bản hợp nhất số 40, mức hưởng…" (trang chat 23/12): nhãn chen vào
# giữa căn cứ thì căn cứ ấy không còn nói Điều nào, bỏ cả cụm.
_HEADING = r'\(?\[\s*dữ kiện tính sẵn[^\]]*\]\)?'
_HEADING_IN_BASIS = re.compile(r'(?:(?<=[.!?] )|^)(?:căn cứ\s+)?theo [^,.!?\[]*' + _HEADING + r'[^,.!?]*,\s*(?:văn bản hợp nhất[^,.!?]*,\s*)?(\w)', re.I)
_HEADING_LEFT = re.compile(r'(^|[.!?]\s+)?' + _HEADING + r'\s*(\w)?', re.I)
_LABEL_TAIL = re.compile(r'\s*,?\s+theo\s+' + _LABEL + r'(?=\s*[.,;!?])', re.I)


def extract_turn(*args, **kwargs):
    # Legacy có thể được đóng gói và chạy độc lập với bảng chính sách.
    from legal_calc.extract import extract_turn as extract
    return extract(*args, **kwargs)


def _in_background(function, *args, **kwargs):
    """Chạy ở luồng riêng, không xếp hàng: extract_turn tự giới hạn số lượt gọi và hạn chờ."""
    future = Future()

    def run():
        try:
            future.set_result(function(*args, **kwargs))
        except BaseException as exc:
            future.set_exception(exc)

    threading.Thread(target=run, name='calc-extract', daemon=True).start()
    return future


def drop_fact_label(answer: str) -> str:
    """Bỏ cụm nhắc tên mục dữ kiện tính sẵn khỏi câu trả lời; viết hoa lại chữ đầu câu nếu cụm đứng đầu câu."""
    text = _LABEL_SENTENCE.sub('', _LABEL_BEFORE_LAW.sub('', answer))

    pieces, last = [], 0
    for match in sorted([*_LABEL_LEAD.finditer(text), *_LABEL_SHOWS.finditer(text)], key=re.Match.start):
        pieces.append(text[last:match.start()])
        before = text[:match.start()].rstrip()
        last = match.end()
        if not before or before[-1] in '.!?':
            # Cụm đứng đầu câu: viết hoa chữ kế tiếp.
            pieces.append(text[last:last + 1].upper())
            last += 1
    pieces.append(text[last:])
    text = ''.join(pieces)
    text = _HEADING_IN_BASIS.sub(lambda match: match[1].upper(), _LABEL_TAIL.sub('', text))
    text = _HEADING_LEFT.sub(lambda match: (match[1] or '') + ((match[2] or '').upper() if match[1] is not None else match[2] or ''), text)
    return re.sub(r'\s+(?=[.,;!?])', '', text).strip()


def one_paragraph(answer: str) -> str:
    """Gemini có lúc xuống dòng sau mỗi câu; robot đọc liền và các bước sau tách câu theo khoảng trắng."""
    # "75%" rồi xuống dòng "Theo khoản 2 ...": thiếu dấu chấm thì hai câu dính nhau (M01, 23/12).
    # "mức bình quân tiền lương.3 năm 5 tháng" (TT11 23/12): thiếu khoảng trắng sau dấu chấm.
    answer = re.sub(r'(?<=[^\W\d_])\.(?=\d)', '. ', answer)
    # "tối đa 10 tuổi.Tuổi nghỉ hưu ..." (demo 23/12); "TP.HCM" có chữ hoa đứng trước nên giữ nguyên.
    answer = re.sub(r'([\w%])\.(?=(\w))', lambda match: match[0] + ' ' if match[2].isupper() and not match[1].isupper() else match[0], answer)
    return ' '.join(re.sub(r'(?<=[\w%])[ \t]*\n+(?=\s*(?:Theo|Cũng theo|Bạn|Mức|Căn cứ)\b)', '. ', answer).split())


_FACT_LAW = re.compile(r'^Theo ((?:(?!, (?:người|lao động|mức|tuổi|đóng|tuất)).){5,140}?(?:QH\d+|VPQH|NĐ-CP|TT-B\w+|QĐ-(?:BHXH|TTg))),')


_NAMED_LAW = re.compile(r'\bĐiều \d|\bsố \d+/')
_VAGUE_BASIS = re.compile(r'^Theo (?:quy định|luật)(?: hiện hành| của (?:pháp )?luật)?, ', re.I)
_RESULT_VALUE = re.compile(r'(?<![\d.,])(?:\d{1,3}(?:\.\d{3})+ đồng|\d+(?:,\d+)?%)')
_ARTICLE = re.compile(r'\bĐiều \d+')


def _retells(result: str, fact: str) -> bool:
    """Quá nửa số chữ của câu kết quả nằm trong dữ kiện, và có ít nhất một con số hay ba chữ chung."""
    said = {word for word in _WORD.findall(result.lower()) if len(word) > 1} - {'bạn', 'được', 'có', 'không', 'theo'}
    same = said & set(_WORD.findall(fact.lower()))
    return len(same) * 2 >= len(said) and (len(same) >= 3 or any(word[0].isdigit() for word in same))


def with_basis(answer: str, facts: list[str]) -> str:
    """Nói lại dữ kiện mà quên căn cứ, hoặc chỉ nói "theo quy định", thì thêm điều luật của dữ kiện đó."""
    law = _FACT_LAW.match(facts[0]) if facts else None
    result, *rest = _SENTENCE_BREAK.split(answer)
    if not law or _NAMED_LAW.search(answer) or result.endswith('?') or not _retells(result, facts[0]):
        return answer
    if not rest or rest[0].endswith('?'):
        return ' '.join([f"{result.rstrip('.')}, theo {law[1]}.", *rest])
    reason = _VAGUE_BASIS.sub('', rest[0])
    return ' '.join([result, f'Theo {law[1]}, {reason[0].lower()}{reason[1:]}', *rest[1:]])


def right_basis(answer: str, facts: list[str]) -> str:
    """Hai câu đầu nói đúng số tiền, tỷ lệ của một dữ kiện mà dẫn điều khác thì thay bằng điều luật của dữ kiện đó.

    Chỉ sửa khi dữ kiện dẫn đúng một điều, để không lấy điều luật mở đầu cho một con số thuộc điều khác (k5 U02).
    """
    start = 0
    if not answer.startswith('Theo ') and (end := _SENTENCE_BREAK.search(answer)):
        start = end.end()
    opening = _FACT_LAW.match(answer[start:])
    if not opening:
        return answer
    result, reason = answer[:start], answer[start + opening.end():]
    values = _RESULT_VALUE.findall(f'{result} {_SENTENCE_BREAK.split(reason, maxsplit=1)[0]}')
    cited = set(_ARTICLE.findall(opening[1]))
    sources = [fact for fact in facts if any(re.search(rf'(?<![\d.,]){re.escape(value)}', fact) for value in values)]
    if not cited or not sources or any(cited & set(_ARTICLE.findall(fact)) for fact in sources):
        return answer
    law = _FACT_LAW.match(sources[0])
    if not law or len(set(_ARTICLE.findall(sources[0]))) != 1:
        return answer
    return f'{result}Theo {law[1]},{reason}'


_CLAUSE_OF = re.compile(r'((?:khoản \d+ )Điều \d+) ((?:Bộ luật|Luật|Nghị định|Thông tư|Quyết định)\b[^,.;]*?số \d[\w/-]+)')


def right_document(answer: str, facts: list[str]) -> str:
    """Đúng khoản, Điều của dữ kiện mà ghép nhầm tên văn bản (k3_38 23/12: khoản 1 Điều 39 của Nghị định 374 thay vì Luật Việc làm)."""
    named = {}
    for clause, document in (pair for fact in facts for pair in _CLAUSE_OF.findall(fact)):
        named.setdefault(clause, set()).add(document)
    first = _CLAUSE_OF.search(answer)
    ours = named.get(first[1], set()) if first else set()
    if len(ours) != 1 or first[2] in ours or any(first[2] in fact for fact in facts):
        return answer
    return f'{answer[:first.start(2)]}{ours.pop()}{answer[first.end(2):]}'


_SENTENCE_BREAK = re.compile(r'(?<=[.?!])\s+')


_RELATIVE = re.compile(r'\b(?:mẹ|má|bố|ba|cha|vợ|chồng|anh|chị|ông|bà|cô|chú|bác|dì|cậu|con|cháu|bạn|em (?:tôi|mình|tui|trai|gái)|người)\b', re.I)


_VERDICT = re.compile(r'(?:có thể (?:được|có)?|có|không(?: đúng| mất| phải trả)?|chưa(?: được| đủ| thể)?|được)(?=[,. ])', re.I)


# Lượt chỉ kể hoàn cảnh, chưa hỏi gì: "tôi nam đóng 18 năm, bình quân 10 triệu" (t1 T01).
_ASKS = re.compile(r'\?|\b(?:bao nhiêu|bao lâu|bao giờ|khi nào|mấy|gì|nào|không|chưa|sao|đâu|hỏi)\b', re.I)


def direct_answer(question: str, facts: list[str]) -> str | None:
    """Kết quả của quy định trả lời đúng điều được hỏi, kèm căn cứ; None nếu dữ kiện chỉ liên quan chứ không trả lời thẳng."""
    plain = plain_wording(question)
    asked = next((fact for fact in facts if fact in (asked_rule_fact(plain), daily_rule_fact(plain), low_declared_pay_fact(plain))), None)
    if not asked or not (law := _FACT_LAW.match(asked)):
        return None
    first, *rest = _SENTENCE_BREAK.split(asked.partition('Như vậy, ')[2].strip())
    return ' '.join([f'{first[0].upper()}{first[1:]}', *rest[:2], f'Căn cứ là {law[1]}.'])


def _given_facts(post_result) -> list[str]:
    """Các dữ kiện tính sẵn đã đưa vào ngữ cảnh của lượt này."""
    context = getattr(post_result, 'context_string', '') or ''
    if not context.startswith(FACT_HEADER):
        return []
    return context[len(FACT_HEADER):].partition('\n\n')[0].strip().split('\n')


@dataclass
class Plan:
    kind: str
    queries: list[str]
    final_k: int
    thinking: str
    retried: bool = False


def clause_label(khoan: str) -> str:
    """Payload "khoan" là đầu khoản ("2. Tuổi nghỉ hưu ..."); nguồn chỉ cần "khoản 2"."""
    match = re.match(r'\s*(?:khoản\s+)?(\d+)\s*\.?(?:\s|$)', khoan, flags=re.IGNORECASE)
    return f'khoản {match.group(1)}' if match else ''


# Câu trả lời đầy đủ luôn dẫn khoản hoặc Điều.
_CITED = re.compile(r'\b(?:khoản|Điều) \d', re.I)

_WORD = re.compile(r'\w+(?:[.,]\d+)*%?')
# Khác một trong các chữ này là khác ý, dù phần còn lại giống hệt.
_MATTERS = re.compile(r'không|chưa|chẳng|nam|nữ|vợ|chồng|bố|ba|cha|mẹ|trừ|nếu|công|quỹ|trước|sau|điều|khoản|điểm|.*\d.*', re.I)


def drop_repeats(answer: str) -> str:
    """Bỏ câu chỉ nói lại câu khác (X08, W05 23/12: câu chèn thêm trùng ý với câu Gemini đã nói)."""
    sentences = _SENTENCE_BREAK.split(answer.strip())
    words = [{word.lower() for word in _WORD.findall(sentence)} for sentence in sentences]
    kept = list(range(len(sentences)))
    for index in range(len(sentences) - 1, 0, -1):
        mine = words[index]
        if sentences[index].endswith('?') or len(mine) < 6:
            continue
        for other in kept:
            rest = mine - words[other]
            if other != index and len(rest) <= len(mine) * .15 and not any(_MATTERS.fullmatch(word) for word in rest):
                kept.remove(index)
                break
    return ' '.join(sentences[index] for index in kept)


def said_by_fact(facts: list[str]) -> str:
    """Gemini hỏng hẳn: đọc kết quả của dữ kiện sát câu hỏi nhất kèm căn cứ, thay cho lời xin lỗi."""
    for fact in facts:
        law, result = _FACT_LAW.match(fact), fact.partition('Như vậy, ')[2].strip()
        if law and result:
            said = ' '.join(_SENTENCE_BREAK.split(result)[:2])
            return f'{said[0].upper()}{said[1:]} Căn cứ là {law[1]}.'
    return ''


_LONG_MONEY = re.compile(r'(?<![\d.,/])\d{4,}(?= (?:đồng|đ)\b)')


def in_shape(answer: str, question: str = '') -> str:
    """Kết quả đứng trước căn cứ, không nói lại một ý, không còn lời mời hỏi thêm; số tiền có dấu chấm nghìn."""
    answer = _LONG_MONEY.sub(lambda found: f'{int(found[0]):,}'.replace(',', '.'), answer)
    return clear_lead(drop_repeats(result_first(drop_offer(right_marks(answer, question)))), question)


class AdaptiveRAG:
    def __init__(self, pre, retriever, post, generator, assemble_context, thinking_ctx,
                 memory: ConversationMemory = None, llm=None, today=date.today,
                 local_lock=None, retrieve_top_k: int = RETRIEVE_TOP_K, calc_mode='legacy', article_chunks=None, solver=None):
        self.pre = pre
        self.retriever = retriever
        self.post = post
        self.generator = generator
        self.assemble_context = assemble_context
        self.thinking_ctx = thinking_ctx
        self.memory = memory if memory is not None else ConversationMemory()
        self.llm = llm
        # Bộ giải đọc cả cuộc trò chuyện rồi viết phép tính (``solver.solve``); None là không dùng.
        self.solver = solver
        self.today = today
        if calc_mode not in ('legacy', 'off', 'on'):
            raise ValueError('LEGAL_CALC_MODE phải là legacy, off hoặc on')
        self.calc_mode = calc_mode
        # Embedding, BM25 và reranker dùng chung một tokenizer/GPU: chỉ một luồng chạy cùng lúc.
        # Gọi Gemini nằm ngoài khóa để người hỏi sau không phải chờ câu trả lời của người trước.
        self.local_lock = local_lock if local_lock is not None else nullcontext()
        self.retrieve_top_k = retrieve_top_k
        # Lấy mọi đoạn cùng Điều (bên gọi truyền vào, để mô-đun này không phải nạp phần tìm tài liệu).
        self.article_chunks = article_chunks
        # Nguồn của câu trả lời gần nhất, riêng từng luồng (mỗi yêu cầu HTTP một luồng).
        self._local = threading.local()
        self._records = {}  # Hồ sơ từng người, từng chuyện của mỗi phiên.
        self.secondary_top_k = max(1, retrieve_top_k // 2)

    @property
    def last_plan(self):
        return getattr(self, '_last_plan', None)

    @last_plan.setter
    def last_plan(self, plan):
        self._local.plan = self._last_plan = plan

    @property
    def request_plan(self):
        return getattr(self._local, 'plan', None)

    def plan(self, question: str, searches=()) -> Plan:
        """``question`` đã đủ nghĩa khi đứng một mình."""
        kind = classify(question, False)
        plan = Plan(kind, list(dict.fromkeys([expand_terms(question), *searches]))[:MAX_QUERIES], K_BY_KIND[kind], THINKING_BY_KIND[kind])
        CONTEXT_LOG.info('Plan kind=%s retrieve_top_k=%s final_k=%s', kind, self.retrieve_top_k, plan.final_k)
        self.last_plan = plan
        return plan

    def _retrieve(self, queries: list[str], final_k: int, for_sums: bool = False, whole: bool = False):
        with self.local_lock:
            return self._retrieve_locked(queries, final_k, for_sums, whole)

    def _retrieve_locked(self, queries: list[str], final_k: int, for_sums: bool = False, whole: bool = False):
        """``for_sums``: bộ giải cần mức, trần và điều kiện nên bỏ biểu mẫu, giấy tờ và đọc trọn từng Điều.
        ``whole``: câu hỏi chung cần đủ các khoản của Điều, giữ cả giấy tờ."""
        first_result = None
        merged = {}
        for index, query in enumerate(queries[:MAX_QUERIES]):
            pr_result = self.pre.run(query=query, use_hyde=False, use_expand=False)
            ret_result = self.retriever.retrieve(
                pr_result=pr_result, top_k=self.retrieve_top_k if index == 0 else self.secondary_top_k,
            )
            if first_result is None:
                first_result = ret_result
            for chunk in ret_result.chunks:
                previous = merged.get(chunk.chunk_id)
                if previous is None or chunk.rerank_score > previous.rerank_score:
                    merged[chunk.chunk_id] = chunk
        if for_sums:
            articles = {key: chunk for key, chunk in merged.items() if not is_form(getattr(chunk, 'dieu', ''))}
            merged = articles or merged
        if not merged:
            return None
        chunks = sorted(merged.values(), key=lambda chunk: chunk.rerank_score, reverse=True)
        ret_result = replace(first_result, chunks=chunks, n_returned=len(chunks), query=queries[0])
        result = self.post.process(ret_result=ret_result, final_top_k=final_k * 2)
        chunks = complete_short_articles(
            diversify(drop_voluntary_twins(result.chunks, queries), final_k, queries[0]), self.article_chunks,
            **(SUM_ARTICLES if for_sums else WHOLE_ARTICLES if whole else {}))
        chunks = [numbered(chunk) for chunk in chunks]
        # Ghi các đoạn thực sự gửi Gemini (văn bản | Điều | đầu đoạn) để biết lỗi do tìm tài liệu hay do Gemini chọn sai.
        # Logger riêng: không lẫn vào log "astrobot.adaptive" mà test thử lại đang đếm.
        for index, chunk in enumerate(chunks, 1):
            original = getattr(chunk, 'original', chunk)
            head = ' '.join((getattr(chunk, 'final_text', '') or getattr(original, 'raw_text', '') or '').split())
            CONTEXT_LOG.info('[CTX] %d. %s | %s | %.3f | %s', index,
                             document_name(getattr(original, 'source_file', '') or ''),
                             (getattr(original, 'dieu', '') or '')[:70], getattr(original, 'rerank_score', 0.0),
                             head[:160])
        return replace(
            result, chunks=chunks, n_output=len(chunks),
            context_string=name_sources(self.assemble_context(chunks=chunks, query=result.query)),
        )

    def _add_facts(self, post_result, texts: list[str]):
        """Đưa dữ kiện tính sẵn của câu đầu tiên có dữ kiện lên đầu ngữ cảnh."""
        for text in texts:
            facts = self._facts(text)
            if facts:
                return replace(post_result, context_string=f'{FACT_HEADER}\n' + '\n'.join(facts) + f'\n\n{post_result.context_string}')
        return post_result

    def _facts(self, text: str) -> list[str]:
        return [fact for _, fact in self._fact_slots(text) if fact]

    def _fact_slots(self, text: str) -> list[tuple[object, str | None]]:
        """Từng dữ kiện kèm khoá (loại dữ kiện) để so cùng loại giữa câu viết lại và câu gốc."""
        text, hers = split_couple(plain_wording(text))
        text = about_the_wife(text)
        people = split_people(text)
        if people:
            # Hai người hai hoàn cảnh: tính riêng từng người, người nào không tính được thì để cả câu đi như cũ (23/12).
            each = [[(key, told_for(who, fact)) for key, fact in [('verdict', pension_verdict(asked, self.today())), *self._fact_slots(asked)]
                     if fact and 'Như vậy, ' in fact][:1] for who, asked in people]
            if all(each):
                return [((index, key), fact) for index, told in enumerate(each) for key, fact in told]
        # Hưu trí xã hội đứng riêng: "76 tuổi không có lương hưu" cũng khớp chủ đề tuổi nghỉ hưu nhưng không hỏi chuyện đó.
        social = social_pension_fact(text)
        if social:
            return [('social', social)]
        asked = asked_rule_fact(text)
        if asked:
            return [('asked', asked)]
        today = self.today()
        retirement, rate = retirement_fact(text, today), pension_rate_fact(text, today)
        disability = disability_pension_fact(text, today)
        # Hỏi tỷ lệ thì phần tuổi nghỉ hưu chung chỉ làm lời đáp dài; nghỉ sớm vì suy giảm đã có tuổi trong dữ kiện riêng.
        if not asks_when(text) and (disability or (rate and retirement and 'Như vậy,' not in retirement)):
            retirement = None
        if disability and re.search('được nghỉ hưu ngay (?:nếu|vì)', disability):
            # Tuổi sớm nhất theo Điều 64 trái với trường hợp không giới hạn tuổi của Điều 65 (d3 A26).
            retirement = None
        left_behind = survivor_age_fact(text, today)
        if left_behind and not asks_when(text):
            # Tuổi trong câu là của thân nhân xét tiền tuất, không phải của người sắp nghỉ hưu (V07 23/12).
            retirement = None
        couple = couple_rate_fact(text)
        if couple:
            retirement = rate = None
        if grown_children_fact(text):
            # "chúng tôi đều trên 30 tuổi" là tuổi của con người mất, không phải người hỏi tuổi nghỉ hưu (P06 23/12).
            retirement = None
        # Đã tính riêng thì không để quy định chung đứng cạnh cho Gemini chọn nhầm (TH06, TH33 23/12).
        short_jobs, sick_note = two_short_jobs_fact(text, today), sick_note_days_fact(text)
        found = (retirement, pension_shortfall_fact(text, today), rate,
                 disability, early_cut_fact(text, today), withdraw_once_fact(text),
                 None if buys_own_card(text) else contribution_fact(text), pension_average_fact(text), pension_rate_rule_fact(text),
                 work_accident_fact(text), accident_payer_fact(text), accident_death_fact(text), accident_recovery_fact(text), drunk_accident_fact(text),
                 left_behind, worker_left_fact(text) or survivor_fact(text, today), working_pensioner_fact(text), jobless_but_leaving_fact(text), lost_book_fact(text), voluntary_maternity_fact(text),
                 None if short_jobs else unemployment_fact(text, today),
                 bhyt_rate_fact(text), bhyt_self_referral_fact(text), bhyt_payer_fact(text), bhyt_multi_group_fact(text),
                 child_card_fact(text), early_return_fact(text),
                 bhyt_forgot_card_fact(text), bhyt_emergency_fact(text), bhyt_household_fact(text),
                 None if sick_note else sickness_rate_fact(text), sickness_recovery_fact(text),
                 maternity_recovery_fact(text), father_leave_fact(text), mother_leave_fact(hers or text), miscarriage_fact(text), adoption_fact(text),
                 quit_before_birth_fact(text), maternity_eligibility_fact(text), infertility_fact(text),
                 commune_part_time_rate_fact(text),
                 unpaid_manager_rate_fact(text), employer_any_size_fact(text),
                 business_owner_with_contract_fact(text), voluntary_regimes_fact(text), unit_info_change_fact(text),
                 voluntary_eligibility_fact(text), evasion_fact(text), voluntary_support_fact(text),
                 maternity_contribution_fact(text), voluntary_contribution_fact(text),
                 late_payment_fact(text), two_employers_fact(text), unpaid_by_employer_fact(text),
                 part_time_fact(text), short_contract_fact(text), low_declared_pay_fact(text), both_schemes_fact(text), own_fault_crash_fact(text),
                 bhyt_two_cards_fact(text), student_household_fact(text), private_clinic_fact(text), prisoner_pension_fact(text), unpaid_leave_fact(text),
                 short_of_six_months_fact(text), antenatal_visit_fact(text), sick_newborn_fact(text), leaving_month_fact(text), wait_or_withdraw_fact(text, today),
                 grown_children_fact(text), job_found_fact(text), missed_job_report_fact(text), surrogate_fact(text),
                 birth_grant_fact(text), return_book_fact(text), state_card_pupil_fact(text), lapsed_jobless_fact(text), low_pension_fact(text),
                 illness_not_accident_fact(text), couple, ill_on_unpaid_leave_fact(text), replaced_card_fact(text), short_jobs,
                 young_child_card_fact(text), tenants_household_fact(text), keep_paying_fact(text), sick_note, hospital_bill_fact(text), extra_years_fact(text))
        if not any('Như vậy, ' in fact for fact in found if fact) and (daily := daily_rule_fact(text)):
            # Chỉ có quy định chung đứng cạnh, chưa có kết quả: dùng quy tắc trả lời thẳng (vòng 6 23/12).
            return [('asked', daily)]
        if not any(found):
            # Không có hoàn cảnh riêng để tính thì nêu quy định chung của đúng điều được hỏi.
            found += (basic_rule_fact(text, today),)
        return list(enumerate(found))

    def _generate(self, post_result, thinking: str, just_said='') -> str:
        with self.thinking_ctx(thinking), heard_before(just_said):
            return drop_fact_label(one_paragraph(''.join(token for token in self.generator.stream(post_result) if token)))

    def reset_sources(self):
        self._local.sources = []
        self._local.calc_choice = None
        self._local.extract_info = ('skipped', None, ())
        self._local.plan = None

    @property
    def calc_choice(self):
        return getattr(self._local, 'calc_choice', None)

    def _log_calc_choice(self):
        status, op, fields = self._local.extract_info
        route, reason = self.calc_choice
        LOG.info('extract_status=%s bai_toan=%s calc_choice=%s reason=%s rejected_fields=%s',
                 status, op or '-', route, reason, ','.join(fields) or '-')

    def skip_calc(self, reason):
        self.reset_sources()
        self._local.calc_choice = ('legacy', reason)
        self._log_calc_choice()

    def sources(self) -> list[dict]:
        return list(getattr(self._local, 'sources', []))

    def _remember_sources(self, post_result, citations=()):
        if citations:
            from legal_calc.answer import source_item
            unique = {(s.path, s.article, s.clause, s.start, s.end): s for s in citations}
            self._local.sources = [source_item(s) for s in unique.values()]
            return
        items = []
        for chunk in (post_result.chunks if post_result else ()):
            original = getattr(chunk, 'original', chunk)
            item = {'van_ban': document_name(getattr(original, 'source_file', '') or ''),
                    'dieu': getattr(original, 'dieu', '') or '',
                    'khoan': clause_label(getattr(original, 'khoan', '') or '')}
            items.append(item)
        seen, sources = set(), []
        for item in items:
            key = (item['van_ban'], item['dieu'], item['khoan'])
            if item['van_ban'] and key not in seen:
                seen.add(key)
                sources.append(item)
        self._local.sources = sources

    def answer(self, question: str, session: str = 'robot', *, raw_question=None, lookup_if_general=None,
               turn_deadline_ns=None) -> str:
        self.reset_sources()
        use_calc = self.calc_mode == 'on'
        if use_calc:
            self._local.calc_choice = ('legacy', 'error')
        try:
            return self._answer(question, session, raw_question, lookup_if_general, turn_deadline_ns, use_calc)
        finally:
            if use_calc:
                self._log_calc_choice()

    def _answer(self, question, session, raw_question, lookup_if_general, turn_deadline_ns, use_calc):
        original = raw_question or question
        extracted = grounded = None
        token, history, prior = self.memory.begin_calc(session, turn_deadline_ns=turn_deadline_ns)
        self._local.utterances = token.utterances
        self._local.told = token.told
        if use_calc:
            from legal_calc.routing import check_request, comparison_rule, personal_request, repeats_pending_question, should_clarify
            from legal_calc.answer import GroundedAnswer
            from legal_calc.extract_schema import FIELD_NAMES

        def remember(answer, topic, profile=None):
            self.memory.finish_calc(session, token, original if profile else topic, answer, profile,
                                    self.sources(), utterance=original)

        if history and is_rephrase_request(question):
            topic, last_answer = history[-1]
            self.last_plan = Plan('rephrase', [topic], 0, 'minimal')
            context = (prior or token.rule) if use_calc else None
            if context:
                answer = last_answer
                self._local.calc_choice = ('need_input' if context.question else 'calculator', 'rephrase')
                self._local.extract_info = ('skipped', context.bai_toan, ())
                self._local.sources = [dict(item) for item in token.sources]
            else:
                if use_calc:
                    self._local.calc_choice = ('legacy', 'rephrase')
                answer = in_shape(reader_wording(rephrase(question, last_answer, self.llm, self.thinking_ctx)))
            remember(answer, topic, context)
            return answer

        reason = 'legacy'
        pending = None
        if use_calc:
            previous = prior or comparison_rule(token.rule, original)
            user_history = list(zip(token.utterances, (answer for _, answer in history)))
            # Trích dữ kiện chạy cùng lúc với lời đáp legacy; chỉ chờ khi cần biết kết quả đã kiểm chưa.
            pending = _in_background(extract_turn, original, self.llm, previous=previous, today=self.today(),
                                     history=user_history)

        def settle():
            nonlocal extracted, grounded, reason, pending
            if pending is None:
                return
            extracted, pending = pending.result(), None
            names = tuple(dict.fromkeys(k if k in FIELD_NAMES or k == 'chu_the' else 'unknown_field'
                                        for k in extracted.rejected_fields))
            self._local.extract_info = (extracted.status, extracted.bai_toan, names)
            reason = check_request(extracted, original, self.memory.get(session, user_words=True), previous)
            if not self.memory.current_calc(session, token, prior):
                reason = 'expired'
            if reason == 'verified':
                grounded = GroundedAnswer(extracted, question=original)
            self._local.calc_choice = ('legacy', reason)

        hit = lookup_if_general(question) if lookup_if_general else None
        if hit:
            settle()
        if hit and not grounded:
            self.last_plan = Plan('kho', [question], 0, 'minimal')
            remember(hit.answer, question)
            return hit.answer

        # Cả hai chế độ dùng cùng truy vấn, prompt, dữ kiện, thử lại và câu trả lời ứng viên.
        # Có cả ứng viên thực để đối chiếu số; phần diễn đạt đã kiểm không cần một lần sinh thứ hai.
        try:
            if hit:
                self.last_plan = Plan('kho', [question], 0, 'minimal')
                candidate, topic = hit.answer, question
            else:
                candidate, topic = self._legacy_answer(question, session, history)
        except Exception as exc:
            settle()
            if not grounded:
                self.memory.cancel_calc(session, token)
                raise
            LOG.warning('Công đoạn legacy_answer gặp lỗi %s, dùng kết quả đã đối chiếu', type(exc).__name__)
            candidate, topic = None, question
        settle()

        if grounded and self.memory.current_calc(session, token, prior):
            usable = candidate if candidate and not candidate.startswith(SYSTEM_ERROR_PREFIX) else ''
            answer, retained_sources = grounded.overlay(usable, self.sources())
            self._local.calc_choice = ('calculator', reason)
            self._remember_sources(None, grounded.sources)
            self._local.sources.extend(s for s in retained_sources if s not in self._local.sources)
            state = extracted.state
            if not personal_request(original) and not (prior and state.turn > 1):
                state = replace(state, rule_only=True)
            remember(answer, question, state)
            return answer
        if grounded:
            self._local.calc_choice = ('legacy', 'expired')
        if candidate is not None and candidate.startswith(SYSTEM_ERROR_PREFIX):
            self.memory.cancel_calc(session, token)
            return candidate
        if reason == 'missing_personal' and self.memory.current_calc(session, token, prior):
            if should_clarify(extracted, candidate):
                self._local.calc_choice = ('need_input', reason)
                self.last_plan = Plan('follow_up', [question], 0, 'minimal')
                self._remember_sources(None, extracted.result.sources)
                remember(extracted.question, question, extracted.state)
                return extracted.question
            self._local.calc_choice = ('legacy', 'legacy_has_answer')
        if candidate is not None and not is_refusal(candidate):
            retry = (reason == 'extract_error' and self.memory.current_calc(session, token, prior)
                     and repeats_pending_question(prior, original, candidate))
            remember(candidate, topic, prior if retry else None)
        else:
            if not use_calc:
                # Không trả lời được vẫn nhớ điều người hỏi vừa kể.
                remember(None, question)
            elif extracted.status == 'extract_error':
                self.memory.cancel_calc(session, token)
            else:
                remember(None, question)
        return REFUSAL_TEXT if candidate is None else candidate

    def _understood(self, question, told, session=None):
        """Câu hỏi đủ nghĩa, chủ đề và số liệu người hỏi đã nói trong cả cuộc trò chuyện."""
        files = self._records.get(session, ()) if told else ()
        found = understand(question, told, self.llm, self.thinking_ctx, self.today(), files)
        if not found and files:
            found = understand(question, told, self.llm, self.thinking_ctx, self.today(), files)
            if not found:
                # Đang dở một trường hợp có số liệu mà không đọc được câu hỏi thì xin hỏi lại, đừng đoán.
                return None
        if found:
            if session is not None:
                files = self._records.pop(session, ()) if told else ()
                self._records[session] = filed(files, found)
                while len(self._records) > MAX_RECORDS:
                    self._records.pop(next(iter(self._records)), None)
            CONTEXT_LOG.info('Hiểu câu: %s | %s | %s | %s | %s', found.kind, found.topic, found.asks, found.facts, found.question)
            return found
        # Gemini không giúp được: ghép bằng lời đã khai, không thì ghép với câu trước.
        full = None
        if told:
            words = said_in_full(told)
            full = short_reply(question, words[-1], told[-1][1]) or with_known(question, words)
            if not full and classify(question, True) == 'follow_up':
                full = merge_follow_up(words[-1], question)
        elif told_only(question, []):
            return Understood('ke', 'khac', question, [question])
        return Understood('hoi', 'khac', full or question, [])

    def _solve(self, question, told):
        """Tra luật bằng chính lời hỏi (kèm câu liền trước vì câu nối tiếp hay nói tắt) rồi giải; trả về (lời đáp, đoạn luật đã đọc)."""
        question_started.set(time.monotonic())  # Chạy trong ngữ cảnh riêng của lượt này nên không lẫn sang câu khác.
        found = self._retrieve([plain_wording(said) for said in (question, *(said for said, _ in told[-1:]))], SOLVE_K, for_sums=True)
        return self.solver(question, told, self.llm, self.thinking_ctx, self.today(), found.chunks if found is not None else ()), found

    def _legacy_answer(self, question, session, history):
        told = getattr(self._local, 'told', ())
        last = told[-1][1] or '' if told else ''
        # Giải cùng lúc với bước đọc câu hỏi; câu không có phép tính thì đi tiếp đường tra luật.
        solving = self.solver and _SOLVERS.submit(copy_context().run, self._solve, question, told)
        def solved():
            try:
                return solving and solving.result(SOLVE_S)
            except Exception as error:
                LOG.warning('Không chờ được bộ giải (%s)', type(error).__name__)
                return None

        def solved_answer(told_as):
            text, sources = solved() or ('', None)
            if text:
                self.last_plan = Plan('solve', [question], 0, 'low')
                if sources is not None:
                    self._remember_sources(sources)
                return clear_lead(text, question), told_as

        reading = None
        if solving and (re.search(r'\d', question) or len(question.split()) > 5 and any(re.search(r'\d', said) for said, _ in told)):
            wait([solving], READ_LATER_S if ASKS_FIGURE.search(question) else 0)
            ready = solving.done() and solved_answer(question)
            if ready:
                return ready
            if not solving.done():
                # Bên nào xong trước thì dùng bên ấy: đã có số thì không đứng đợi bước đọc câu nữa.
                reading = _READERS.submit(copy_context().run, self._understood, question, told, session)
                wait([solving, reading], return_when=FIRST_COMPLETED)
                ready = not reading.done() and solved_answer(question)
                if ready:
                    return ready
        case = reading.result() if reading else self._understood(question, told, session)
        if case is None or talk_reply(case, last):
            # "Cộng hai khoản đó lại" không nhắc chữ bảo hiểm nên có lúc bị đọc nhầm là chuyện ngoài;
            # "ghi giúp em số tiền công ty phải trả" thì bị đọc nhầm là nhờ nhắc lại lời kể.
            ready = solved_answer(question) if (told or re.search(r'\d', question)) and (case is None or case.kind == 'ngoai' or case.kind == 'nhac' and 'tien' in case.asks) else None
            if ready:
                return ready
        if case is None or case.kind == 'ngoai' and told and _ADDING.search(question):
            return UNREAD_TEXT, question
        talk = talk_reply(case, last)
        if talk:
            self.last_plan = Plan('talk', [question], 0, 'minimal')
            return talk, question
        # Câu không hỏi con số thường không có phép tính: tra luật và viết sẵn trong lúc bộ giải còn chạy, có lời giải thì bỏ.
        ahead = None
        if solving and not solving.done() and not ASKS_FIGURE.search(question):
            ahead = _READERS.submit(copy_context().run, self._unheard_law_answer, case, question, told, last)
        ready = solved_answer(case.question)
        if ready:
            return ready
        answer, found, self.last_plan = ahead.result() if ahead else self._law_answer(case, question, told, last)
        if found is not None and not is_refusal(answer) and not answer.startswith(SYSTEM_ERROR_PREFIX):
            self._remember_sources(found)
        return answer, question if found is None and answer in (REFUSAL_TEXT, UNREAD_TEXT) else case.question

    def _unheard_law_answer(self, *asked):
        """Lời viết sẵn còn có thể bị bỏ nên không đưa từng chữ ra trước cho người nghe."""
        with watch_text(None):
            return self._law_answer(*asked)

    def _law_answer(self, case, question, told, last):
        """Lời đáp từ dữ kiện tính sẵn và đoạn luật; trả về (lời đáp, đoạn luật đã đọc hoặc None, kế hoạch)."""
        plan = self.plan(case.question, case.queries[1:])
        found = self._retrieve(plan.queries, plan.final_k, whole=not ASKS_FIGURE.search(question))
        ready = case_answer(case, self.today()) if self.calc_mode == 'legacy' else None
        if ready and ready.own:
            text = follow_on(ready.text, [answer or '' for _, answer in told])
            answer = text if ready.fixed else self._say_case(found, case, text)
        elif found is None:
            return REFUSAL_TEXT, None, plan
        elif self.solver and told and _ADDING.search(question) and re.search(r'bao nhiêu', question, re.I) and not (ready and ready.text):
            # Cộng các khoản đã kể mà bộ giải chưa kịp xong thì xin hỏi lại, không để mô hình tự nhẩm tổng.
            return UNREAD_TEXT, None, plan
        else:
            answer = self._from_law(found, plan, case, question, told, last, ready.text if ready else '')
        # Câu viết lại bỏ mất ý "chắc tôi bị loại", nên chữ mở đầu phải xét theo lời gốc.
        return clear_lead(answer, question), found, plan

    def _say_case(self, found, case, text):
        """Gemini nói lại kết quả đã tính; thiếu số, thêm số hay dài hơn thì đọc đúng bản đã tính."""
        if found is None:
            return text
        given = replace(found, query=case.question, context_string=f'{FACT_HEADER}\n{text}\n\n{found.context_string}')
        answer = reader_wording(self._generate(given, 'minimal'))
        answer = in_shape(final_part(answer) if marked(answer) else answer, case.question)
        if not answer or is_refusal(answer) or answer.startswith(SYSTEM_ERROR_PREFIX):
            return clear_lead(text, case.question)
        answer = cited(answer, text)
        if not fits(answer, text, case.question, given.context_string):
            CONTEXT_LOG.info('Dùng bản đã tính thay câu của Gemini: %s', answer)
            return clear_lead(text, case.question)
        return answer

    def _clean(self, answer, used, just_said):
        """Lời đáp dính bản nháp hoặc quá dài thì tách phần trả lời thật, không được thì viết lại một lần."""
        if not drafty(answer) or answer.startswith(SYSTEM_ERROR_PREFIX) or not marked(answer) and len(answer.split()) <= BIT_LONG:
            return answer
        CONTEXT_LOG.info('Lời đáp dính bản nháp hoặc quá dài: %s', answer)
        kept = final_part(answer) if marked(answer) else ''
        if kept:
            return kept
        again = self._generate(used, 'minimal', just_said)
        if not marked(again) and not again.startswith(SYSTEM_ERROR_PREFIX):
            answer = again
        clean = [sentence for sentence in _SENTENCE_BREAK.split(answer.strip()) if not marked(sentence)]
        while len(clean) > 2 and len(' '.join(clean).split()) > MOST_WORDS:
            # Câu nêu điều luật hay đứng cuối: cắt câu khác trước.
            clean.pop(next((at for at in range(len(clean) - 1, 0, -1) if not _CITED.search(clean[at])), -1))
        return ' '.join(clean) or REFUSAL_TEXT

    def _from_law(self, found, plan, case, question, told, last, general=''):
        """Câu ngoài các chủ đề có bộ tính: Gemini trả lời từ đoạn luật và quy định đã soạn sẵn."""
        # Lượt đầu thì lời gốc là đủ nghĩa; hỏi nối tiếp thì chỉ câu đã hiểu mới đủ.
        texts = [case.question] if told else [question, case.question]
        just_said = last if _CITED.search(last) and not is_refusal(last) else ''

        def given(found):
            found = replace(found, query=texts[0])
            if self.calc_mode == 'off':
                return found
            told = self._add_facts(found, texts)
            if told is found and general:
                return replace(found, context_string=f'{FACT_HEADER}\n{general}\n\n{found.context_string}')
            return told

        used = given(found)
        answer = self._generate(used, plan.thinking, just_said)
        if answer.startswith(SYSTEM_ERROR_PREFIX):
            answer = self._generate(used, plan.thinking, just_said)
        if is_refusal(answer) and plan.queries and (best := max((getattr(getattr(chunk, 'original', chunk), 'rerank_score', 0)
                                                                 for chunk in used.chunks), default=0)) >= RETRY_MIN_SCORE:
            LOG.info('Retrying kind=%s highest_score=%s', plan.kind, best)
            plan.retried, plan.final_k, plan.thinking = True, RETRY_K, RETRY_THINKING
            wider = self._retrieve(plan.queries, plan.final_k, whole=not ASKS_FIGURE.search(question))
            if wider is not None:
                used = given(wider)
                answer = self._generate(used, plan.thinking, just_said)
        if is_refusal(answer) or answer.startswith(SYSTEM_ERROR_PREFIX):
            if self.calc_mode == 'legacy':
                ready = _given_facts(used)
                answer = direct_answer(texts[0], ready) or answer.startswith(SYSTEM_ERROR_PREFIX) and said_by_fact(ready) or answer
            if is_refusal(answer) or answer.startswith(SYSTEM_ERROR_PREFIX):
                return answer
        answer = reader_wording(self._clean(reader_wording(answer), used, just_said))
        facts = _given_facts(used)
        sources = [used.context_string, *(answer or '' for _, answer in told), ' ; '.join([*(said for said, _ in told), question, case.question])]
        odd = strange_numbers(answer, sources)
        if odd:
            CONTEXT_LOG.info('Số không rõ nguồn %s trong: %s', odd, answer)
            answer = drop_strange(answer, sources) or direct_answer(texts[0], facts) or REFUSAL_TEXT
        if is_refusal(answer):
            return answer
        answer = right_basis(right_document(answer, facts), facts)
        if self.calc_mode != 'on':
            # Chế độ ``on`` ghép kết quả của bộ tính kèm căn cứ riêng ở bước sau.
            answer = with_basis(answer, facts)
        return in_shape(answer, texts[0])
