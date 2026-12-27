"""Quy định trả lời đúng điều được hỏi, phần thêm sau vòng 2 của đợt hỏi rộng (23/12): quyền biết thông tin, bảo lưu, thỏa thuận
không đóng, người nước ngoài, chăm con ốm, sinh con dùng thẻ bảo hiểm y tế, tiền trợ cấp đi cùng trợ cấp hưu trí xã hội."""
import re

from money import REFERENCE_LEVEL, money_mentions, normalize, vnd

LAW = 'Luật Bảo hiểm xã hội số 41/2024/QH15'
LABOUR = 'Bộ luật Lao động số 45/2019/QH14'
JOBS = 'Luật Việc làm số 74/2025/QH15'
HEALTH = 'Luật Bảo hiểm y tế, Văn bản hợp nhất số 40/VBHN-VPQH'
FINES = 'Nghị định số 283/2026/NĐ-CP'
SOCIAL_PENSION = 'Nghị định số 176/2025/NĐ-CP'
HOW_MANY = r'(?:bao nhiêu|mấy)'
_INSURANCE = r'bảo hiểm|bhxh'
_BIRTH = r'\bsinh\b|\bđẻ\b|thai sản'
_SICK = r'\bốm\b|\bbệnh\b|nằm viện|\bsốt\b'
_WRONG = r'đúng (?:không|ko)|phải không|có đúng|có phải'


def _has(pattern: str, text: str) -> bool:
    return bool(re.search(pattern, text, re.I))


def _money(text: str) -> list[int]:
    return [round(amount.value) for amount in money_mentions(normalize(text))]


# ---- Quyền và trách nhiệm của người tham gia ----
def _rights(text: str) -> str | None:
    if _has(r'(?:nhận|lĩnh|lãnh|trả|chi|hưởng)[^.?!]{0,20}(?:thừa|\bdư\b|nhầm|\bsai\b|lố)', text) and _has(r'trả lại|hoàn (?:lại|trả)|thu hồi|bị đòi|làm sao|có sao|phải trả', text) and _has(_INSURANCE + r'|trợ cấp|lương hưu', text) and not _has(r'(?:công ty|đơn vị)[^.?!]{0,20}đóng', text):
        return (f'Theo điểm b khoản 2 Điều 11 {LAW}, người hưởng phải hoàn trả tiền khi có quyết định của cơ quan có thẩm quyền xác định việc hưởng không đúng quy định. '
                'Như vậy, có, nhận thừa hoặc nhận nhầm thì phải hoàn trả khi có quyết định của cơ quan có thẩm quyền. Bạn nên báo ngay cho cơ quan bảo hiểm xã hội.')
    if _has(r'lương hưu|trợ cấp', text) and _has(r'tài khoản|thẻ ngân hàng|chuyển khoản|qua (?:thẻ|ngân hàng)', text) and _has(r'mỗi năm|hằng năm|hàng năm|xác minh|xác nhận|còn sống', text):
        return (f'Theo điểm c khoản 2 Điều 11 {LAW}, người nhận tiền qua tài khoản ngân hàng phải phối hợp xác minh thông tin đủ điều kiện hưởng định kỳ hằng năm. '
                'Theo điểm c khoản 1 Điều 75 Luật này, không xác minh được thông tin thì bị tạm dừng lương hưu. '
                'Như vậy, mỗi năm phải xác minh thông tin một lần với cơ quan bảo hiểm xã hội hoặc nơi chi trả được ủy quyền. Không xác minh được thì lương hưu bị tạm dừng.')
    if (_has(r'(?:biết|báo|xem|tra(?: cứu)?|kiểm tra|theo dõi|cung cấp|(?<!bị )coi)\b', text) and _has(r'(?:đã|có|được) đóng[^.?!]{0,40}(?:chưa|không|bao nhiêu)|đóng (?:chưa|được|đủ)|quá trình đóng', text)
            and _has(_INSURANCE, text) and not _has(r'\d+ (?:năm|tháng)|triệu|thất nghiệp|y tế|bhyt|trốn|\bnợ\b|chậm', text)):
        return (f'Theo điểm c khoản 1 Điều 10 {LAW}, cơ quan bảo hiểm xã hội định kỳ hằng tháng cung cấp thông tin về việc đóng qua phương tiện điện tử, và xác nhận khi người tham gia yêu cầu. '
                'Như vậy, được, hằng tháng bạn được xem thông tin đóng bảo hiểm xã hội qua phương tiện điện tử. Cần giấy tờ thì yêu cầu cơ quan bảo hiểm xã hội xác nhận.')
    if _has(r'trượt giá|mất giá|lạm phát', text) and _has(r'đóng|lương', text):
        voluntary = _has('tự nguyện', text)
        rule = (f'Theo khoản 2 Điều 104 {LAW}, thu nhập tháng đã đóng tự nguyện được điều chỉnh theo chỉ số giá tiêu dùng của từng thời kỳ. ' if voluntary else
                f'Theo khoản 2 Điều 73 {LAW}, tiền lương đã đóng theo chế độ công ty trả được điều chỉnh theo chỉ số giá tiêu dùng của từng thời kỳ. ')
        return (f'{rule}Như vậy, có, tiền đóng các năm trước được điều chỉnh theo chỉ số giá tiêu dùng khi tính lương hưu, nên không bị giữ nguyên con số cũ.')
    return None


