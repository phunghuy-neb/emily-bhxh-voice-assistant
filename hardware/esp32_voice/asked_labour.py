"""Quy định trả lời đúng điều được hỏi, phần thêm sau vòng 7 của đợt hỏi rộng (23/12): giờ làm, nghỉ lễ, nghỉ việc riêng, hợp đồng lao động,
tuất, viện phí, đóng tự nguyện, thất nghiệp. Dạng hàng của _SAID giống asked_life: mẫu phải có, mẫu không được có, câu dữ kiện."""
import re

from asked_life import _JOBLESS, _ONCE, HEALTH, HOW_MANY, JOBS, LAW, _has, _said
from money import REFERENCE_LEVEL, vnd

LABOUR = 'Bộ luật Lao động số 45/2019/QH14'
HEALTH_DECREE = 'Nghị định số 188/2025/NĐ-CP'
VOLUNTARY = 'Nghị định số 159/2025/NĐ-CP'
JOB_DECREE = 'Nghị định số 374/2025/NĐ-CP'
FINES = 'Nghị định số 283/2026/NĐ-CP'
CARE = 'Thông tư số 01/2025/TT-BYT'
CIRCULAR = 'Thông tư số 12/2025/TT-BNV'
PAPERS = 'Thông tư số 25/2025/TT-BYT'
_CARD = r'bảo hiểm y tế|\bbhyt\b|\bthẻ\b'
_CAN = r'được không|có được|có đúng|đúng không|có phải|phải không|được chưa|có bị'
_OFF = r'triệu|\d+ (?:nghìn|đồng)'
_WORK = r'công ty|chủ|sếp|doanh nghiệp|\blàm\b|xưởng|nhà máy|quán'
_DIED = r'\bmất\b(?! (?:sức|khả năng|\d|bao|mấy|tiền|việc|thẻ|sổ|quyền|chế độ|trắng|gì|hết|luôn|phần|lương))|\bchết\b|qua đời|tử vong'
_NEED = ' Người mất phải đã đóng bắt buộc từ đủ 15 năm, đang hưởng lương hưu, hoặc mất do tai nạn lao động.'
_MONTHLY = vnd(0.5 * REFERENCE_LEVEL)