def _kept_years(text: str) -> str | None:
    losing = _has(r'(?:mất|bỏ|xóa|hủy|còn)[^.?!]{0,20}(?:năm|thời gian|tháng|bảo hiểm|công)[^.?!]{0,15}(?:đã )?đóng|(?:năm|thời gian|tháng)[^.?!]{0,30}đóng[^.?!]{0,30}(?:\bmất\b|bị hủy|bị xóa|còn (?:được )?tính|còn không|bảo lưu)|để (?:khỏi|không|đừng) (?:bị )?mất', text)
    stopping = _has(r'nghỉ việc|nghỉ làm|thôi việc|ngừng|ngưng|dừng|đứt đoạn|gián đoạn|(?:sang|ra|về) (?:làm|chạy|buôn|bán|nhà)[^.?!]{0,20}(?:tự do|riêng|bán|đồng)|làm tự do|chạy xe', text)
    if losing and stopping and _has(_INSURANCE, text) and not _has(r'\brút\b|thất nghiệp|\bsổ\b|y tế|bhyt|một lần|qua đời|\bchết\b|\d+ tuổi|thai sản|\bốm\b', text):
        article = 'Điều 103' if _has(r'đóng[^.?!]{0,20}tự nguyện', text) and _has(r'ngừng|ngưng|dừng', text) else 'Điều 71'
        return (f'Theo {article} {LAW}, dừng đóng mà chưa hưởng lương hưu và chưa nhận một lần thì được bảo lưu thời gian đóng bảo hiểm xã hội. '
                'Theo điểm a khoản 4 Điều 2 Luật này, người không thuộc diện bắt buộc được đóng tự nguyện. '
                'Như vậy, không mất, thời gian đã đóng được bảo lưu. Đi làm lại hoặc đóng tiếp tự nguyện thì được cộng nối vào.')
    if _has(r'(?:20|hai mươi) năm', text) and _has('lương hưu|nghỉ hưu', text) and _has(_WRONG, text) and _has(r'(?:mới|phải|cần)[^.?!]{0,25}(?:20|hai mươi|được|có)', text) and not _has(r'suy giảm|\d{2} tuổi|triệu|(?:đã|tôi|em|mẹ|bố) đóng (?:được )?20', text):
        return (f'Theo khoản 1 Điều 64 {LAW}, người đủ tuổi nghỉ hưu và đóng bắt buộc từ đủ 15 năm thì được hưởng lương hưu. '
                'Như vậy, không đúng, chỉ cần đóng từ đủ 15 năm và đủ tuổi nghỉ hưu là có lương hưu. Mốc 20 năm nay chỉ còn dùng khi nghỉ hưu sớm vì suy giảm khả năng lao động.')
    return None