_SAID = (
    # ---- Giờ làm, giờ nghỉ ----
    ((r'nghỉ (?:giữa (?:giờ|ca|buổi)|giải lao|ăn (?:trưa|cơm|tối|ca))|(?:nghỉ|giờ) trưa', rf'bao lâu|{HOW_MANY}|có được|được không'), _OFF + r'|tai nạn|ngã|nuôi con|con (?:nhỏ|dưới)|hành kinh|kinh nguyệt|cho con bú',
     f'Theo khoản 1 Điều 109 {LABOUR}, làm từ 06 giờ trở lên trong một ngày thì được nghỉ giữa giờ ít nhất 30 phút liên tục, làm ban đêm thì ít nhất 45 phút. '
     'Như vậy, làm từ 6 giờ trở lên thì được nghỉ giữa giờ ít nhất 30 phút, ca đêm ít nhất 45 phút. Làm theo ca liên tục thì thời gian nghỉ này vẫn tính vào giờ làm việc.'),
    ((r'tăng ca|làm thêm(?: giờ)?|\bot\b', r'tối đa|nhiều nhất|không quá|giới hạn|\bquá\b', r'\bnăm\b|\btháng\b|\bngày\b'), _OFF + r'|lương|tiền',
     f'Theo khoản 2 và khoản 3 Điều 107 {LABOUR}, làm thêm phải được người lao động đồng ý, không quá 40 giờ trong một tháng và không quá 200 giờ trong một năm. '
     'Như vậy, tăng ca tối đa 40 giờ một tháng và 200 giờ một năm. Một số ngành như dệt may, da giày, điện tử, chế biến thủy sản thì được tới 300 giờ một năm. Bạn có quyền từ chối.'),
    # ---- Tiền lương, thưởng ----
    ((r'trừ (?:vào )?lương|khấu trừ|trừ tiền', r'bồi thường|\bđền\b|làm (?:hỏng|mất|vỡ|hư)|\bmáy\b', rf'tối đa|{HOW_MANY}|{_CAN}'), r'đi trễ|đi muộn',
     f'Theo Điều 102 {LABOUR}, công ty chỉ được trừ lương để bồi thường khi người lao động làm hư hỏng dụng cụ, thiết bị, tài sản. Mỗi tháng không được trừ quá 30% tiền lương thực trả. '
     'Như vậy, mỗi tháng công ty chỉ được trừ tối đa 30% lương thực nhận sau khi đã trích bảo hiểm và thuế. Bạn có quyền được biết lý do trừ.'),
    ((r'(?:chậm|trễ|nợ|không trả|chưa trả)[^.?!]{0,12}lương|lương[^.?!]{0,12}(?:chậm|trễ)', r'nghỉ (?:ngay|luôn|việc)|thôi việc|không (?:cần )?báo trước'), _OFF + r'|thất nghiệp|lương hưu',
     f'Theo điểm b khoản 2 Điều 35 {LABOUR}, không được trả đủ lương hoặc trả không đúng hạn thì được nghỉ việc mà không cần báo trước. Theo khoản 4 Điều 97 Bộ luật này, vì lý do bất khả kháng cũng không được chậm quá 30 ngày. '
     'Như vậy, công ty trả lương không đúng hạn là bạn được nghỉ ngay, không cần báo trước. Chỉ khi có lý do bất khả kháng thì công ty mới được chậm, và cũng không quá 30 ngày.'),
    ((r'thưởng (?:tết|cuối năm|lễ|tháng 13)|lương tháng 13|tiền thưởng', r'bắt buộc|có phải|phải (?:có|trả|thưởng)|có được|không (?:trả|có|thưởng)|đúng không'), _OFF + r'|đóng bảo hiểm',
     f'Theo Điều 104 {LABOUR}, thưởng căn cứ vào kết quả kinh doanh và mức độ hoàn thành công việc, quy chế thưởng do công ty quyết định và công bố công khai. '
     'Như vậy, luật không bắt buộc công ty phải thưởng Tết. Nhưng hợp đồng, thỏa ước hoặc quy chế thưởng đã ghi thì công ty phải trả đúng như đã ghi.'),
    # ---- Hợp đồng ----
    ((r'hợp đồng (?:miệng|bằng (?:miệng|lời)|lời nói)|thỏa thuận miệng|(?:nói|thỏa thuận) (?:bằng )?miệng', rf'giá trị|hợp lệ|{_CAN}|\bsao\b|thế nào'), _OFF + r'|bảo hiểm|tai nạn|bồi thường|điện giật|bị thương|\bngã\b|\blương\b|ốm',
     f'Theo Điều 14 {LABOUR}, hợp đồng lao động phải ký bằng văn bản, chỉ hợp đồng có thời hạn dưới 01 tháng mới được giao kết bằng lời nói. '
     'Như vậy, hợp đồng miệng chỉ có giá trị khi làm dưới 1 tháng. Làm từ 1 tháng trở lên thì bạn yêu cầu công ty ký hợp đồng bằng văn bản và giữ một bản.'),
    ((r'hợp đồng[^.?!]{0,25}(?:có thời hạn|xác định thời hạn|ngắn hạn|\d+ (?:năm|tháng))|ký[^.?!]{0,12}hợp đồng', r'(?:mấy|bao nhiêu|tối đa|hai|ba|2|3|\d) lần|lần thứ|nhiều lần|liên tục'), _OFF + r'|không xác định|thử việc|bảo hiểm|nghỉ hưu|cao tuổi',
     f'Theo điểm c khoản 2 Điều 20 {LABOUR}, hết hợp đồng xác định thời hạn thì chỉ được ký thêm 01 lần loại này, sau đó vẫn làm tiếp thì phải ký hợp đồng không xác định thời hạn. '
     'Như vậy, hợp đồng có thời hạn chỉ được ký tối đa 2 lần, mỗi lần không quá 36 tháng. Từ lần thứ ba phải là hợp đồng không xác định thời hạn, trừ người cao tuổi và vài trường hợp riêng.'),
    ((r'nghỉ hưu|về hưu|lương hưu|hưu rồi', r'đi làm (?:lại|tiếp|thêm)|làm (?:lại|tiếp)|nhận vào làm', r'hợp đồng'), _OFF + r'|đóng (?:lại )?(?:bảo hiểm|bhxh)|bảo hiểm|thất nghiệp|\bnước ngoài\b|chưa (?:có |hưởng |nhận )?lương hưu',
     f'Theo khoản 1 và khoản 2 Điều 149 {LABOUR}, người lao động cao tuổi và công ty được ký nhiều lần hợp đồng xác định thời hạn. Người đang có lương hưu vẫn được hưởng tiền lương theo hợp đồng mới. '
     'Như vậy, bạn ký hợp đồng lao động xác định thời hạn, ký lại nhiều lần cũng được. Lương hưu vẫn nhận đủ, cộng thêm tiền lương của công việc mới.'),
    ((r'đặt cọc|đóng (?:tiền )?cọc|tiền cọc|tiền thế chân|nộp tiền bảo đảm|giữ (?:tiền|lương) (?:cọc|tháng đầu)', rf'{_WORK}|nhận việc|xin việc'), r'nhà trọ|thuê nhà|phòng trọ|mua nhà',
     f'Theo khoản 2 Điều 17 {LABOUR}, công ty không được yêu cầu người lao động bảo đảm bằng tiền hoặc tài sản khác để thực hiện hợp đồng lao động. '
     'Như vậy, không, công ty bắt đặt cọc tiền khi nhận việc là sai luật. Bạn có quyền từ chối, đã nộp rồi thì yêu cầu trả lại và báo cơ quan lao động.'),
    # ---- Thôi việc ----
    ((r'báo trước', r'không (?:cho|đồng ý|duyệt|chịu|ký)[^.?!]{0,15}(?:nghỉ|đơn)?', rf'{_CAN}|\bsao\b|làm (?:gì|thế nào)'), _OFF + r'|thất nghiệp',
     f'Theo khoản 1 Điều 35 {LABOUR}, người lao động có quyền tự chấm dứt hợp đồng, chỉ cần báo trước 45 ngày với hợp đồng không xác định thời hạn, 30 ngày với hợp đồng từ 12 đến 36 tháng. '
     'Như vậy, có, đã báo trước đủ ngày thì bạn được nghỉ, không cần công ty đồng ý. Bạn giữ bằng chứng đã báo trước và yêu cầu công ty trả lương, trả sổ.'),
    ((r'quấy rối|sàm sỡ|đánh đập|bị đánh|chửi|nhục mạ|ngược đãi', r'nghỉ (?:việc )?(?:ngay|luôn)|nghỉ việc|thôi việc|báo trước'), _OFF + r'|thất nghiệp',
     f'Theo khoản 2 Điều 35 {LABOUR}, người bị ngược đãi, đánh đập, nhục mạ hoặc bị quấy rối tình dục tại nơi làm việc được nghỉ việc mà không cần báo trước. '
     'Như vậy, có, bạn được nghỉ việc ngay, không cần báo trước và vẫn là nghỉ đúng luật. Bạn giữ lại bằng chứng, rồi báo công đoàn hoặc cơ quan lao động.'),
    # ---- Lao động nữ, lao động trẻ ----
    ((r'mang thai|có bầu|\bbầu\b|con dưới 12 tháng|con nhỏ|nuôi con', r'ca đêm|làm đêm|ban đêm|tăng ca|làm thêm|công tác xa', rf'{_CAN}|phải làm|bắt'), _OFF + r'|lương|tiền',
     f'Theo khoản 1 Điều 137 {LABOUR}, công ty không được bắt làm đêm, làm thêm giờ, đi công tác xa với người mang thai từ tháng thứ 07 hoặc đang nuôi con dưới 12 tháng tuổi, trừ khi người đó đồng ý. '
     'Như vậy, không, mang thai từ tháng thứ 7 hoặc nuôi con dưới 12 tháng tuổi thì bạn không phải làm ca đêm, tăng ca hay đi công tác xa. Ở vùng cao, vùng sâu, hải đảo thì tính từ tháng thứ 6.'),
    # ---- Tử tuất ----
    ((r'\btuất\b', r'(?:bố|mẹ|cha|ba|má)[^.?!]{0,6}(?:vợ|chồng)|(?:nhạc|ông bà ngoại|ông bà nội)', _CAN + r'|được (?:nhận|hưởng)'), _OFF + r'|tự nguyện|một lần',
     f'Theo điểm d khoản 2 Điều 86 {LAW}, cha mẹ đẻ, cha mẹ của vợ hoặc chồng đủ tuổi nghỉ hưu mà người mất đang nuôi dưỡng thì được hưởng trợ cấp tuất hằng tháng. Theo khoản 3 Điều này, người đã có lương hưu thì không được. '
     f'Như vậy, có, cha mẹ của vợ hoặc chồng cũng được tuất hằng tháng, mỗi người {_MONTHLY}, nếu đủ tuổi nghỉ hưu và đang được người mất nuôi dưỡng.{_NEED}'),
    ((r'\btuất\b', r'hằng tháng|hàng tháng|mỗi tháng|\btháng\b', r'(?:lấy|nhận|lãnh|lĩnh|hưởng|chọn)[^.?!]{0,8}(?:một (?:lần|cục)|1 (?:lần|cục)|luôn)'), _OFF + r'|tự nguyện|bao nhiêu|đóng \d|trả lại|(?:đã|lỡ) (?:nhận|lấy|chọn)',
     f'Theo điểm c khoản 2 Điều 88 {LAW}, thân nhân thuộc diện hưởng tuất hằng tháng nhưng có nguyện vọng thì được nhận trợ cấp tuất một lần. '
     'Như vậy, được, gia đình có quyền chọn nhận tuất một lần thay cho tuất hằng tháng. Đã chọn một lần thì không còn tuất hằng tháng, nên có con nhỏ thì cộng thử số tiền hai cách trước khi quyết định.'),
    # ---- Lương hưu ----
    ((r'lương hưu', r'(?:thẻ|tài khoản)[^.?!]{0,15}(?:\bcon\b|\bcháu\b|\bvợ\b|\bchồng\b|người (?:nhà|khác|thân)|\bem\b|\banh\b|\bchị\b)'), _OFF + r'|bảo hiểm y tế|\bmất\b',
     f'Theo Điều 93 {LAW}, lương hưu được trả qua tài khoản ngân hàng của chính người hưởng, hoặc trả trực tiếp. '
     'Như vậy, không, tài khoản nhận lương hưu phải đứng tên chính người hưởng, không gửi vào thẻ của con cháu. Không tự đi nhận được thì làm giấy ủy quyền có chứng thực cho người nhà nhận thay.'),
    ((r'lương hưu', r'tự nguyện', r'định cư', r'nước ngoài|\bsang\b|\bqua\b'), _OFF,
     f'Theo khoản 1 Điều 115 {LAW}, người đóng tự nguyện đang hưởng lương hưu ra nước ngoài định cư nếu có nguyện vọng thì được hưởng trợ cấp một lần. '
     'Như vậy, lương hưu không tự mất, bạn có thể tiếp tục nhận, hoặc chọn nhận trợ cấp một lần. Chọn một lần thì nộp văn bản đề nghị kèm giấy tờ định cư có bản dịch công chứng.'),
    ((r'lương hưu', r'ở (?:luôn|hẳn)|định cư|sống (?:luôn|hẳn)', r'(?:sang|qua|đi|ra)[^.?!]{0,15}(?:mỹ|úc|canada|nhật|hàn|đức|pháp|anh|nước ngoài)'), _OFF + r'|tự nguyện',
     f'Theo Điều 76 {LAW}, người đang hưởng lương hưu ra nước ngoài định cư nếu có nguyện vọng thì được trợ cấp một lần. Hồ sơ hợp lệ được giải quyết trong 07 ngày làm việc. '
     'Như vậy, lương hưu không tự mất, ra nước ngoài định cư thì có thể tiếp tục nhận, hoặc chọn nhận trợ cấp một lần. Chọn một lần thì nộp văn bản đề nghị kèm giấy tờ định cư có bản dịch công chứng.'),
    ((r'lương hưu', r'quên|chưa (?:lĩnh|nhận|lãnh)|không (?:lĩnh|nhận|lãnh|đi lĩnh|đi nhận)|bỏ', r'\d+ tháng|mấy tháng|nhiều tháng|tháng trước', r'(?:trả|lĩnh|nhận|lãnh)[^.?!]{0,8}(?:lại|bù|đủ|tiếp)|có mất|\bmất không'), _OFF + r'|từ chối|\bchết\b|đi tù',
     f'Theo khoản 1 và khoản 3 Điều 75 {LAW}, lương hưu bị tạm dừng vì chưa xác minh được thông tin thì sau khi xác minh được trả tiếp, gồm cả tiền của thời gian chưa nhận. '
     'Như vậy, có, các tháng chưa lĩnh không bị mất mà được trả đủ. Bạn mang giấy tờ tùy thân đến cơ quan bảo hiểm xã hội hoặc nơi chi trả để nhận lại.'),
    # ---- Một lần ----
    ((r'đã rút|rút (?:một lần |1 lần |bảo hiểm )*(?:năm|hồi|từ|rồi|xong)|nhận một lần (?:năm|rồi)', r'(?:đi làm|đóng) (?:lại|tiếp)', r'cộng|tính (?:cả|luôn|thêm|gộp)|thời gian (?:cũ|trước)|năm (?:cũ|trước)'), _OFF,
     f'Theo khoản 3 Điều 70 {LAW}, tiền rút một lần đã tính theo số năm đã đóng, nên thời gian đó không còn để tính tiếp. '
     'Như vậy, không, thời gian đã rút một lần không được cộng lại, lương hưu chỉ tính từ lúc bạn đóng lại. Bạn cần đóng lại từ đủ 15 năm mới có lương hưu.'),
    # ---- Ốm đau ----
    ((r'ung thư|bệnh dài ngày|chữa trị dài ngày|bệnh hiểm nghèo|tâm thần|suy thận|lao', r'\bốm\b|nghỉ (?:việc|làm|dài|bệnh|chữa)', rf'tối đa|bao lâu|{HOW_MANY}|đến khi nào'), _OFF + rf'|{_ONCE}|\bcon\b|\bchết\b|\bmất\b|lương hưu|tai nạn|lao động nữ|giấy chuyển|\bvợ\b|\bchồng\b',
     f'Theo khoản 2 Điều 43 {LAW}, hết số ngày nghỉ ốm trong năm mà vẫn điều trị bệnh thuộc danh mục chữa trị dài ngày thì được hưởng tiếp. Theo khoản 3 Điều 45 Luật này, mức hưởng tiếp là 50%, 55% hoặc 65%. '
     'Như vậy, luật không giới hạn số ngày với bệnh cần chữa trị dài ngày, còn điều trị thì còn được hưởng. Những ngày đầu trong hạn được 75% lương, sau đó còn 50% nếu đóng dưới 15 năm, 55% nếu từ 15 năm, 65% nếu từ 30 năm.'),
    ((r'(?:hai|2|ba|3|cả hai|mấy) (?:con|đứa|bé|cháu)', r'cùng (?:ốm|bệnh|lúc|một lúc)|\bốm\b|bệnh', r'gấp (?:đôi|ba)|mỗi (?:con|đứa)|cộng|tính'), _OFF + r'|\d tuổi|tuất',
     f'Theo khoản 3 Điều 5 {CIRCULAR}, từ 2 con trở lên ốm cùng một thời gian thì tính theo số ngày thực tế nghỉ việc để chăm con. Theo khoản 1 Điều 44 Luật Bảo hiểm xã hội, số ngày tối đa trong năm tính riêng cho mỗi con. '
     'Như vậy, không tính gấp đôi, mỗi con có số ngày riêng, nhưng hai con ốm cùng một ngày thì ngày đó chỉ nghỉ và tính tiền một lần. Con thứ hai còn ốm tiếp thì bạn nghỉ tiếp theo số ngày của con đó.'),
    ((r'\bcon\b', r'\bốm\b|bệnh|nằm viện', r'(?:hết|quá|hơn|vượt)[^.?!]{0,12}(?:15|20) ngày|(?:15|20) ngày[^.?!]{0,15}(?:hết|rồi)', r'nghỉ (?:thêm|tiếp)|thì sao|có (?:được|lương|tiền)'), _OFF,
     f'Theo Điều 44 {LAW}, mỗi năm được nghỉ chăm con ốm tối đa 20 ngày nếu con dưới 03 tuổi, 15 ngày nếu con từ đủ 03 đến dưới 07 tuổi, cha và mẹ mỗi người có số ngày riêng. '
     'Như vậy, không, nghỉ hết số ngày này thì bảo hiểm xã hội không trả thêm cho bạn trong năm đó. Người kia cũng đóng bảo hiểm thì đổi sang nghỉ chăm con, hoặc bạn dùng phép năm, xin nghỉ không lương.'),
    ((r'giấy (?:nghỉ ốm|chứng nhận nghỉ|nghỉ việc|nghỉ bệnh|ra viện)|hồ sơ (?:nghỉ )?ốm|nghỉ ốm xong', r'\bnộp\b|\bhạn\b', r'bao lâu|mấy ngày|bao nhiêu ngày|khi nào|trễ|hạn'), _OFF + r'|thai sản|\btuất\b|nằm viện hết|phạt|công ty (?:không|chậm|chưa|nhận)',
     f'Theo khoản 1 Điều 48 {LAW}, người lao động nộp hồ sơ hưởng ốm đau cho công ty chậm nhất 45 ngày kể từ ngày trở lại làm việc. '
     'Như vậy, bạn phải nộp giấy cho công ty trong 45 ngày kể từ ngày đi làm lại. Nằm viện thì nộp giấy ra viện, khám ngoại trú thì nộp giấy chứng nhận nghỉ việc hưởng bảo hiểm xã hội.'),
    ((r'đánh nhau|ẩu đả|xô xát|bị đánh', r'\bốm\b|nghỉ (?:việc|làm|chữa)', _CAN + r'|được (?:hưởng|trả)'), _OFF + r'|công ty|nơi làm|\bcon\b|bảo hiểm y tế|đuổi|thất nghiệp',
     f'Theo khoản 2 Điều 42 {LAW}, không được hưởng ốm đau khi tự gây thương tích, dùng chất ma túy, hoặc đang nghỉ phép, nghỉ thai sản. '
     'Như vậy, đánh nhau không nằm trong các trường hợp bị loại, nên vẫn được xét hưởng ốm đau nếu không phải tự gây thương tích cho mình. Bạn cần giấy ra viện hoặc giấy chứng nhận nghỉ việc hưởng bảo hiểm xã hội.'),
    ((r'tai nạn|gãy|\bngã\b|\bté\b|trật|bong gân|trẹo|chấn thương|đứt dây chằng', r'cuối tuần|đi chơi|ở nhà|đá (?:bóng|banh|cầu)|du lịch|chủ nhật|ngày nghỉ|ngoài giờ|leo|chơi thể thao|cầu lông|chạy bộ', r'\bốm\b|nghỉ (?:việc|làm|chữa)', _CAN + r'|được (?:hưởng|trả)|có được'), _OFF + r'|tai nạn lao động|\bcon\b|bảo hiểm y tế|say|rượu',
     f'Theo điểm b khoản 1 Điều 42 {LAW}, nghỉ việc để điều trị tai nạn không phải tai nạn lao động thì được hưởng chế độ ốm đau. '
     'Như vậy, có, tai nạn ngoài giờ làm vẫn được hưởng ốm đau, mỗi ngày bằng 75% lương đóng bảo hiểm chia cho 24. Bạn cần giấy ra viện hoặc giấy chứng nhận nghỉ việc hưởng bảo hiểm xã hội.'),
    # ---- Thai sản ----
    ((r'(?:thai|bầu) yếu|dưỡng thai|động thai|dọa sảy|(?:bác sĩ|bệnh viện)[^.?!]{0,15}nằm nghỉ|nghỉ dưỡng thai', rf'khám|nghỉ|được|{HOW_MANY}'), _OFF + r'|đóng|đủ \d|điều kiện|nghỉ việc luôn|giấy (?:gì|nào|tờ)|loại giấy|\bgồm\b',
     f'Theo Điều 51 {LAW}, người mang thai được nghỉ khám thai tối đa 05 lần, mỗi lần không quá 02 ngày làm việc. Theo điểm a khoản 1 Điều 42 Luật này, nghỉ việc để điều trị bệnh thì hưởng chế độ ốm đau. '
     'Như vậy, đi khám thai thì mỗi lần được nghỉ tối đa 2 ngày, cả thai kỳ 5 lần. Còn nằm nghỉ dưỡng thai theo chỉ định của bác sĩ thì xin giấy chứng nhận nghỉ việc hưởng bảo hiểm xã hội để hưởng ốm đau.'),
    ((r'\b(?:mẹ|vợ)\b[^.?!]{0,12}(?:\bmất\b|\bchết\b|qua đời)', r'(?:sau|khi|lúc|vừa|mới) (?:khi )?(?:\w+ )?(?:sinh|đẻ)|thai sản', r'\bai\b|\bcha\b|\bbố\b|\bchồng\b|\btôi\b|\bbà\b|nuôi'), _OFF + r'|\btuất\b|mai táng',
     f'Theo khoản 5 Điều 53 {LAW}, mẹ đóng bảo hiểm bắt buộc mà mất sau khi sinh thì cha hoặc người trực tiếp nuôi dưỡng được nghỉ hưởng thai sản trong thời gian còn lại của người mẹ. '
     'Như vậy, cha của bé hoặc người trực tiếp nuôi bé được hưởng tiếp phần thai sản còn lại của người mẹ. Nếu người mẹ chưa đủ số tháng đóng thì người nuôi được nghỉ cho đến khi bé đủ 6 tháng tuổi.'),
    # ---- Thất nghiệp ----
    ((_JOBLESS, r'du học|đi học|học (?:đại học|cao học|nghề|tập)'), _OFF + r'|học phí|hỗ trợ|lái xe|tiền học|(?:\bcon\b|\bcháu\b|đứa)[^.?!,]{0,20}đi học',
     f'Theo điểm g khoản 4 và khoản 5 Điều 41 {JOBS}, đi học tập có thời hạn trên 12 tháng thì bị chấm dứt trợ cấp thất nghiệp, có báo thì thời gian chưa hưởng được bảo lưu. '
     'Như vậy, đi học trên 12 tháng thì bị dừng trợ cấp thất nghiệp, học ngắn hơn thì không bị. Bạn báo trung tâm dịch vụ việc làm trong 3 ngày làm việc để phần chưa hưởng được giữ cho lần sau.'),
    ((_JOBLESS, r'\bgiấu\b|không (?:khai|báo|thông báo)|chưa báo|\blén\b|\bim\b', r'có (?:việc|công ty nhận)|việc làm|đi làm|việc mới'), _OFF + r'|tìm (?:kiếm )?việc|hằng tháng|hàng tháng',
     f'Theo điểm c khoản 1 Điều 47 {FINES}, đang hưởng trợ cấp thất nghiệp mà có việc làm nhưng không thông báo thì bị phạt từ 1.000.000 đồng đến 2.000.000 đồng. Theo khoản 5 Điều 41 {JOBS}, không báo thì không được bảo lưu. '
     'Như vậy, bị phạt từ 1.000.000 đồng đến 2.000.000 đồng, phải trả lại tiền đã nhận sai và mất phần chưa hưởng. Có việc làm thì bạn báo trung tâm dịch vụ việc làm trong 3 ngày làm việc.'),
    ((_JOBLESS, r'\bnộp\b|làm (?:hồ sơ|đơn)|\bxin\b|hưởng|đăng ký', r'(?:tỉnh|nơi|chỗ|thành phố|quê)[^.?!]{0,12}khác|\bở quê\b|về quê|khác (?:tỉnh|nơi)'), _OFF + r'|đang (?:hưởng|nhận|lãnh)|chuyển (?:nơi|hồ sơ)|đang ở tỉnh',
     f'Theo khoản 2 Điều 14 {JOB_DECREE}, hồ sơ nộp cho tổ chức dịch vụ việc làm công tại địa phương nơi người lao động muốn nhận trợ cấp thất nghiệp. '
     'Như vậy, có, bạn nộp ở trung tâm dịch vụ việc làm của tỉnh nào mà bạn muốn nhận tiền, không bắt buộc ở nơi đã làm việc. Bạn nộp trong 3 tháng kể từ ngày nghỉ, nộp qua Cổng Dịch vụ công cũng được.'),
    ((_JOBLESS, r'(?:mới|đã) (?:nhận|hưởng|lãnh|lĩnh)[^.?!]{0,10}\d+ tháng|còn (?:lại )?\d+ tháng|\d+ tháng (?:kia|còn lại|chưa)', r'có (?:việc|công ty)|đi làm|việc (?:làm|mới)'), _OFF,
     f'Theo khoản 5 Điều 41 {JOBS}, có việc làm và đã thông báo thì dừng trợ cấp, thời gian đóng của phần chưa hưởng được bảo lưu cho lần sau. '
     'Như vậy, những tháng chưa nhận không mất mà được bảo lưu, cộng vào lần hưởng sau. Bạn phải báo trung tâm dịch vụ việc làm trong 3 ngày làm việc kể từ ngày có việc, không báo thì mất phần này.'),
    ((_JOBLESS, r'giúp việc|ô ?sin|osin'), _OFF,
     f'Theo khoản 2 Điều 31 {JOBS}, người giúp việc gia đình không thuộc đối tượng tham gia bảo hiểm thất nghiệp. '
     'Như vậy, không, làm giúp việc gia đình thì không đóng và cũng không có trợ cấp thất nghiệp. Bạn có thể đóng bảo hiểm xã hội tự nguyện để sau này có lương hưu.'),
    ((_JOBLESS, r'thai sản|nghỉ (?:sinh|đẻ)|mới sinh', r'hết (?:hạn )?hợp đồng|hợp đồng[^.?!]{0,12}hết'), _OFF + r'|cả hai|cùng lúc|đồng thời|trùng',
     f'Theo Điều 38 {JOBS}, hết hợp đồng là chấm dứt đúng luật, đã đóng từ đủ 12 tháng và nộp hồ sơ trong 03 tháng thì được hưởng trợ cấp thất nghiệp. '
     'Như vậy, có, hết hợp đồng khi đang nghỉ thai sản vẫn được trợ cấp thất nghiệp nếu đã đóng từ đủ 12 tháng. Bạn nộp hồ sơ trong 3 tháng kể từ ngày hết hợp đồng, tiền thai sản vẫn nhận đủ.'),
    # ---- Thẻ bảo hiểm y tế, viện phí ----
    ((_CARD, r'hết hạn|hết giá trị', r'nhập viện|vào viện|nằm viện|điều trị'), _OFF + r'|5 năm|nghỉ việc|trước khi|hôm trước|chưa (?:gia hạn|đóng)',
     f'Theo khoản 4 Điều 50 {HEALTH_DECREE}, đến khám lúc thẻ còn hạn mà đang điều trị thì thẻ hết hạn, quỹ vẫn thanh toán đến khi ra viện, tối đa 15 ngày. '
     'Như vậy, lúc nhập viện thẻ còn hạn thì vẫn được trả tiếp đến khi ra viện, tối đa 15 ngày kể từ ngày thẻ hết hạn. Lúc vào viện thẻ đã hết hạn rồi thì bạn phải tự trả, nên đóng nối tiếp ngay.'),
    ((r'viện phí|tiền viện|thanh toán (?:trực tiếp|lại)|hoàn tiền', r'giấy tờ|hồ sơ|cần (?:gì|những gì)|\bnộp gì'), _OFF + r'|thai sản|\btuất\b',
     f'Theo Điều 55 {HEALTH_DECREE}, hồ sơ gồm văn bản đề nghị thanh toán theo Mẫu số 10, bản chụp thẻ và giấy tờ tùy thân, giấy ra viện hoặc phiếu khám, đơn thuốc nếu có, hóa đơn và bảng kê chi phí. '
     'Như vậy, bạn cần đơn đề nghị, bản chụp thẻ bảo hiểm y tế và căn cước, giấy ra viện, đơn thuốc, hóa đơn và bảng kê chi phí. Bạn nộp cho cơ quan bảo hiểm xã hội.'),
    ((r'hiến máu', _CARD), _OFF,
     f'Theo điểm m khoản 3 Điều 12 {HEALTH}, chỉ người đã hiến bộ phận cơ thể mới được ngân sách nhà nước đóng bảo hiểm y tế. '
     'Như vậy, không, luật không có diện cấp thẻ bảo hiểm y tế miễn phí cho người hiến máu, chỉ người hiến thận, hiến gan mới được. Bạn mua thẻ theo hộ gia đình hoặc qua nơi làm việc.'),
    ((r'thuốc', r'ngoài danh mục|không (?:nằm |có )?trong danh mục|ngoài bảo hiểm'), _OFF + r'|hết thuốc|thiếu thuốc|hoàn',
     f'Theo khoản 1 Điều 21 {HEALTH}, quỹ chỉ trả tiền thuốc, thiết bị y tế thuộc phạm vi được hưởng. '
     'Như vậy, có, thuốc ngoài danh mục bảo hiểm thì bạn tự trả tiền. Bạn hỏi bác sĩ xem có loại trong danh mục thay thế được không, trước khi đồng ý dùng.'),
    ((r'phòng (?:máy lạnh|điều hòa|riêng|đơn|vip|dịch vụ)|giường (?:dịch vụ|tự nguyện)|theo yêu cầu', _CARD + r'|bảo hiểm'), r'bảo hiểm xã hội',
     f'Theo khoản 1 Điều 20 {HEALTH_DECREE}, khám chữa bệnh theo yêu cầu thì quỹ trả phần chi phí trong phạm vi được hưởng, phần chênh lệch người bệnh tự trả. '
     'Như vậy, bảo hiểm y tế chỉ trả phần theo giá bảo hiểm và mức hưởng của thẻ, phần chênh lệch của phòng theo yêu cầu thì bạn tự trả. Bạn hỏi bệnh viện mức chênh trước khi đăng ký.'),
    ((r'(?:giấy|phiếu) chuyển', r'(?:2|3|4|hai|ba|bốn) tuần|\d{2} ngày|(?:một|1|hai|2|ba|3) tháng(?! tuổi)|tháng trước|quá hạn|để lâu|hết hạn'), _OFF + r'|10 ngày|không (?:có |cần )?(?:giấy|phiếu)|tháng tuổi',
     f'Theo khoản 1 Điều 12 {CARE}, phiếu chuyển cơ sở khám bệnh, chữa bệnh có giá trị trong 10 ngày làm việc kể từ ngày ký. Theo khoản 2 Điều này, bệnh thuộc Phụ lục III thì dùng được 01 năm. '
     'Như vậy, không, giấy chuyển viện chỉ dùng được 10 ngày làm việc, để quá hạn thì bạn phải xin lại giấy mới. Bệnh thuộc Phụ lục III của Thông tư này thì giấy dùng được 1 năm.'),
    ((r'(?:giấy|phiếu) chuyển', r'cả năm|(?:một|1) năm|12 tháng'), _OFF,
     f'Theo khoản 2 Điều 12 {CARE}, người mắc bệnh thuộc Phụ lục III của Thông tư này được dùng phiếu chuyển cơ sở khám bệnh, chữa bệnh trong 01 năm kể từ ngày ký. '
     'Như vậy, bệnh có tên trong Phụ lục III thì giấy chuyển dùng được 1 năm, còn bệnh khác chỉ 10 ngày làm việc. Bạn hỏi bác sĩ nơi chuyển xem bệnh của mình có trong danh mục này không.'),
    ((r'trạm y tế|trạm xá', rf'được trả|{HOW_MANY}|có được|được không|mất tiền'), _OFF + r'|đăng ký ban đầu|giấy chuyển|thuốc',
     f'Theo khoản 1 và khoản 4 Điều 22 {HEALTH}, khám ở trạm y tế được trả 100% chi phí trong phạm vi được hưởng, khác nơi đăng ký vẫn được hưởng. '
     'Như vậy, khám ở trạm y tế xã, phường thì được bảo hiểm y tế trả 100%, đi công tác, ở nơi khác cũng vậy. Bạn mang căn cước hoặc mở thẻ trên VssID, VNeID.'),
    ((r'\bsinh\b|\bđẻ\b|\bmổ đẻ\b|đỡ đẻ', r'viện phí|bệnh viện|bảo hiểm y tế|bhyt', rf'được trả|{HOW_MANY} (?:phần trăm|%)|chi trả|có trả'), _OFF + r'|học sinh|sinh viên|ống nghiệm|vô sinh|thai sản|trái tuyến|không đúng',
     f'Theo điểm a khoản 1 Điều 21 và khoản 1 Điều 22 {HEALTH}, sinh con được quỹ bảo hiểm y tế thanh toán, đa số người tham gia được 80% khi khám đúng quy định. '
     'Như vậy, viện phí sinh con được bảo hiểm y tế trả 80% khi đúng quy định, bạn tự trả 20% và phần dịch vụ theo yêu cầu. Tiền thai sản là khoản riêng của bảo hiểm xã hội, vẫn nhận đủ.'),
    # ---- Bắt buộc và tự nguyện ----
    ((r'giúp việc|ô ?sin|osin', r'bảo hiểm', r'\bai\b|có (?:phải|được)|chủ nhà|đóng'), _OFF + r'|thất nghiệp|tai nạn',
     f'Theo điểm b khoản 7 Điều 2 {LAW}, người giúp việc gia đình không thuộc diện đóng bắt buộc. Theo khoản 2 Điều 163 {LABOUR}, chủ nhà phải trả tiền bảo hiểm xã hội, bảo hiểm y tế cho người giúp việc tự tham gia. '
     'Như vậy, chủ nhà trả thêm tiền bảo hiểm vào lương, rồi người giúp việc tự đóng bảo hiểm xã hội tự nguyện và mua bảo hiểm y tế. Hai bên nên ghi rõ khoản này trong hợp đồng.'),
    ((r'xuất khẩu lao động|(?:đi )?làm việc ở nước ngoài|lao động nước ngoài theo hợp đồng', r'đóng', rf'thế nào|{HOW_MANY}|\bsao\b|mức|ở đâu'), _OFF + rf'|{_ONCE}|y tế|thất nghiệp',
     f'Theo khoản 2 Điều 33 {LAW}, người Việt Nam đi làm việc ở nước ngoài theo hợp đồng đóng 22% tiền lương làm căn cứ đóng vào quỹ hưu trí và tử tuất. '
     'Như vậy, bạn đóng 22% mức lương mình chọn, từ 1 đến 20 lần mức tham chiếu, đóng 3, 6, 12 tháng một lần hoặc một lần cho cả hợp đồng. Thời gian này được cộng để tính lương hưu.'),
    ((r'tự nguyện', r'(?:một|1) lần', r'(?:nhiều|mấy|\d+|hai|ba|bốn|năm) năm[^.?!]{0,8}(?:sau|tới|liền|luôn)|trước (?:nhiều|\d+|mấy) năm'), _OFF + r'|còn thiếu|cho đủ',
     f'Theo khoản 1 Điều 6 {VOLUNTARY}, người đóng tự nguyện được đóng một lần cho nhiều năm về sau nhưng không quá 5 năm, tức 60 tháng. '
     'Như vậy, có, bạn được đóng một lần cho tối đa 5 năm về sau, và số tiền thấp hơn đóng từng tháng vì được chiết khấu lãi. Bạn đăng ký với cơ quan bảo hiểm xã hội.'),
    ((r'tự nguyện', r'tai nạn lao động|tai nạn khi (?:đang )?làm', _CAN + r'|được gì|có (?:gì|chế độ|trợ cấp)'), _OFF,
     f'Theo điểm d khoản 3 Điều 4 {LAW}, bảo hiểm xã hội tự nguyện có trợ cấp thai sản, hưu trí, tử tuất và bảo hiểm tai nạn lao động theo Luật An toàn, vệ sinh lao động. '
     'Như vậy, có, nhưng chỉ khi bạn đã tham gia thêm bảo hiểm tai nạn lao động tự nguyện, còn chỉ đóng hưu trí thì không có khoản này. Viện phí thì dùng thẻ bảo hiểm y tế.'),
    # ---- Khiếu nại ----
    ((r'không đồng ý|không phục|\bsai\b|khiếu nại|không đúng|tính thiếu', r'quyết định|lương hưu|trợ cấp|chế độ', r'khiếu nại|ở đâu|làm (?:sao|gì|thế nào)|kiện|bao lâu'), _OFF + r'|công ty|sa thải|kỷ luật|\bsổ\b|thất nghiệp|y tế|bhyt',
     f'Theo khoản 3 Điều 130 {LAW}, thấy quyết định về bảo hiểm xã hội trái luật thì khiếu nại lần đầu đến người đã ra quyết định, không đồng ý thì khiếu nại lần hai lên cấp trên trực tiếp, hoặc khởi kiện tại Tòa án. '
     'Như vậy, bạn gửi đơn khiếu nại đến cơ quan bảo hiểm xã hội đã ra quyết định, kèm sổ bảo hiểm và giấy tờ chứng minh. Không đồng ý với trả lời thì gửi lên cấp trên hoặc kiện ra Tòa án.'),
)