# ---- Công ty và người lao động cùng không đóng ----
def _agreements(text: str) -> str | None:
    if (_has(r'thỏa thuận|thoả thuận|ký giấy|cam kết|tự nguyện (?:không|bỏ)|đồng ý|không (?:muốn|chịu|thích)|xin (?:không|khỏi)|(?:để )?(?:lấy|nhận|trả) (?:thêm )?tiền(?: mặt| vào lương)?', text)
            and _has(rf'(?:không|khỏi|bỏ)[^.?!]{{0,20}}(?:đóng|tham gia)[^.?!]{{0,20}}(?:{_INSURANCE})', text)
            and _has(r'phạt|có (?:được|sao|đúng|phải)|xử lý|vi phạm|thế nào|làm sao', text) and not _has(r'tự nguyện đóng|thai sản|\bốm\b|tai nạn|y tế|bhyt|thất nghiệp', text)):
        return (f'Theo điểm a khoản 2 Điều 48 {FINES}, người lao động thỏa thuận với công ty không tham gia bảo hiểm xã hội bắt buộc bị phạt từ 500.000 đồng đến 1.000.000 đồng. '
                f'Theo khoản 1 Điều 41 {LAW}, công ty trốn đóng phải đóng đủ và nộp thêm 0,03% mỗi ngày. '
                'Như vậy, không được thỏa thuận bỏ bảo hiểm, người lao động cũng bị phạt từ 500.000 đồng đến 1.000.000 đồng. Công ty bị xử lý như trốn đóng và vẫn phải đóng đủ.')
    if _has(r'(?:trễ|chậm|muộn)', text) and _has(r'đi tù|\btù\b|hình sự', text) and _has(_INSURANCE + '|đóng', text) and not _has('trốn', text):
        return (f'Theo khoản 1 và khoản 2 Điều 40 {LAW}, chậm đóng thì phải đóng đủ, nộp thêm 0,03% mỗi ngày trên số tiền chậm đóng và bị phạt hành chính. '
                'Theo khoản 2 Điều 41 Luật này, chỉ trốn đóng mới có thể bị truy cứu trách nhiệm hình sự. '
                'Như vậy, không đúng, chậm đóng thì nộp thêm 0,03% mỗi ngày và bị phạt tiền, không phải đi tù. Trốn đóng thì mới có thể bị xử lý hình sự.')
    if _has(r'(?:công ty|doanh nghiệp|cửa hàng|cơ sở)[^.?!]{0,20}mới (?:thành lập|mở|lập)|(?:nhân viên|lao động|công nhân|người) mới|mới (?:tuyển|nhận)', text) and _has(rf'(?:trong )?(?:vòng )?(?:bao lâu|{HOW_MANY} ngày|khi nào|lúc nào)|\bhạn\b|chậm nhất', text) and _has(r'đăng ký|\bđóng\b|báo tăng|làm bảo hiểm|tham gia', text) and _has(_INSURANCE, text) and not _has(r'thử việc|triệu|\bsổ\b|tôi mới', text):
        return (f'Theo khoản 1 Điều 28 {LAW}, công ty phải nộp hồ sơ tham gia bảo hiểm xã hội trong 30 ngày kể từ ngày người lao động thuộc diện bắt buộc. '
                'Theo điểm a khoản 4 Điều 34 Luật này, tiền đóng hằng tháng nộp chậm nhất là ngày cuối cùng của tháng tiếp theo. '
                'Như vậy, có 30 ngày kể từ ngày người lao động vào làm để đăng ký bảo hiểm xã hội. Tiền đóng mỗi tháng thì nộp chậm nhất vào ngày cuối tháng sau.')
    return None


_ASKS_JOIN = r'\b(?:đóng|tham gia)\b[^.?!]{0,30}(?:bảo hiểm|bhxh)'
_NATION = r'người (?:nước ngoài|ngoại quốc|hàn|nhật|trung quốc|đài loan|mỹ|anh|pháp|đức|ấn độ|thái|philippines|nga|úc|singapore|malaysia|lào|campuchia)|quốc tịch|\bexpat\b|chuyên gia nước ngoài'


def _joining(text: str) -> str | None:
    if _has(r'quỹ[^.?!]{0,20}(?:hưu trí|tử tuất)', text) and _has(rf'{HOW_MANY} (?:phần|%)|phần trăm|mức đóng', text) and not _has(r'bổ sung|tự nguyện|triệu|quân nhân|nghĩa vụ|nước ngoài|hộ kinh doanh', text):
        company = _has(r'công ty|doanh nghiệp|người sử dụng|\bchủ\b|đơn vị', text) and not _has(r'người lao động|\btôi\b|\bem\b|\bmình\b', text)
        return (f'Theo điểm {"b" if company else "a"} khoản 1 Điều {34 if company else 33} {LAW}, {"người sử dụng lao động đóng 14%" if company else "người lao động đóng 8%"} tiền lương vào quỹ hưu trí và tử tuất. '
                f'Theo khoản 1 Điều {33 if company else 34} Luật này, phần còn lại do {"người lao động đóng 8%" if company else "công ty đóng 14%"}. '
                f'Như vậy, {"công ty đóng 14%" if company else "người lao động đóng 8%"} tiền lương vào quỹ hưu trí và tử tuất. {"Người lao động đóng thêm 8%" if company else "Công ty đóng thêm 14%"}, cộng lại là 22%.')
    if not _has(_ASKS_JOIN, text) or _has(r'tự nguyện|y tế|bhyt|thất nghiệp|tai nạn|\brút\b|phạt|trốn|\bnợ\b', text):
        return None
    if _has(r'trưởng (?:thôn|bản|ấp|xóm|buôn|khu phố)|tổ trưởng[^.?!]{0,5}dân phố|bí thư chi bộ|không chuyên trách', text) and not _has(r'phần trăm|bao nhiêu|mức', text):
        return (f'Theo điểm k khoản 1 Điều 2 {LAW}, người hoạt động không chuyên trách ở cấp xã, ở thôn, tổ dân phố thuộc diện đóng bảo hiểm xã hội bắt buộc. '
                f'Như vậy, có, {"trưởng thôn, tổ trưởng dân phố là " if not _has(r"cấp xã|ở xã|phường|không chuyên trách", text) else ""}người hoạt động không chuyên trách ở xã, thôn, tổ dân phố thì phải đóng bảo hiểm xã hội bắt buộc.')
    if _has(_NATION, text) and _has(r'việt nam|hợp đồng|nhà máy|công ty|làm việc', text) and not _has(r'di chuyển|nội bộ|tuổi|bao nhiêu|phần trăm|đi (?:hàn|nhật|đài)', text):
        term = re.search(r'(\d{1,2}) (tháng|năm)', text)
        months = int(term[1]) * (12 if term[2] == 'năm' else 1) if term else None
        rule = (f'Theo khoản 2 Điều 2 {LAW}, người nước ngoài làm việc tại Việt Nam theo hợp đồng lao động xác định thời hạn từ đủ 12 tháng trở lên thì phải đóng bắt buộc. '
                'Trừ người di chuyển nội bộ doanh nghiệp, người đã đủ tuổi nghỉ hưu khi ký hợp đồng và trường hợp điều ước quốc tế quy định khác. ')
        if months is None:
            return f'{rule}Như vậy, người nước ngoài có hợp đồng từ đủ 12 tháng trở lên thì phải đóng bảo hiểm xã hội bắt buộc. Hợp đồng ngắn hơn thì không phải đóng.'
        if months < 12:
            return f'{rule}Như vậy, không, hợp đồng {term[0]} chưa đủ 12 tháng nên người nước ngoài này không phải đóng bảo hiểm xã hội bắt buộc.'
        return f'{rule}Như vậy, có, hợp đồng {term[0]} đã từ đủ 12 tháng trở lên nên phải đóng bảo hiểm xã hội bắt buộc, trừ khi đã đủ tuổi nghỉ hưu lúc ký hoặc di chuyển nội bộ doanh nghiệp.'
    if _has(r'thực tập|học việc|tập nghề|học nghề', text) and not _has(r'hỗ trợ|cử đi|công ty cho đi', text):
        free = _has(r'không (?:có |được |hưởng |trả )?lương|không công', text)
        return (f'Theo điểm a khoản 1 Điều 2 {LAW}, phải đóng bắt buộc khi có hợp đồng lao động từ đủ 01 tháng, có trả lương và có sự quản lý, điều hành. '
                + ('Như vậy, không, thực tập không lương và không ký hợp đồng lao động thì không phải đóng bảo hiểm xã hội bắt buộc.' if free else
                   'Như vậy, chỉ học việc, thực tập mà chưa ký hợp đồng lao động thì chưa phải đóng. '
                   'Nếu đã làm việc thật, có trả lương, có người quản lý và thỏa thuận từ đủ 01 tháng thì vẫn phải đóng, dù giấy tờ ghi là học việc.'))
    return None