# Xét trước dữ kiện cũ: dữ kiện cũ trả lời chuyện gần đó chứ không đúng điều được hỏi.
_FIRST = (
    # Hàng nêu rõ một chữ trong câu hỏi thì đứng trước hàng chung.
    ((r'(?:bác sĩ|phòng khám|bệnh viện) (?:tư|ngoài|tư nhân)|phòng mạch', r'giấy', r'không (?:dùng|nhận|chấp nhận|hợp lệ|được tính|có giá trị)', r'đúng không|đúng hay|có đúng'), _OFF + r'|chuyển (?:viện|tuyến)|trái tuyến',
     f'Theo khoản 3 Điều 10 {PAPERS}, giấy chứng nhận nghỉ việc hưởng bảo hiểm xã hội do cơ sở khám bệnh, chữa bệnh nơi người bệnh khám cấp, không phân biệt công hay tư. '
     'Như vậy, không đúng, giấy của phòng khám tư vẫn dùng được, miễn là đúng mẫu giấy chứng nhận nghỉ việc hưởng bảo hiểm xã hội. Đơn thuốc hay giấy viết tay thì công ty không nhận là đúng.'),
    ((r'(?:bác sĩ|phòng khám|bệnh viện) (?:tư|ngoài|tư nhân)|phòng mạch', r'giấy|\bốm\b|nghỉ', _CAN + r'|chấp nhận|được (?:hưởng|trả)|hợp lệ'), _OFF + r'|chuyển (?:viện|tuyến)|trái tuyến|thẻ',
     f'Theo khoản 3 Điều 10 {PAPERS}, giấy chứng nhận nghỉ việc hưởng bảo hiểm xã hội do cơ sở khám bệnh, chữa bệnh nơi người bệnh khám cấp. '
     'Như vậy, có, phòng khám tư đã được cấp phép vẫn cấp được giấy này, miễn là đúng mẫu giấy chứng nhận nghỉ việc hưởng bảo hiểm xã hội. Đơn thuốc hay giấy bác sĩ viết tay thì không được chấp nhận.'),
    ((r'(?:\bcon\b|\bbé\b|\bcháu\b)[^.?!]{0,25}(?:' + _DIED + r'|không (?:giữ|qua) được)', r'\bsinh\b|\bđẻ\b|sơ sinh', r'đi làm (?:lại )?(?:sớm|ngay|luôn)|đi làm lại'), _OFF + r'|sảy|\btuất\b|mai táng|thai chết|chết lưu|(?:mẹ|vợ) (?:\w+ )?(?:mất|chết)|(?:\d|một|hai|ba) tuổi|con (?:đầu|thứ|lớn)',
     f'Theo khoản 1 Điều 53 {LAW} và khoản 1 Điều 139 {LABOUR}, lao động nữ sinh con được nghỉ thai sản 06 tháng, luật hiện nay không rút ngắn khi con mất. '
     'Như vậy, không, bạn không phải đi làm lại sớm, vẫn được nghỉ thai sản đủ 6 tháng và nhận đủ tiền. Hồ sơ là giấy khai sinh, giấy chứng sinh, hoặc giấy ra viện có ghi thông tin con mất.'),
    ((r'(?:\bcon\b|\bbé\b|\bcháu\b)[^.?!]{0,25}(?:' + _DIED + r'|không (?:giữ|qua) được)', r'\bsinh\b|\bđẻ\b|sơ sinh', rf'nghỉ|thai sản|{HOW_MANY} tháng'), _OFF + r'|sảy|\btuất\b|mai táng|thai chết|chết lưu|(?:mẹ|vợ) (?:\w+ )?(?:mất|chết)|(?:\d|một|hai|ba) tuổi|con (?:đầu|thứ|lớn)|tỷ lệ|\d ?%|bao nhiêu tiền|được bao nhiêu\b(?! tháng)',
     f'Theo khoản 1 Điều 53 {LAW} và khoản 1 Điều 139 {LABOUR}, lao động nữ sinh con được nghỉ thai sản 06 tháng, luật hiện nay không rút ngắn khi con mất. '
     'Như vậy, người mẹ vẫn được nghỉ thai sản đủ 6 tháng và nhận đủ tiền như sinh con. Hồ sơ là giấy khai sinh, giấy chứng sinh, hoặc giấy ra viện có ghi thông tin con mất.'),
    ((r'tự nguyện', r'(?:cao|nhiều) nhất|tối đa', rf'{HOW_MANY}|mức', r'đóng'), r'hỗ trợ|lương hưu|thấp nhất|năm|một lần',
     f'Theo khoản 2 Điều 31 {LAW}, thu nhập chọn đóng tự nguyện cao nhất bằng 20 lần mức tham chiếu, tức {vnd(20 * REFERENCE_LEVEL)}. Theo khoản 1 Điều 36 Luật này, mỗi tháng đóng 22% mức đã chọn. '
     f'Như vậy, mức đóng tự nguyện cao nhất là {vnd(0.22 * 20 * REFERENCE_LEVEL)} một tháng. Bạn được chọn mức thấp hơn cho vừa túi tiền và đổi lại khi cần.'),
    ((r'mang thai|có bầu|\bbầu\b', r'(?:tháng thứ |thứ )(?:7|8|9|bảy|tám|chín)|(?:7|8|9) tháng|con (?:dưới 12 tháng|nhỏ)', r'ca đêm|làm đêm|ban đêm|tăng ca|làm thêm|công tác xa', r'từ chối|có quyền'), _OFF,
     f'Theo khoản 1 Điều 137 {LABOUR}, công ty không được bắt làm đêm, làm thêm giờ, đi công tác xa với người mang thai từ tháng thứ 07, trừ khi người đó đồng ý. '
     'Như vậy, có, bạn được quyền từ chối làm đêm, tăng ca, đi công tác xa mà không bị coi là vi phạm. Bạn báo cho công ty biết mình đã mang thai từ tháng thứ 7, kèm giấy khám thai.'),
    ((r'trừ (?:hết|cả|sạch|toàn bộ|nguyên)|(?:hết|cả|toàn bộ|nguyên) (?:tháng )?(?:tiền )?lương', r'\btrừ\b', r'bồi thường|\bđền\b|làm (?:hỏng|mất|vỡ|hư)|\bmáy\b'), r'đi trễ|đi muộn',
     f'Theo khoản 3 Điều 102 {LABOUR}, mỗi tháng công ty không được trừ quá 30% tiền lương thực trả, và chỉ được trừ để bồi thường khi người lao động làm hư hỏng dụng cụ, thiết bị, tài sản. '
     'Như vậy, không, công ty không được trừ hết lương, mỗi tháng chỉ được trừ tối đa 30% lương thực nhận. Bạn có quyền được biết lý do trừ và yêu cầu trả lại phần trừ quá mức.'),
    ((r'hợp đồng', r'lần (?:thứ )?(?:hai|2|ba|3)|(?:hai|2) lần', r'(?:ký|bắt|cho)[^.?!]{0,15}(?:tiếp|nữa|thêm)|lần (?:thứ )?(?:ba|3)', r'đúng (?:không|luật)|có được|được không|hợp lệ'), _OFF + r'|không xác định|thử việc|bảo hiểm|nghỉ hưu|cao tuổi|lương hưu',
     f'Theo điểm c khoản 2 Điều 20 {LABOUR}, hết hợp đồng xác định thời hạn thì chỉ được ký thêm 01 lần loại này, sau đó vẫn làm tiếp thì phải ký hợp đồng không xác định thời hạn. '
     'Như vậy, không, đã ký 2 lần có thời hạn thì lần thứ ba công ty phải ký hợp đồng không xác định thời hạn với bạn. Người cao tuổi và vài trường hợp riêng thì được ký tiếp có thời hạn.'),
    ((r'công ty', r'\bốm\b|nghỉ bệnh', r'bao lâu|mấy ngày|bao nhiêu ngày|khi nào', r'nộp[^.?!]{0,15}(?:cho|lên|sang)[^.?!]{0,12}(?:cơ quan|bảo hiểm|bhxh)'), _OFF,
     f'Theo khoản 2 Điều 48 {LAW}, công ty phải nộp hồ sơ ốm đau cho cơ quan bảo hiểm xã hội trong 07 ngày làm việc kể từ ngày nhận đủ hồ sơ của người lao động. '
     'Như vậy, công ty có 7 ngày làm việc để nộp, sau đó cơ quan bảo hiểm xã hội giải quyết trong 7 ngày làm việc nữa. Quá hạn mà chưa có tiền thì bạn hỏi công ty ngày đã nộp hồ sơ.'),
    ((r'hiến (?:thận|gan|tạng|mô|giác mạc|bộ phận)', r'phần trăm|%|mức hưởng|khám|thẻ'), _OFF + r'|\bnghỉ\b|ốm đau',
     f'Theo điểm m khoản 3 Điều 12 {HEALTH}, người đã hiến bộ phận cơ thể được ngân sách nhà nước đóng bảo hiểm y tế. Nhóm này không nằm trong diện 100% hay 95% tại khoản 1 Điều 22 Luật này. '
     'Như vậy, người đã hiến thận, hiến gan được cấp thẻ miễn phí và được trả 80% chi phí khi khám đúng quy định. Bạn nộp giấy ra viện có ghi việc hiến để được cấp thẻ.'),
)