# ---- Ốm đau, thai sản ----
def _family_leave(text: str) -> str | None:
    child = re.search(r'\b(?:con|bé|cháu)\b[^.?!\d]{0,12}(\d{1,2}) (tuổi|tháng)', text, re.I)
    if child and _has(_SICK, text) and _has(r'vợ chồng|bố mẹ|ba mẹ|cha mẹ|cả hai|hai người|thay (?:nhau|phiên)|cả bố|cả cha', text) and _has(r'nghỉ', text):
        age = int(child[1]) if child[2].lower() == 'tuổi' else 0
        rule = (f'Theo khoản 2 Điều 44 {LAW}, cha và mẹ cùng đóng bắt buộc thì mỗi người đều được nghỉ đủ thời gian chăm sóc con ốm. '
                'Theo khoản 1 Điều này, con dưới 03 tuổi thì tối đa 20 ngày một năm, từ đủ 03 tuổi đến dưới 07 tuổi thì tối đa 15 ngày. ')
        if age >= 7:
            return f'{rule}Như vậy, con {child[0].split()[-2]} tuổi đã từ đủ 7 tuổi nên không được nghỉ hưởng chế độ chăm con ốm.'
        return f'{rule}Như vậy, được, mỗi người được nghỉ tối đa {20 if age < 3 else 15} ngày một năm cho mỗi con, thay nhau hay cùng nghỉ đều được.'
    if _has(_BIRTH + r'|\bốm\b', text) and _has(r'(?:ai|bên nào|công ty|bảo hiểm|chủ)[^.?!]{0,25}(?:trả|chi|bỏ ra)', text) and _has(r'\btiền\b|trợ cấp', text) and _has(r'\bai\b|hay (?:là )?(?:bảo hiểm|công ty)|' + _WRONG, text) and not _has(r'triệu|bảo hiểm y tế|bhyt|viện phí|tai nạn|tự nguyện|sớm|nợ|không đóng', text):
        what = 'thai sản' if _has(_BIRTH, text) else 'ốm đau'
        return (f'Theo khoản 1 Điều 119 {LAW}, quỹ bảo hiểm xã hội chi trả các chế độ bảo hiểm xã hội bắt buộc. '
                f'Như vậy, tiền {what} do quỹ bảo hiểm xã hội trả, không phải công ty bỏ ra. Công ty có trách nhiệm lập hồ sơ gửi cơ quan bảo hiểm xã hội.')
    back = re.search(r'(?:con|bé|sinh|nghỉ)[^.?!\d]{0,18}(\d|một|hai|ba) tháng( rưỡi)?', text, re.I)
    if back and _has(r'đi làm (?:lại|trở lại|luôn)|trở lại làm|làm lại', text) and _has(_BIRTH + r'|\bcon\b|\bbé\b', text) and _has(r'được không|có được', text) and not _has(r'dưỡng sức|chồng|sảy|\bsớm\b', text):
        months = {'một': 1, 'hai': 2, 'ba': 3}.get(back[1].lower()) or int(back[1])
        rule = f'Theo khoản 4 Điều 139 {LABOUR}, lao động nữ chỉ được đi làm sớm khi đã nghỉ ít nhất 04 tháng, báo trước, được công ty đồng ý và có xác nhận sức khỏe của cơ sở khám bệnh. '
        if months < 4:
            return f'{rule}Như vậy, chưa được, phải nghỉ ít nhất 04 tháng rồi mới được đi làm lại. Đủ 04 tháng thì cần công ty đồng ý và giấy xác nhận sức khỏe.'
    if _has(r'vợ chồng|cả hai|cả vợ|hai người', text) and _has('tự nguyện', text) and _has(_BIRTH, text) and _has(rf'{HOW_MANY}|một suất|hai suất|cả hai', text) and not _has(r'bắt buộc|hồ sơ|\d+ tháng', text):
        babies = 3 if _has(r'sinh ba|đẻ ba|ba con', text) else 2 if _has(r'sinh đôi|đẻ đôi|hai con|song sinh', text) else 1
        return (f'Theo khoản 1 Điều 95 {LAW}, trợ cấp thai sản của người đóng tự nguyện là 2.000.000 đồng cho mỗi con. '
                'Theo khoản 3 Điều 94 Luật này, cả cha và mẹ cùng đủ điều kiện thì chỉ một người được hưởng. '
                f'Như vậy, {"sinh đôi" if babies == 2 else "sinh ba" if babies == 3 else "sinh một con"} thì được {vnd(2_000_000 * babies)}, chỉ vợ hoặc chồng nhận, không nhận cả hai suất.')
    return None