_HOLIDAYS = ((r'quốc khánh|(?:2/9|mùng 2 tháng 9)', 'Quốc khánh', '02 ngày', 'gồm ngày 02 tháng 9 và 1 ngày liền trước hoặc liền sau'),
             (r'tết (?:âm|ta|nguyên đán|cổ truyền)|\btết (?:thì )?(?:được |mình |em |công ty )*(?:cho )?nghỉ|nghỉ tết(?! (?:dương|tây))', 'Tết Âm lịch', '05 ngày', 'lịch nghỉ cụ thể do Thủ tướng Chính phủ quyết định từng năm'),
             (r'tết (?:dương|tây)|1/1', 'Tết Dương lịch', '01 ngày', 'là ngày 01 tháng 01'),
             (r'giỗ tổ|hùng vương', 'Giỗ Tổ Hùng Vương', '01 ngày', 'là ngày 10 tháng 3 âm lịch'),
             (r'30/4|giải phóng|chiến thắng', 'Ngày Chiến thắng', '01 ngày', 'là ngày 30 tháng 4'),
             (r'1/5|quốc tế lao động', 'Ngày Quốc tế lao động', '01 ngày', 'là ngày 01 tháng 5'))


def _holiday(text: str) -> str | None:
    """Nghỉ lễ nào mấy ngày (khoản 1 Điều 112 Bộ luật Lao động)."""
    if not (_has(r'nghỉ', text) and _has(rf'{HOW_MANY}|bao lâu', text)) or _has(r'lương (?:gấp|bao nhiêu)|trả (?:bao nhiêu|mấy)|gấp|làm (?:ngày )?(?:lễ|tết)|thai sản|\bốm\b|thất nghiệp|' + _OFF, text):
        return None
    for pattern, name, days, when in _HOLIDAYS:
        if _has(pattern, text):
            return f'Theo khoản 1 Điều 112 {LABOUR}, {name} người lao động được nghỉ {days} và hưởng nguyên lương. Như vậy, {name} được nghỉ {int(days[:2])} ngày có lương, {when}.'
    if _has(r'(?:ngày|nghỉ) lễ|lễ,? tết|(?:một|1|mỗi) năm[^.?!]{0,20}(?:lễ|tết)', text):
        return (f'Theo khoản 1 Điều 112 {LABOUR}, một năm có 11 ngày nghỉ lễ, tết hưởng nguyên lương. Như vậy, mỗi năm được nghỉ lễ, tết 11 ngày có lương, gồm Tết Âm lịch 5 ngày, Quốc khánh 2 ngày. '
                'Tết Dương lịch, Giỗ Tổ Hùng Vương, 30 tháng 4 và 1 tháng 5 mỗi dịp 1 ngày.')
    return None


_KIN = r'(?:ông|bà) (?:nội|ngoại)|(?:anh|chị|em)(?: (?:trai|gái|ruột))+|\b(?:anh|chị|em) (?:tôi|em)\b'
_WED = r'\bcưới\b|kết hôn|đám cưới|lấy (?:vợ|chồng)'


def _family_leave(text: str) -> str | None:
    """Nghỉ việc riêng khi cưới, khi người thân mất: ai thì có lương, ai thì không (Điều 115 Bộ luật Lao động)."""
    if not (_has(r'nghỉ', text) and _has(rf'{HOW_MANY}|bao lâu|có lương|có được', text)) or _has(r'\bsinh\b|\bđẻ\b|sơ sinh|thai sản|\btuất\b|mai táng|lương hưu|thất nghiệp|một lần|' + _OFF, text):
        return None
    wedding, funeral = _has(_WED, text), _has(_DIED + r'|đám (?:tang|ma)|\btang\b', text)
    if wedding == funeral:
        return None
    if wedding and _has(rf'\bcon\b[^.?!]{{0,12}}(?:{_WED})', text):
        return f'Theo khoản 1 Điều 115 {LABOUR}, con kết hôn thì được nghỉ 01 ngày hưởng nguyên lương. Như vậy, con cưới thì bạn được nghỉ 1 ngày có lương, chỉ cần báo trước cho công ty.'
    if _has(_KIN, text) or (wedding and _has(r'\b(?:bố|mẹ|cha|ba|má)\b(?! \w+ cho)', text)):
        event = 'cha mẹ, anh chị em ruột kết hôn' if wedding else 'ông bà, anh chị em ruột mất'
        return (f'Theo khoản 2 Điều 115 {LABOUR}, khi {event} thì được nghỉ 01 ngày không hưởng lương và phải báo cho công ty. '
                f'Như vậy, bạn được nghỉ 1 ngày không hưởng lương khi {event}. Cần nghỉ thêm hoặc muốn có lương thì thỏa thuận với công ty, hay dùng phép năm.')
    if wedding:
        return f'Theo khoản 1 Điều 115 {LABOUR}, kết hôn thì được nghỉ 03 ngày hưởng nguyên lương. Như vậy, bạn cưới thì được nghỉ 3 ngày có lương, chỉ cần báo trước cho công ty.'
    if _has(r'\b(?:bố|mẹ|cha|ba|má|vợ|chồng|con)\b', text):
        return (f'Theo khoản 1 Điều 115 {LABOUR}, cha mẹ đẻ, cha mẹ của vợ hoặc chồng, vợ, chồng, con mất thì được nghỉ 03 ngày hưởng nguyên lương. '
                'Như vậy, bạn được nghỉ 3 ngày có lương để lo việc tang, và phải báo cho công ty.')
    return None