# ---- Bảo hiểm y tế ----
def _health_card(text: str) -> str | None:
    pays = _has(r'(?:bảo hiểm|bhyt|\bthẻ\b)[^?]{0,40}(?:trả|chi trả|thanh toán|chịu|\blo\b|hưởng)|(?:trả|chi trả|thanh toán|được)[^?]{0,30}(?:bảo hiểm|bhyt|\bthẻ\b)', text)
    if pays and _has(r'bảo hiểm y tế|bhyt|\bthẻ\b', text) and _has(r'(?<!học )\bsinh\b(?! viên)|\bđẻ\b|khám thai', text) and _has(r'có được|không|chưa', text) and not _has(r'triệu|phần trăm|%|trái tuyến|tự (?:đi|lên)|ống nghiệm|sinh sản|vô sinh|\bmới\b|vừa|trẻ|\bbé\b|\bsớm\b|nghỉ', text):
        return (f'Theo điểm a khoản 1 Điều 21 {HEALTH}, quỹ bảo hiểm y tế thanh toán chi phí khám bệnh, chữa bệnh, khám thai định kỳ và sinh con. '
                'Theo Điều 22 Luật này, mức trả theo nhóm thẻ, người đi làm và người mua theo hộ gia đình là 80%. '
                'Như vậy, có, sinh con và khám thai định kỳ được bảo hiểm y tế thanh toán theo mức hưởng của thẻ, thường là 80% khi đi đúng quy định.')
    if _has(r'(?:trẻ|\bbé\b|\bcon\b|\bcháu\b)[^.?!]{0,25}(?:mới (?:sinh|đẻ)|sơ sinh|vừa (?:sinh|đẻ|chào đời)|\d+ (?:ngày|tháng) tuổi)|(?:mới (?:sinh|đẻ)|sơ sinh)[^.?!]{0,15}(?:trẻ|\bbé\b|\bcon\b)', text) and _has(r'(?:chưa|không) (?:có|làm|được cấp|kịp)[^.?!]{0,15}(?:thẻ|bảo hiểm)', text) and _has(r'khám|viện|chữa|bảo hiểm', text):
        return ('Theo khoản 2 Điều 37 Nghị định số 188/2025/NĐ-CP, trẻ em dưới 6 tuổi chưa được cấp thẻ bảo hiểm y tế thì xuất trình giấy chứng sinh, bản gốc hoặc bản chụp. '
                'Trẻ vừa sinh thì cha, mẹ hoặc người thân ký xác nhận trên hồ sơ bệnh án. '
                f'Theo điểm a khoản 1 Điều 22 {HEALTH}, trẻ dưới 6 tuổi được quỹ trả 100%. '
                'Như vậy, bạn mang giấy chứng sinh của con đi khám là được hưởng bảo hiểm y tế, không cần chờ có thẻ. Trẻ vừa sinh thì cha mẹ ký xác nhận trên hồ sơ bệnh án.')
    if pays and _has(r'100 ?(?:%|phần trăm)|trả hết|toàn bộ|miễn phí', text) and _has(_WRONG, text) and _has(r'hộ gia đình|tự (?:đóng|mua)|công nhân|người lao động|học sinh|sinh viên|công ty', text) and not _has(r'nghèo|trạm|cấp cứu|5 năm|trái tuyến', text):
        return (f'Theo điểm e khoản 1 Điều 22 {HEALTH}, người lao động, học sinh và người mua theo hộ gia đình được quỹ trả 80% chi phí khi khám đúng quy định. '
                'Như vậy, không đúng, quỹ trả 80% chi phí khi khám đúng quy định, phần 20% còn lại tự trả. Khám ở trạm y tế xã thì được trả 100%.')
    return None