def _young_worker(text: str) -> str | None:
    """Mấy tuổi được đi làm (Điều 143, 145 Bộ luật Lao động)."""
    age = re.search(r'\b(1[0-7]) tuổi', text)
    if not (age and _has(r'đi làm|làm (?:thêm|việc|phục vụ|công nhân)|nhận vào làm|tuyển|\bphụ (?:quán|bán|việc|hồ|bếp|xe)|bưng bê', text) and _has(_CAN, text)) or _has(r'bảo hiểm|\btuất\b|\bbố\b|\bmẹ\b|' + _OFF, text):
        return None
    years = int(age[1])
    if years >= 15:
        said = f'có, {years} tuổi được đi làm và ký hợp đồng lao động, nhưng không được làm việc nặng, độc hại, hoặc ở vũ trường, quán bar, karaoke. Chưa đủ 18 tuổi thì chỉ làm tối đa 8 giờ một ngày, 40 giờ một tuần'
        return f'Theo khoản 2 Điều 143 {LABOUR}, người từ đủ 15 tuổi đến chưa đủ 18 tuổi được đi làm, trừ các công việc và nơi làm việc bị cấm tại Điều 147. Như vậy, {said}.'
    said = (f'{years} tuổi chỉ được làm công việc nhẹ trong danh mục, và phải có cha mẹ hoặc người giám hộ cùng ký hợp đồng' if years >= 13
            else f'không, {years} tuổi thì chưa được đi làm, trừ công việc nghệ thuật, thể dục, thể thao được cơ quan lao động cấp tỉnh đồng ý')
    return f'Theo Điều 145 {LABOUR}, người từ đủ 13 đến chưa đủ 15 tuổi chỉ được làm công việc nhẹ, dưới 13 tuổi thì không được tuyển dụng. Như vậy, {said}.'


def _too_young_to_join(text: str) -> str | None:
    """Bao nhiêu tuổi thì được đóng tự nguyện (điểm a khoản 4 Điều 2)."""
    age = re.search(r'\b(\d{1,2}) tuổi', text)
    if not (age and int(age[1]) < 18 and _has(r'tự nguyện', text) and _has(r'đóng|tham gia|\bmua\b', text)) or _has(_OFF + r'|\bmất\b|chết|tuất', text):
        return None
    years = int(age[1])
    said = f'có, {years} tuổi được đóng bảo hiểm xã hội tự nguyện nếu không thuộc diện bắt buộc' if years >= 15 else f'không, {years} tuổi chưa được, phải từ đủ 15 tuổi mới được đóng bảo hiểm xã hội tự nguyện'
    return f'Theo điểm a khoản 4 Điều 2 {LAW}, công dân Việt Nam từ đủ 15 tuổi trở lên không thuộc diện bắt buộc thì được đóng tự nguyện. Như vậy, {said}.'


def _wife_or_husband(text: str) -> str | None:
    """Vợ hoặc chồng chưa tới tuổi nghỉ hưu có được tuất hằng tháng không (điểm c khoản 2 Điều 86)."""
    age = re.search(r'\b(vợ|chồng)\b[^.?!\d]{0,15}(\d{2}) tuổi', text, re.I)
    if not (age and _has(r'\btuất\b', text) and _has(_CAN, text)) or _has(_OFF + r'|một lần|tự nguyện|con \d|\d{2} ?%', text):
        return None
    who, years, need = age[1].lower(), int(age[2]), {'vợ': 57, 'chồng': 61}[age[1].lower()]
    if years >= need:
        return None
    return (f'Theo điểm c khoản 2 Điều 86 {LAW}, vợ hoặc chồng phải đủ tuổi nghỉ hưu, hoặc suy giảm khả năng lao động từ 81%, thì mới được hưởng tuất hằng tháng. '
            f'Như vậy, không, {who} mới {years} tuổi, chưa đủ tuổi nghỉ hưu nên không được tuất hằng tháng. Con dưới 18 tuổi thì được, còn không ai đủ điều kiện thì gia đình nhận tuất một lần.')