# ---- Thất nghiệp: xin học nghề, hai người hai thời gian đóng ----
def _job_support(text: str) -> str | None:
    if _has(r'học nghề|đào tạo nghề', text) and _has(rf'nộp[^.?!]*(?:bao lâu|{HOW_MANY} (?:ngày|tháng)|khi nào)|\bhạn\b|(?:không|chưa)[^.?!]{{0,20}}(?:hưởng|nhận|lĩnh|lãnh)[^.?!]{{0,20}}(?:trợ cấp|thất nghiệp)', text) and _has(r'thất nghiệp|nghỉ việc|hỗ trợ', text) and not _has(r'công ty (?:muốn|có)|triệu', text):
        return (f'Theo điểm b khoản 2 Điều 37 {JOBS}, người không hưởng trợ cấp thất nghiệp vẫn được hỗ trợ học nghề nếu nộp hồ sơ trong 12 tháng kể từ ngày chấm dứt hợp đồng. '
                'Theo điểm d khoản này, người đó phải đã đóng thất nghiệp từ đủ 09 tháng trong 36 tháng trước khi nghỉ việc. '
                'Như vậy, được, có 12 tháng kể từ ngày nghỉ việc để nộp hồ sơ xin hỗ trợ học nghề. Điều kiện là đã đóng thất nghiệp từ đủ 09 tháng trong 36 tháng trước khi nghỉ.')
    spans = [(int(count) * (12 if unit.lower() == 'năm' else 1), f'{count} {unit}') for count, unit in re.findall(r'đóng[^.?!,\d]{0,30}(\d{1,3}) (tháng|năm)', text, re.I)]
    if len(spans) == 2 and spans[0][0] != spans[1][0] and min(spans)[0] >= 12 and _has('thất nghiệp', text) and _has(rf'{HOW_MANY} tháng|bao lâu', text) and not _has(r'triệu|trước đó|rồi (?:nghỉ|làm)|lần (?:hai|2|trước)', text):
        first, second = (min(3 + max(paid - 36, 0) // 12, 12) for paid, _ in spans)
        return (f'Theo khoản 2 Điều 39 {JOBS}, đóng đủ 12 đến 36 tháng được 03 tháng trợ cấp, cứ thêm đủ 12 tháng được thêm 01 tháng, tối đa 12 tháng. '
                f'Như vậy, người đóng {spans[0][1]} được {first} tháng trợ cấp, người đóng {spans[1][1]} được {second} tháng trợ cấp.')
    return None


# ---- Hưu trí xã hội đi cùng khoản khác; tự nguyện mất ----
_OTHER = ((r'lương hưu', 'lương hưu'), (r'\btuất\b', 'trợ cấp tuất hằng tháng'), (r'mất sức|trợ cấp bảo hiểm xã hội|tai nạn lao động', 'trợ cấp bảo hiểm xã hội hằng tháng'))


def with_other_allowance(text: str) -> str | None:
    """Đang có khoản hằng tháng khác mà hỏi trợ cấp hưu trí xã hội; gọi trước phần tuổi chung."""
    aged = re.search(r'(\d{2,3}) tuổi', text)
    if not aged or int(aged[1]) < 75 or not _has(r'hưu trí xã hội|trợ cấp (?:người (?:già|cao tuổi)|tuổi già)', text) or _has(r'(?:không|chưa) (?:có |được |hưởng )*lương hưu', text):
        return None
    amounts = [amount for amount in _money(text) if amount != 500_000]
    if _has(r'khuyết tật|trợ cấp xã hội|bảo trợ', text):
        extra = f' Khoản đang nhận {vnd(amounts[0])} cao hơn 500.000 đồng nên giữ khoản đó.' if amounts and amounts[0] > 500_000 else ''
        return (f'Theo khoản 2 Điều 22 {LAW}, người vừa thuộc diện trợ cấp hưu trí xã hội vừa thuộc diện trợ cấp xã hội hằng tháng thì được hưởng mức cao hơn. '
                f'Như vậy, không nhận cả hai, chỉ được nhận khoản cao hơn.{extra}')
    name = next((name for pattern, name in _OTHER if _has(pattern, text)), None)
    if name and not amounts and _has(rf'(?:có|đang (?:hưởng|nhận|lãnh|lĩnh)|hưởng) (?:tiền |khoản |trợ cấp )*(?:{next(pattern for pattern, said in _OTHER if said == name)})', text):
        return (f'Theo khoản 1 Điều 21 {LAW}, người từ đủ 75 tuổi chỉ được hưởng trợ cấp hưu trí xã hội khi không hưởng lương hưu hoặc trợ cấp bảo hiểm xã hội hằng tháng. '
                f'Theo điểm b khoản 1 Điều 2 {SOCIAL_PENSION}, khoản đang hưởng thấp hơn 500.000 đồng thì vẫn được xét. '
                f'Như vậy, không, đã có {name} thì không được nhận thêm trợ cấp hưu trí xã hội. Chỉ khi khoản đó dưới 500.000 đồng một tháng thì mới được xét.')
    if not name or not amounts:
        return None
    rule = (f'Theo điểm b khoản 1 Điều 2 {SOCIAL_PENSION}, người từ đủ 75 tuổi được hưởng khi không có lương hưu, trợ cấp bảo hiểm xã hội hằng tháng, hoặc khoản đang hưởng thấp hơn 500.000 đồng. ')
    if amounts[0] < 500_000:
        return f'{rule}Như vậy, có, {name} {vnd(amounts[0])} thấp hơn 500.000 đồng nên người {aged[1]} tuổi vẫn được xét hưởng trợ cấp hưu trí xã hội. Cần làm văn bản đề nghị gửi Ủy ban nhân dân cấp xã.'
    return f'{rule}Như vậy, không, {name} {vnd(amounts[0])} đã cao hơn 500.000 đồng nên không được nhận thêm trợ cấp hưu trí xã hội.'


def _voluntary_death(text: str) -> str | None:
    if _has('tự nguyện', text) and _has(r'\bmất\b|\bchết\b|qua đời', text) and _has(r'(?:tuất|trợ cấp|tiền)[^.?!]{0,20}(?:hằng|hàng|mỗi) tháng|(?:hằng|hàng|mỗi) tháng[^.?!]{0,20}(?:tuất|trợ cấp)', text) and not _has(r'bắt buộc|\d+ năm|đang hưởng', text):
        return (f'Theo khoản 1 Điều 110 {LAW}, người đóng bảo hiểm xã hội tự nguyện chết thì thân nhân được hưởng trợ cấp tuất một lần. '
                'Theo khoản 1 Điều 109 Luật này, đóng từ đủ 60 tháng thì có thêm trợ cấp mai táng. '
                f'Như vậy, không, người chỉ đóng tự nguyện mất thì thân nhân nhận tuất một lần, không có tuất hằng tháng. Đóng từ đủ 60 tháng thì có thêm tiền mai táng {vnd(10 * REFERENCE_LEVEL)}.')
    return None


MORE_RULES = (_rights, _agreements, _family_leave, _health_card, _job_support, _voluntary_death, _joining, _kept_years)