def _family_pays_the_rest(text: str) -> str | None:
    """Người mất còn thiếu ít tháng mới đủ 15 năm, gia đình đóng tiếp để có tuất hằng tháng (khoản 7 Điều 33)."""
    paid = re.search(r'đóng[^.?!\d]{0,15}(1[0-4]) năm(?: (\d{1,2}) tháng)?', text, re.I)
    if not (paid and _has(_DIED, text) and _has(r'(?:đóng|nộp) (?:bù|thêm|nốt|tiếp|cho đủ)|\bbù\b', text)) or _has(_OFF, text):
        return None
    lack = 180 - 12 * int(paid[1]) - int(paid[2] or 0)
    said = (f'có, còn thiếu {lack} tháng là trong mức 6 tháng, nên gia đình được đóng tiếp một lần cho đủ 15 năm rồi hưởng tuất hằng tháng. Mỗi tháng đóng 22% mức lương trước khi người đó mất' if lack <= 6
            else f'không, còn thiếu {lack} tháng, quá mức 06 tháng nên gia đình không được đóng bù. Trường hợp này gia đình nhận tuất một lần')
    return (f'Theo khoản 7 Điều 33 {LAW}, còn thiếu tối đa 06 tháng để đủ điều kiện hưởng tuất hằng tháng thì thân nhân được đóng tiếp một lần cho số tháng còn thiếu. Như vậy, {said}.')


def _paid_too_little_for_monthly(text: str) -> str | None:
    """Đóng chưa đủ 15 năm mà mất vì bệnh: gia đình được tuất một lần và mai táng, không có tuất hằng tháng (Điều 85, 88, 89)."""
    paid = re.search(r'đóng[^.?!\d]{0,15}(\d{1,2}) năm', text, re.I)
    if not (paid and int(paid[1]) < 15 and _has(_DIED, text) and _has(rf'{HOW_MANY}|được (?:gì|nhận|hưởng)|có được|\btuất\b', text)) or \
            _has(r'\btriệu\b|tai nạn lao động|bệnh nghề nghiệp|đang (?:hưởng|nhận|lĩnh) lương hưu|tự nguyện|thẻ|\bsổ\b|bình quân', text):
        return None
    years = int(paid[1])
    return (f'Theo điểm a khoản 2 Điều 88 {LAW}, đóng chưa đủ 15 năm thì gia đình nhận trợ cấp tuất một lần. Theo Điều 89 Luật này, mỗi năm đóng từ năm 2014 được 2 tháng bình quân tiền lương, trước năm 2014 được 1,5 tháng, thấp nhất là 3 tháng. '
            f'Như vậy, đóng {years} năm thì không có tuất hằng tháng, gia đình nhận tuất một lần, khoảng {2 * years} tháng bình quân tiền lương nếu đóng toàn bộ từ năm 2014. '
            f'Người lo mai táng được nhận thêm {vnd(10 * REFERENCE_LEVEL)}.')


def _not_yet_a_year(text: str) -> str | None:
    """Nghỉ việc chưa đủ 12 tháng, hoặc bắt đầu đóng từ 01/7/2025, mà hỏi rút một lần (điểm đ khoản 1 Điều 70)."""
    if not (_has(_ONCE, text) and _has(r'được chưa|được không|có được|được rút', text)) or _has(_OFF + r'|ung thư|bại liệt|xơ gan|lao nặng|\baids\b|\bhiv\b|định cư|nước ngoài|\d{2} ?%|đủ tuổi|thất nghiệp|\d{2} tuổi', text):
        return None
    law = f'Theo điểm đ khoản 1 Điều 70 {LAW}, người đã đóng trước ngày 01/7/2025 và đóng chưa đủ 20 năm thì sau 12 tháng không tham gia bảo hiểm xã hội mới được rút một lần. '
    start = re.search(r'(?:đóng|vào làm|đi làm|bắt đầu(?: đi)? làm) (?:bảo hiểm )?(?:xã hội )?từ (?:tháng )?(\d{1,2})(?: năm |/)(20\d\d)', text, re.I)
    if start and (int(start[2]), int(start[1])) >= (2025, 7):
        return (f'{law}Như vậy, không, bạn bắt đầu đóng từ tháng {int(start[1])} năm {start[2]}, sau ngày 01/7/2025, nên nghỉ đủ 12 tháng cũng không được rút một lần theo diện này. '
                'Thời gian đã đóng được giữ lại và cộng tiếp khi bạn đi làm.')
    waited = re.search(r'nghỉ (?:việc|làm)?(?: được| đã)?\s*(\d{1,2}) tháng', text, re.I)
    if waited and int(waited[1]) >= 12:
        paid = re.search(r'đóng[^.?!\d]{0,20}(\d{1,2}) năm(?! \d)', text, re.I)
        if paid and int(paid[1]) < 20:
            return (f'{law}Như vậy, có, bạn đã nghỉ {int(waited[1])} tháng và mới đóng {int(paid[1])} năm nên được rút một lần, nếu bắt đầu đóng trước ngày 01/7/2025. '
                    + ('Nhưng đã đủ 15 năm thì nên giữ lại, đến tuổi là có lương hưu hằng tháng.' if int(paid[1]) >= 15 else 'Nên cân nhắc giữ lại, vì đóng tiếp cho đủ 15 năm là có lương hưu khi đủ tuổi.'))
        return None
    if waited and int(waited[1]) < 12:
        left = 12 - int(waited[1])
        paid = re.search(r'đóng[^.?!\d]{0,20}(\d{1,2}) năm(?! \d)', text, re.I)
        worth = (f' Đủ thời gian thì mỗi năm đóng từ năm 2014 được 2 tháng bình quân tiền lương, {int(paid[1])} năm là khoảng {2 * int(paid[1])} tháng.'
                 if paid and _has(rf'{HOW_MANY} tiền|được (?:khoảng )?{HOW_MANY}', text) else ' Trong thời gian đó không đóng bắt buộc hay tự nguyện.')
        return f'{law}Như vậy, chưa được, bạn mới nghỉ {int(waited[1])} tháng, phải chờ thêm {left} tháng nữa cho đủ 12 tháng.{worth}'
    return None


def _fill_the_gap(text: str) -> str | None:
    """Đóng tự nguyện một lần cho đủ 15 năm: phải đủ tuổi nghỉ hưu và thiếu không quá 5 năm (khoản 1 Điều 7 Nghị định 159)."""
    paid, age = re.search(r'(?:đóng|được)[^.?!\d]{0,15}(\d{1,2}) năm', text, re.I), re.search(r'\b(\d{2}) tuổi', text)
    if not (paid and int(paid[1]) < 15 and _has(r'một lần|1 lần|\bbù\b', text) and _has(r'cho đủ|còn thiếu|phần thiếu|đủ 15', text)) or _has(_OFF + r'|\brút\b', text):
        return None
    years, lack = int(paid[1]), 15 - int(paid[1])
    if lack > 5:
        said = f'chưa được, mới đóng {years} năm là còn thiếu {lack} năm, quá mức 5 năm. Bạn đóng tiếp cho tới khi chỉ còn thiếu 5 năm và đủ tuổi nghỉ hưu thì được đóng một lần phần còn lại'
    elif age and int(age[1]) < 57:
        said = f'chưa được ngay, thiếu {lack} năm thì đủ điều kiện về số năm, nhưng phải đủ tuổi nghỉ hưu mới được đóng một lần. Trong lúc chờ bạn cứ đóng tiếp hằng tháng'
    else:
        said = f'có, còn thiếu {lack} năm thì được đóng một lần cho đủ 15 năm khi bạn đã đủ tuổi nghỉ hưu, rồi có lương hưu luôn'
    return (f'Theo khoản 1 Điều 7 {VOLUNTARY}, người đóng tự nguyện đã đủ tuổi nghỉ hưu mà còn thiếu không quá 5 năm thì được đóng một lần cho đủ 15 năm để hưởng lương hưu. Như vậy, {said}.')


def _husband_grant(text: str) -> str | None:
    """Vợ không có bảo hiểm, chồng đóng mấy tháng thì được trợ cấp một lần (khoản 1 Điều 58, khoản 2 Điều 50)."""
    span = re.search(r'\bchồng\b(?:(?!\bvợ\b)[^.?!\d]){0,45}(\d{1,2}) (tháng|năm)', text, re.I)
    if _has(r'tự nguyện', text) or (span and re.search(r',\s*(?:còn )?(?:tôi|em|mình)\b', span[0], re.I)):
        # Đóng tự nguyện theo Điều 94; "chồng thất nghiệp, tôi đóng được 4 tháng" thì số tháng là của người vợ.
        return None
    if not span and _has(r'\bvợ (?:em|tôi|mình|anh)\b|\bvợ\b[^.?!]{0,20}(?:sinh|đẻ)', text):
        # Chính người chồng hỏi: "vợ em chưa đi làm bao giờ, em đóng bảo hiểm 5 năm".
        span = re.search(r'(?<!vợ )\b(?:em|tôi|mình|anh) (?:đã |mới |có )*(?:đóng|tham gia|đi làm)[^.?!,\d]{0,25}(\d{1,2}) (tháng|năm)', text, re.I)
    no_job = _has(r'chưa (?:từng )?đi làm|bán (?:rau|cá|vé số|hàng rong|nước|đồ ăn)|(?:ngoài|ở) chợ|làm ruộng|thất nghiệp|nội trợ|không đi làm|không có (?:bảo hiểm|bhxh|việc làm)|chưa (?:từng )?đóng|không đóng|(?:buôn bán|làm|bán hàng|\bchỉ)[^.?!,]{0,12}ở nhà|ở nhà (?:nội trợ|trông con|bán hàng|buôn bán)', text)
    wife = _has(r'\bvợ\b[^.?!]{0,40}\b(?:sinh|đẻ)\b', text) or (no_job and _has(r'\b(?:sinh|đẻ)\b(?! viên)', text) and not _has(r'học sinh', text))
    if not (span and wife and _has(r'5[.,]060|5 triệu|một lần|trợ cấp|có được (?:tiền|gì)|được (?:những |hưởng )?gì', text) and (no_job or _has(r'\bchồng\b', text))) or \
            (_has(r'nghỉ thai sản|mấy ngày', text) and not _has(r'5[.,]060|một lần', text)):
        return None
    paid, unit = int(span[1]) * (12 if span[2].lower() == 'năm' else 1), f'{int(span[1])} {span[2].lower()}'
    enough = paid >= 6
    if enough and no_job and _has(r'được (?:những |hưởng )?gì|những gì', text):
        surgery = _has(r'\bmổ\b|phẫu thuật', text)
        days = 7 if surgery else 5
        return (f'Theo khoản 2 Điều 53 {LAW}, chồng đang đóng bắt buộc được nghỉ {days} ngày làm việc khi vợ {"sinh mổ" if surgery else "sinh thường"}. Theo khoản 1 Điều 58 Luật này, vợ không đủ điều kiện thì người chồng được trợ cấp một lần. '
                f'Như vậy, chồng được nghỉ {days} ngày làm việc có trợ cấp, và nhận trợ cấp một lần {vnd(2 * REFERENCE_LEVEL)} mỗi con. Vợ không đóng bảo hiểm nên không có trợ cấp thai sản riêng. '
                'Người chồng phải bắt đầu nghỉ trong 60 ngày kể từ ngày vợ sinh, rồi nộp giấy chứng sinh cho công ty.')
    babies = 3 if _has(r'(?:sinh|đẻ) ba\b', text) else 2 if _has(r'(?:sinh|đẻ) đôi|song sinh', text) else 1
    each = f'{vnd(2 * REFERENCE_LEVEL)} mỗi con' + (f', {"sinh đôi" if babies == 2 else "sinh ba"} là {vnd(2 * REFERENCE_LEVEL * babies)}' if babies > 1 else '')
    if not enough and _has(r'được (?:những |hưởng )?gì|những gì', text):
        surgery = _has(r'\bmổ\b|phẫu thuật', text)
        days = (14 if surgery else 10) if babies == 2 else 7 if surgery else 5
        if babies < 3:
            return (f'Theo khoản 2 Điều 53 {LAW}, chồng đang đóng bắt buộc được nghỉ {days} ngày làm việc khi vợ sinh, không đòi đóng đủ mấy tháng. Theo khoản 1 Điều 58 Luật này, trợ cấp một lần thì chồng phải đóng từ đủ 06 tháng trong 12 tháng trước khi sinh. '
                    f'Như vậy, chồng được nghỉ {days} ngày làm việc có trợ cấp, nhưng mới đóng {unit}, chưa đủ 6 tháng nên không có trợ cấp một lần {vnd(2 * REFERENCE_LEVEL)}. Người chồng phải bắt đầu nghỉ trong 60 ngày kể từ ngày vợ sinh.')
    yes = 'có, ' if _has(_CAN + r'|có (?:tiền|trợ cấp)', text) and not _has(HOW_MANY, text) else ''
    said = f'{yes}chồng đóng {unit} là đủ 6 tháng nên được trợ cấp một lần {each}' if enough else \
        f'không, chồng mới đóng {unit}, chưa đủ 6 tháng nên không có trợ cấp một lần. Chồng vẫn được nghỉ thai sản 5 ngày làm việc có trợ cấp khi vợ sinh thường'
    return (f'Theo khoản 1 Điều 58 {LAW}, vợ không đủ điều kiện thì người chồng được trợ cấp một lần nếu đã đóng bắt buộc từ đủ 06 tháng trong 12 tháng trước khi sinh. Như vậy, {said}.')


def _quit_while_pregnant(text: str) -> str | None:
    """Đóng đủ 6 tháng rồi nghỉ việc lúc đang mang thai (khoản 2 và khoản 4 Điều 50)."""
    paid = re.search(r'đóng[^.?!\d]{0,15}(\d{1,2}) tháng', text, re.I)
    pregnant = re.search(r'(?:mang thai|có bầu|\bbầu\b)[^.?!\d]{0,10}(?:được |tháng thứ )?(\d) tháng|(?:mang thai|bầu) tháng thứ (\d)', text, re.I)
    until = re.search(r'(\d) tháng (?:nữa|sau) (?:là |mới |thì )?(?:em |tôi )?(?:mới )?(?:sinh|đẻ)', text, re.I)
    if not (paid and (pregnant or until) and _has(r'nghỉ việc|thôi việc|nghỉ làm|nghỉ luôn|(?:thì|rồi|xong) (?:em |tôi )?nghỉ', text) and _has(_CAN + r'|được hưởng|có (?:tiền|được|thai sản)', text)) or _has(_OFF + r'|thất nghiệp', text):
        return None
    months, left = int(paid[1]), int(until[1]) if until else 9 - int(pregnant[1] or pregnant[2])
    law = f'Theo khoản 2 và khoản 4 Điều 50 {LAW}, đã đóng bắt buộc từ đủ 06 tháng trong 12 tháng trước khi sinh thì nghỉ việc trước khi sinh vẫn được hưởng thai sản. '
    within = min(months, 12 - left)
    if within >= 6:
        return f'{law}Như vậy, có, bạn đóng {months} tháng và khoảng {left} tháng nữa sinh, trong 12 tháng trước khi sinh vẫn có đủ 6 tháng đóng. Sinh xong bạn tự nộp hồ sơ cho cơ quan bảo hiểm xã hội.'
    return f'{law}Như vậy, chưa đủ, tính đến lúc sinh thì trong 12 tháng trước đó bạn chỉ có khoảng {within} tháng đóng. Bạn nên đi làm, đóng thêm cho đủ 6 tháng trước khi sinh.'


def _overtime_hours(text: str) -> str | None:
    """Làm thêm chừng ấy giờ trong tháng, trong năm có quá mức không (khoản 2 và khoản 3 Điều 107)."""
    hours = re.search(r'(?:tăng ca|làm thêm|\bot\b)[^.?!\d]{0,20}(\d{2,3}) (?:tiếng|giờ)', text, re.I)
    if not (hours and _has(r'\btháng\b|\bnăm\b', text) and _has(r'quá (?:luật|mức|giới hạn)|đúng luật|trái luật|sai luật|vi phạm|có được|được không|có đúng', text)) or _has(_OFF + r'|\blương\b|mang thai|\bbầu\b', text):
        return None
    done, year = int(hours[1]), bool(_has(r'\bnăm\b', text)) and not _has(r'\btháng\b', text)
    law = f'Theo khoản 2 và khoản 3 Điều 107 {LABOUR}, làm thêm phải được người lao động đồng ý, không quá 40 giờ trong một tháng và không quá 200 giờ trong một năm, một số ngành được tới 300 giờ. '
    top = 200 if year else 40
    asks_wrong = _has(r'quá (?:luật|mức|giới hạn)|trái luật|sai luật|vi phạm', text)
    over = done > (300 if year else 40)
    if year and 200 < done <= 300:
        return f'{law}Như vậy, {done} giờ một năm chỉ được với vài ngành như dệt may, da giày, điện tử, chế biến thủy sản. Ngành khác thì tối đa 200 giờ một năm.'
    word = 'có' if over == asks_wrong else 'không'
    said = f'{done} giờ là quá mức {top} giờ một {"năm" if year else "tháng"}, công ty làm vậy là sai luật' if over else f'{done} giờ vẫn trong mức {top} giờ một {"năm" if year else "tháng"}'
    return f'{law}Như vậy, {word}, {said}. Bạn có quyền từ chối làm thêm.'


def _two_sick_children(text: str) -> str | None:
    """Hai con ốm cùng lúc, mẹ nghỉ N ngày thì tính N ngày thực tế (khoản 3 Điều 5 Thông tư 12)."""
    off = re.search(r'nghỉ (?:việc |làm )?(\d{1,2}) ngày', text, re.I)
    two = _has(r'(?:hai|2|cả hai) (?:con|đứa|bé|cháu)|(?:con|bé|cháu) \d tuổi (?:và|với) (?:con |bé |cháu )?\d tuổi', text)
    if not (off and two and _has(r'\bốm\b|bệnh|\bcúm\b|\bsốt\b|nằm viện', text) and _has(rf'tính|{HOW_MANY} ngày|gấp', text)) or _has(_OFF + r'|\btuất\b', text):
        return None
    days = int(off[1])
    return (f'Theo khoản 3 Điều 5 {CIRCULAR}, từ 2 con trở lên ốm cùng một thời gian thì tính theo số ngày thực tế nghỉ việc để chăm con. '
            f'Như vậy, nghỉ {days} ngày thì tính {days} ngày, không nhân đôi dù hai con cùng ốm. Mỗi năm, con dưới 3 tuổi được tối đa 20 ngày, con từ 3 đến dưới 7 tuổi được 15 ngày, tính riêng cho từng con.')


def _more_exact(text: str) -> str | None:
    return _said(text, _FIRST)


def _rows(text: str) -> str | None:
    return _said(text, _SAID)


# Xét trước dữ kiện cũ, vì dữ kiện cũ trả lời chuyện gần đó.
LABOUR_FIRST = (_husband_grant, _family_pays_the_rest, _quit_while_pregnant, _overtime_hours, _two_sick_children, _more_exact)
LABOUR_RULES = (_holiday, _family_leave, _young_worker, _too_young_to_join, _wife_or_husband, _paid_too_little_for_monthly, _not_yet_a_year, _fill_the_gap,
                _rows)
