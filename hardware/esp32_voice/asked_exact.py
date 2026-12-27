"""Quy định trả lời đúng tình huống được kể, phần thêm sau vòng 9 của đợt hỏi rộng (23/12). Đứng trước các quy tắc cũ vì mỗi mục ở đây
đòi đủ chi tiết của tình huống (số tháng mang thai, năm sinh của trẻ, số ngày chậm đóng). Dạng hàng của _SAID giống asked_life."""
import re

from asked_labour import _CAN, _DIED, _OFF, HEALTH_DECREE, LABOUR, PAPERS, VOLUNTARY
from asked_life import DECREE, HEALTH, HOW_MANY, LAW, SAFETY, _has, _said
from money import REFERENCE_LEVEL, vnd
from retirement_age import retirement_age

_LEVEL = vnd(REFERENCE_LEVEL)
_OWNER = r'chủ (?:hộ|quán|tiệm|cửa hàng|shop)|hộ kinh doanh'
_SHOP = r'\bquán\b|\btiệm\b|cửa hàng|\bshop\b|hộ kinh doanh|\bxưởng\b'
_HURT = r'tai nạn|\bngã\b|\brơi\b|bị thương|\bđứt\b|\bgãy\b|\bđụng\b|\btông\b|\bva\b'

_SAID = (
    # ---- Rút một lần ----
    ((rf'nghỉ (?:việc|làm)[^.?!]{{0,15}}(?:{HOW_MANY} (?:tháng|lâu|năm)|bao lâu)', r'\brút\b|(?:lấy|nhận|hưởng)[^.?!]{0,30}một lần', r'bảo hiểm|bhxh'), _OFF + r'|\d+ (?:năm|tháng|tuổi)|thất nghiệp|ung thư|định cư',
     f'Theo điểm đ khoản 1 Điều 70 {LAW}, người đã đóng trước ngày 01/7/2025, nghỉ việc đủ 12 tháng, không đóng tiếp và đóng chưa đủ 20 năm thì được đề nghị hưởng một lần. '
     'Như vậy, phải nghỉ việc đủ 12 tháng mới được rút, với điều kiện đã đóng từ trước ngày 01/7/2025 và tổng thời gian chưa đủ 20 năm. Ra nước ngoài định cư, mắc bệnh hiểm nghèo, hoặc đủ tuổi hưu mà chưa đủ 15 năm đóng thì không phải chờ 12 tháng.'),
    # ---- Chủ quán, công ty ----
    ((_SHOP, r'(?:có|thuê|nuôi) (?:\d+|hai|ba|vài|mấy) (?:thợ|người làm|nhân công|phụ (?:quán|việc)|lao động)', r'đóng bảo hiểm|tham gia bảo hiểm', r'có phải|có cần|phải đóng|bắt buộc'), _OFF + r'|bán thời gian|theo giờ|\bca\b|thử việc|y tế|bhyt|thất nghiệp|giúp việc|\d tuổi',
     f'Theo điểm a khoản 1 và khoản 3 Điều 2 {LAW}, hộ kinh doanh thuê người làm theo hợp đồng lao động từ đủ 01 tháng thì phải đóng bảo hiểm xã hội bắt buộc cho họ. '
     f'Như vậy, có, chủ phải đóng bảo hiểm xã hội cho người làm từ đủ 1 tháng trở lên. Người đang thử việc, hoặc làm bán thời gian lương tháng dưới {_LEVEL} thì không bắt buộc.'),
    ((_OWNER, r'thấp nhất|ít nhất|tối thiểu', r'đóng|nộp', HOW_MANY), _OFF + r'|y tế|bhyt|\bthuê\b|nhân viên|\bphạt\b|lương hưu|\bthợ\b',
     f'Theo điểm a khoản 4 Điều 33 {LAW}, chủ hộ kinh doanh đóng 25% mức lương tự chọn, mức chọn thấp nhất bằng mức tham chiếu {_LEVEL}. '
     f'Như vậy, chủ hộ kinh doanh chọn mức thấp nhất thì mỗi tháng đóng {vnd(0.25 * REFERENCE_LEVEL)}. Đóng khoản này được hưởng ốm đau, thai sản, lương hưu và tử tuất.'),
    ((_OWNER, r'được (?:hưởng|nhận)|có được', r'thai sản|\bốm\b|chế độ (?:gì|nào)|quyền lợi'), _OFF + r'|\d+ tháng|\bthuê\b|nhân viên|\bthợ\b|y tế|bhyt',
     f'Theo khoản 2 Điều 4 {LAW}, bảo hiểm xã hội bắt buộc có các chế độ ốm đau, thai sản, hưu trí, tử tuất. Theo khoản 4 Điều 33 Luật này, chủ hộ kinh doanh đóng 3% vào quỹ ốm đau, thai sản và 22% vào quỹ hưu trí, tử tuất. '
     'Như vậy, có, chủ hộ kinh doanh đóng bắt buộc thì được hưởng cả ốm đau, thai sản, lương hưu và tử tuất. Riêng thai sản cần đóng từ đủ 6 tháng trong 12 tháng trước khi sinh.'),
    ((r'công ty|xưởng|nhà máy|doanh nghiệp', r'(?:tạm )?(?:ngưng|ngừng|dừng|đóng cửa)[^.?!]{0,20}(?:sản xuất|hoạt động|kinh doanh)', r'khất|hoãn|tạm (?:dừng|ngừng|ngưng) đóng|chưa đóng|không đóng', r'bảo hiểm'), _OFF + r'|tự nguyện|y tế|bhyt|thất nghiệp',
     f'Theo khoản 1 Điều 37 {LAW}, công ty khó khăn phải tạm dừng sản xuất, kinh doanh thì được tạm dừng đóng vào quỹ hưu trí và tử tuất tối đa 12 tháng. '
     'Như vậy, có, công ty được tạm dừng đóng phần hưu trí và tử tuất, tối đa 12 tháng, nhưng phải làm hồ sơ đề nghị. Hết thời gian đó công ty phải đóng bù đủ, các quỹ khác vẫn đóng bình thường.'),
    ((r'nhân viên mới|người mới|mới (?:vào|tuyển|nhận)', r'báo tăng|đăng ký|nộp hồ sơ|làm hồ sơ', r'bảo hiểm', rf'trễ nhất|chậm nhất|hạn|ngày nào|bao lâu|{HOW_MANY} ngày'), _OFF + r'|thất nghiệp|thai sản|\bốm\b|trả sổ|nghỉ việc',
     f'Theo khoản 1 Điều 28 {LAW}, công ty phải nộp hồ sơ tham gia bảo hiểm xã hội trong 30 ngày kể từ ngày người lao động thuộc diện đóng bắt buộc. '
     'Như vậy, công ty có 30 ngày kể từ ngày nhân viên bắt đầu làm theo hợp đồng để báo tăng. Quá thêm 60 ngày nữa mà vẫn chưa đăng ký thì bị coi là trốn đóng.'),
    ((r'cắt giảm|cho nghỉ bớt|giảm (?:người|nhân sự|biên chế|\d+)|hết đơn|ít đơn|thu hẹp', r'công nhân|người lao động|nhân viên', r'đền bù|trợ cấp|bồi thường|được (?:những )?gì|những gì'), _OFF + r'|\bthai\b|thất nghiệp',
     f'Theo khoản 5 Điều 42 và khoản 1 Điều 47 {LABOUR}, cho nghỉ vì lý do kinh tế thì công ty phải trả trợ cấp mất việc làm cho người đã làm từ đủ 12 tháng. '
     'Như vậy, công nhân được trợ cấp mất việc, mỗi năm làm việc 1 tháng lương, thấp nhất 2 tháng lương, trừ thời gian đã đóng bảo hiểm thất nghiệp. Ngoài ra còn làm hồ sơ trợ cấp thất nghiệp trong 3 tháng kể từ ngày nghỉ.'),
    # ---- Tử tuất ----
    ((r'\bcháu\b', r'\b(?:ông|bà)\b', _DIED, r'\btuất\b|trợ cấp|được (?:hưởng |nhận )?gì|chế độ'), _OFF + r'|suy giảm|khuyết tật|bại|tâm thần|\bcô\b|\bchú\b',
     f'Theo khoản 2 Điều 86 {LAW}, tuất hằng tháng chỉ dành cho con, vợ, chồng, cha mẹ, và thành viên khác trong gia đình đã đủ tuổi nghỉ hưu hoặc suy giảm từ 81% trở lên mà người mất đang nuôi dưỡng. '
     'Như vậy, không, cháu còn nhỏ không thuộc diện hưởng tuất hằng tháng của ông bà, trừ khi đã được ông bà nhận làm con nuôi hợp pháp. Gia đình vẫn được trợ cấp mai táng và tuất một lần nếu không có ai hưởng hằng tháng.'),
    # ---- Con mất ngay sau sinh ----
    ((r'(?:\bcon\b|\bbé\b|\bcháu\b)[^.?!]{0,30}(?:' + _DIED + r')', r'\bsinh\b|\bđẻ\b|sơ sinh', r'đi làm (?:lại|luôn|ngay)|đi làm trở lại', r'\bđúng\b'), _OFF + r'|sảy|\btuất\b|mai táng|thai chết|chết lưu|tuổi',
     f'Theo khoản 1 Điều 53 {LAW} và khoản 1 Điều 139 {LABOUR}, lao động nữ sinh con được nghỉ thai sản 06 tháng, luật hiện nay không rút ngắn khi con mất. '
     'Như vậy, không đúng, bạn vẫn được nghỉ thai sản đủ 6 tháng và nhận đủ tiền. Hồ sơ là giấy chứng sinh, giấy khai sinh, hoặc giấy ra viện có ghi thông tin con mất.'),
    # ---- Ốm đau ----
    ((r'đá (?:bóng|banh|cầu)|chạy bộ|cầu lông|chơi thể thao|đi chơi|leo núi', r'\bđứt\b|\bgãy\b|trật|chấn thương|\bmổ\b|\bngã\b|\bté\b', r'nghỉ', r'\bốm\b|được trả|có tiền|có được'), _OFF + r'|tai nạn lao động|\bcon\b|bảo hiểm y tế|\bsay\b|rượu',
     f'Theo điểm b khoản 1 Điều 42 và khoản 1 Điều 45 {LAW}, phải nghỉ làm để điều trị tai nạn không phải tai nạn lao động thì được hưởng ốm đau, mỗi ngày bằng 75% lương đóng bảo hiểm chia cho 24. '
     'Như vậy, có, nghỉ chữa chấn thương vẫn được tiền ốm đau. Đóng dưới 15 năm thì được tối đa 30 ngày làm việc một năm. Bạn cần giấy ra viện hoặc giấy chứng nhận nghỉ việc hưởng bảo hiểm xã hội.'),
    ((r'sinh đôi|hai (?:con|bé|đứa)|2 (?:con|bé|đứa)', r'cùng (?:ốm|bệnh|sốt)|(?:ốm|bệnh|sốt) cùng|đều (?:ốm|bệnh|sốt)', r'nghỉ', r'tính|gấp đôi|nhân đôi|6 ngày|cộng'), _OFF,
     'Theo khoản 3 Điều 5 Thông tư số 12/2025/TT-BNV, nhiều con dưới 07 tuổi ốm cùng lúc thì thời gian hưởng tính bằng số ngày thực tế người mẹ hoặc cha nghỉ việc. '
     'Như vậy, không tính gấp đôi, nghỉ bao nhiêu ngày thì tính bấy nhiêu ngày, nghỉ 3 ngày là được 3 ngày. Bù lại, số ngày tối đa trong năm được tính riêng cho từng con.'),
    ((r'(?:bác sĩ|phòng khám|bệnh viện) (?:tư|tư nhân)|phòng mạch', r'giấy', r'từ chối|không (?:nhận|chấp nhận|chịu)'), _OFF + r'|chuyển (?:viện|tuyến)|trái tuyến|thẻ',
     f'Theo khoản 3 Điều 10 {PAPERS}, giấy chứng nhận nghỉ việc hưởng bảo hiểm xã hội do cơ sở khám bệnh, chữa bệnh nơi người bệnh khám cấp, không phân biệt công hay tư. '
     'Như vậy, không, công ty không được từ chối nếu giấy đúng mẫu giấy chứng nhận nghỉ việc hưởng bảo hiểm xã hội, có chữ ký và đóng dấu. Đơn thuốc hay giấy viết tay thì mới không dùng được.'),
    # ---- Việc làm ----
    ((r'trừ (?:hết|cả|sạch|toàn bộ|nguyên)|(?:hết|cả|toàn bộ|nguyên) (?:tháng )?(?:tiền )?lương', r'\btrừ\b', r'làm (?:hỏng|mất|vỡ|hư|bể)|\bđền\b', r'đòi (?:lại|được)|lấy lại'), r'đi trễ|đi muộn',
     f'Theo khoản 3 Điều 102 {LABOUR}, mỗi tháng công ty không được trừ quá 30% tiền lương thực trả, và chỉ được trừ để bồi thường khi người lao động làm hư hỏng dụng cụ, thiết bị, tài sản. '
     'Như vậy, có, bạn đòi lại được phần bị trừ vượt quá 30% lương thực nhận của tháng đó. Bạn có quyền được biết lý do trừ, không trả thì báo công đoàn hoặc cơ quan lao động.'),
    ((r'hợp đồng', r'(?:hai|2) lần (?:rồi|có thời hạn)|đã ký (?:hai|2) lần', r'lần này|giờ|tiếp|nữa|lần (?:thứ )?(?:ba|3)', r'đúng (?:không|luật)|có được|được không|hợp lệ|sai luật'), _OFF + r'|không xác định|thử việc|bảo hiểm|nghỉ hưu|cao tuổi|lương hưu',
     f'Theo điểm c khoản 2 Điều 20 {LABOUR}, hết hợp đồng xác định thời hạn thì chỉ được ký thêm 01 lần loại này, sau đó vẫn làm tiếp thì phải ký hợp đồng không xác định thời hạn. '
     'Như vậy, không, đã ký 2 lần có thời hạn thì lần thứ ba công ty phải ký hợp đồng không xác định thời hạn với bạn. Người cao tuổi và vài trường hợp riêng thì được ký tiếp có thời hạn.'),
    ((r'\bgiữ\b[^.?!]{0,25}(?:căn cước|chứng minh|cccd|cmnd|bằng (?:gốc|cấp|đại học)|giấy tờ|hộ chiếu)', r'công ty|chủ|nhà hàng|quán|họ|xin (?:vào|việc)|đi làm|nhận việc', _CAN + r'|đúng luật'), r'nhà trọ|thuê nhà|khách sạn|công chứng',
     f'Theo khoản 1 và khoản 2 Điều 17 {LABOUR}, công ty không được giữ bản chính giấy tờ tùy thân, văn bằng, chứng chỉ, cũng không được bắt người lao động đặt cọc tiền hoặc tài sản. '
     'Như vậy, không, nơi nhận bạn làm không được giữ bản gốc giấy tờ và không được bắt đặt cọc. Bạn chỉ nộp bản sao, đã đưa bản gốc hay tiền cọc thì có quyền đòi lại.'),
    ((r'(?:làm|trực)[^.?!]{0,15}(?:mùng|mồng|ngày lễ|lễ|\btết\b|30/4|1/5|2/9|giỗ tổ)', rf'{HOW_MANY} (?:lần )?lương|{HOW_MANY} (?:phần trăm|%|tiền)|gấp {HOW_MANY}|{HOW_MANY} lần|tính (?:lương|thế nào)|lương (?:tính|thế nào)'), _OFF + r'|thưởng|lương hưu|nghỉ (?:mấy|bao nhiêu)|bảo hiểm',
     f'Theo điểm c khoản 1 Điều 98 {LABOUR}, làm thêm vào ngày nghỉ lễ, tết được trả ít nhất 300% tiền lương, chưa kể tiền lương của chính ngày lễ, tết đó với người hưởng lương ngày. '
     'Như vậy, đi làm ngày lễ, tết được trả thêm ít nhất 300% lương của ngày thường. Người hưởng lương theo ngày còn được cộng lương của ngày lễ, tổng cộng ít nhất 400%. Làm ban đêm thì được thêm nữa.'),
    # ---- Bảo hiểm y tế ----
    ((r'liệt sĩ', r'bảo hiểm y tế|bhyt|khám|\bviện\b|\bthẻ\b', r'phải trả|trả (?:đồng|tiền)|mất tiền|miễn phí|đồng nào'), _OFF + r'|lấy chồng khác|tái giá|đi bước nữa',
     f'Theo điểm a khoản 1 Điều 22 và điểm i khoản 3 Điều 12 {HEALTH}, thân nhân của liệt sĩ được trả 100% chi phí khám chữa bệnh trong phạm vi được hưởng. '
     'Như vậy, không phải trả, thân nhân liệt sĩ được bảo hiểm y tế trả 100% khi khám đúng quy định, thẻ do ngân sách nhà nước đóng. Chỉ tự trả phần dịch vụ ngoài danh mục bảo hiểm.'),
    ((r'thương binh|bệnh binh', r'\bcon\b|\bcháu\b|\bvợ\b|\bchồng\b|thân nhân', r'thẻ|bảo hiểm y tế|bhyt'), _OFF + r'|bao nhiêu phần trăm|mức hưởng',
     f'Theo điểm k khoản 3 Điều 12 {HEALTH}, thân nhân của người có công được nhà nước đóng bảo hiểm y tế. Theo điểm b khoản 2 Điều 2 Thông tư số 30/2019/TT-BLĐTBXH, với thương binh thì phải bị thương từ 61% trở lên. '
     'Như vậy, có, nếu thương binh bị thương từ 61% trở lên thì vợ, chồng, cha mẹ được cấp thẻ. Con thì từ trên 6 tuổi đến dưới 18 tuổi, lớn hơn phải còn đi học hoặc khuyết tật nặng.'),
    ((r'nghĩa vụ quân sự|đi (?:bộ đội|lính|nghĩa vụ)|tại ngũ|nhập ngũ', r'bố|mẹ|\bvợ\b|\bcon\b|gia đình|thân nhân', r'thẻ|bảo hiểm y tế|bhyt', r'có được|được (?:cấp|không)|có (?:thẻ|không)'), _OFF + r'|xuất ngũ|phần trăm|%|ngày xưa|hồi xưa',
     f'Theo điểm l khoản 3 Điều 12 {HEALTH}, thân nhân của hạ sĩ quan, binh sĩ quân đội đang tại ngũ được nhà nước đóng bảo hiểm y tế. '
     'Như vậy, có, cha mẹ, vợ, con của người đang đi nghĩa vụ quân sự được cấp thẻ miễn phí nếu không đi làm công ty đóng bảo hiểm. Gia đình hỏi đơn vị của người đó để làm thủ tục.'),
    ((r'(?:sinh|đẻ|mổ|khám|phòng|nằm|giường)[^.?!]{0,15}(?:dịch vụ|theo yêu cầu)|dịch vụ[^.?!]{0,12}(?:sinh|đẻ|mổ)', r'bảo hiểm|bhyt|\bthẻ\b', r'có trả|được trả|chi trả|thanh toán|có được|được không'), _OFF + r'|dịch vụ công',
     f'Theo khoản 1 Điều 20 {HEALTH_DECREE}, khám chữa bệnh theo yêu cầu thì quỹ vẫn trả phần chi phí trong phạm vi và mức hưởng của thẻ, người bệnh tự trả phần chênh lệch. '
     'Như vậy, có, bảo hiểm y tế vẫn trả phần theo mức hưởng của thẻ, còn phần chênh lệch của dịch vụ theo yêu cầu thì bạn tự trả. Bệnh viện phải báo trước cho bạn khoản chênh lệch này.'),
    ((r'(?:giấy|phiếu) chuyển', r'ung thư|tiểu đường|đái tháo đường|suy thận|chạy thận|\blao\b|\bhiv\b', r'còn (?:dùng|hạn|giá trị)|hết hạn|dùng được|\bhạn\b'), _OFF + r'|sáp nhập',
     'Theo khoản 2 Điều 12 Thông tư số 01/2025/TT-BYT, phiếu chuyển cơ sở khám bệnh, chữa bệnh cho bệnh thuộc Phụ lục III dùng được 01 năm kể từ ngày ký. Bệnh khác thì chỉ 10 ngày làm việc. '
     'Như vậy, có, chưa đủ 1 năm kể từ ngày ký thì giấy vẫn dùng được, vì ung thư, suy thận mạn, lao, HIV, tiểu đường có biến chứng đều thuộc Phụ lục III. Trừ khi bệnh đã ổn định, không còn chỉ định điều trị. Hết 1 năm thì xin giấy mới ở nơi đăng ký khám ban đầu.'),
    ((r'cùng (?:chi )?trả|đồng chi trả', r'vượt|miễn|\bquá\b', HOW_MANY), _OFF + r'|đổi lương',
     f'Theo điểm d khoản 1 Điều 22 {HEALTH}, tham gia đủ 5 năm liên tục và số tiền cùng chi trả trong năm lớn hơn 06 tháng lương cơ sở thì được trả 100% chi phí trong phạm vi được hưởng. '
     f'Như vậy, tiền cùng trả trong năm vượt quá {vnd(6 * REFERENCE_LEVEL)} thì từ đó đến hết năm bạn không phải cùng trả nữa, với điều kiện đã tham gia đủ 5 năm liên tục. Bạn giữ lại các hóa đơn viện phí.'),
    # ---- Tai nạn lao động ----
    ((r'đường (?:đi|về)|đi làm|tan (?:làm|ca)', r'\btạt\b|\bghé\b|đổ xăng|mua (?:đồ|cà phê|đồ ăn)', _HURT, r'tai nạn lao động|có được (?:tính|coi)|được (?:tính|coi)'), _OFF + r'|bảo hiểm y tế|viện phí',
     f'Theo điểm c khoản 1 Điều 45 {SAFETY}, tai nạn trên đường từ nhà đến chỗ làm hoặc từ chỗ làm về nhà chỉ được tính khi đi đúng tuyến đường và thời gian hợp lý. '
     'Như vậy, tạt vào ngay trên tuyến đường đi làm và vẫn trong thời gian hợp lý thì vẫn được xét là tai nạn lao động. Rẽ sang đường khác thì không được tính, khi đó bạn hưởng chế độ ốm đau. Bạn giữ biên bản của công an và giấy ra viện.'),
    ((r'thử việc|học việc|học nghề|tập nghề', _HURT, r'\bchủ\b|công ty', r'có phải (?:lo|trả|chịu|đền)|chịu trách nhiệm|phải làm gì'), _OFF + r'|\d ?%|phần trăm|đường (?:đi|về)',
     f'Theo khoản 2 Điều 70 {SAFETY}, công ty có trách nhiệm với người học nghề, tập nghề, thử việc bị tai nạn lao động như với người lao động chính thức. '
     'Như vậy, có, chủ phải trả viện phí, trả đủ lương lúc điều trị và bồi thường hoặc trợ cấp khi suy giảm từ 5% trở lên. Thử việc theo hợp đồng riêng thì chưa đóng bảo hiểm nên các khoản này do chủ trả.'),
    ((r'không (?:đội|mang|đeo|mặc|thắt)|lỗi (?:của )?(?:em|tôi|mình|bản thân|người lao động)|do (?:em|tôi|mình)', _HURT, r'công ty|\bchủ\b', r'không (?:đền|trả|bồi thường|chịu)|đúng không|có đúng'), _OFF + r'|\d ?%|phần trăm|đường (?:đi|về)|chết|\bmất\b',
     f'Theo khoản 5 Điều 38 {SAFETY}, tai nạn lao động do lỗi của chính người lao động thì công ty vẫn trợ cấp ít nhất bằng 40% mức bồi thường. '
     'Như vậy, không đúng, dù do lỗi của bạn thì công ty vẫn phải trợ cấp ít nhất bằng 40% mức bồi thường, và trả viện phí, tiền lương lúc điều trị. Bạn yêu cầu công ty lập biên bản tai nạn lao động rồi đi giám định.'),
    # ---- Xem quá trình đóng ----
    ((r'\bxem\b|tra cứu|kiểm tra|\bbiết\b', r'(?:đóng|tham gia)[^.?!]{0,25}(?:bao lâu|mấy năm|bao nhiêu (?:năm|tháng)|quá trình|chưa)|quá trình đóng', r'ở đâu|bằng cách nào|thế nào|làm sao|cách nào'), _OFF + r'|lương hưu|cho vợ|thai sản|rút',
     f'Theo điểm c khoản 1 Điều 10 {LAW}, người tham gia được cơ quan bảo hiểm xã hội cung cấp thông tin đóng hằng tháng qua phương tiện điện tử, và được xác nhận khi có yêu cầu. '
     'Như vậy, bạn xem quá trình đóng ngay trên ứng dụng VssID hoặc VNeID, đăng nhập bằng tài khoản của mình. Không dùng điện thoại thì mang căn cước đến cơ quan bảo hiểm xã hội để được xác nhận.'),
)

_FINES = 'Nghị định số 283/2026/NĐ-CP'
_WAGES = 'Nghị định số 293/2025/NĐ-CP'
_OLD_AGE = 'Nghị định số 176/2025/NĐ-CP'
_JOB_LAW = 'Luật Việc làm số 74/2025/QH15'
_BOOK = r'\bsổ (?:bảo hiểm|bhxh)\b|sổ của (?:em|tôi)|\bsổ\b'

# Chuyện hằng ngày chưa quy tắc nào khác trả lời; chỉ dùng khi chưa có dữ kiện nào nói ra kết quả.
_MORE = (
    ((r'thử việc', rf'tối đa|lâu nhất|nhiều nhất|{HOW_MANY} (?:tháng|ngày|lâu)|bao lâu'), _OFF + r'|bảo hiểm|\blương\b|báo trước|tai nạn|nghỉ (?:mấy|bao)',
     f'Theo Điều 25 {LABOUR}, mỗi công việc chỉ được thử việc một lần, tối đa 180 ngày với người quản lý doanh nghiệp. Công việc cần trình độ từ cao đẳng tối đa 60 ngày, trung cấp hoặc công nhân kỹ thuật 30 ngày, việc khác 06 ngày làm việc. '
     'Như vậy, đa số công việc thử việc tối đa 60 ngày nếu cần trình độ từ cao đẳng, 30 ngày nếu cần trung cấp, tay nghề. Lao động phổ thông chỉ 6 ngày làm việc. Lương thử việc ít nhất bằng 85% lương chính thức.'),
    ((r'(?:đổi|thay đổi|chuyển)[^.?!]{0,25}(?:nơi|chỗ|bệnh viện|cơ sở)[^.?!]{0,25}(?:khám|ban đầu|đăng ký)', rf'lúc nào|khi nào|bao giờ|tháng nào|được không|{HOW_MANY} lần|thời gian'), _OFF + r'|chuyển (?:viện|tuyến)|giấy chuyển',
     f'Theo khoản 1 Điều 26 {HEALTH}, người tham gia được đổi nơi đăng ký khám bệnh, chữa bệnh ban đầu trong 15 ngày đầu của mỗi quý. '
     'Như vậy, bạn đổi được trong 15 ngày đầu của mỗi quý, tức là đầu tháng 1, tháng 4, tháng 7 và tháng 10. Bạn làm đơn ở cơ quan bảo hiểm xã hội, hoặc nhờ công ty làm nếu đang đi làm.'),
    ((r'cấp cứu', r'khác tỉnh|tỉnh khác|trái tuyến|nơi khác|bất kỳ|bệnh viện (?:nào|khác|lớn|trung ương|tỉnh)|không đúng tuyến', r'bảo hiểm|bhyt|\bthẻ\b'), _OFF + r'|tai nạn lao động|hết cấp cứu',
     f'Theo khoản 5 Điều 22 {HEALTH}, trong trường hợp cấp cứu, người có thẻ được hưởng 100% mức hưởng tại bất kỳ cơ sở khám bệnh, chữa bệnh nào. '
     'Như vậy, có, cấp cứu ở bệnh viện nào cũng được bảo hiểm trả như đi đúng tuyến, thường là 80% chi phí theo mức ghi trên thẻ. Bạn xuất trình thẻ và giấy tờ tùy thân trước khi ra viện.'),
    ((r'về quê|đi (?:công tác|thăm)|nghỉ (?:tết|hè|lễ)|ăn tết', r'\bkhám\b|đi viện|nằm viện|\bđau\b|\bốm\b', r'bảo hiểm|bhyt|\bthẻ\b', r'trả|được không|có được|dùng được|thanh toán'), _OFF + r'|cấp cứu|tai nạn',
     f'Theo khoản 3 Điều 22 {HEALTH}, tạm trú, lưu trú nơi khác thì được khám ở cơ sở cấp cơ bản phù hợp nơi đó và được trả như đúng tuyến. Theo khoản 1 Điều 4 Thông tư số 01/2025/TT-BYT, về quê nghỉ phép, thăm nhà, công tác dưới 30 ngày có khai báo lưu trú thì thuộc diện này. '
     'Như vậy, có, bảo hiểm vẫn trả theo mức hưởng của thẻ nếu bạn đã khai báo lưu trú ở nơi về. Bạn mang thẻ hoặc căn cước và thông tin lưu trú khi đi khám. Bệnh cấp cứu thì vào bệnh viện nào cũng được.'),
    ((r'\bmất\b|\bchết\b|qua đời', r'\btuất\b|mai táng', r'\d+ năm (?:rồi|nay|trước)|mấy năm|lâu rồi|quá hạn|trễ|muộn|giờ mới|bây giờ mới|quá 90 ngày', r'\bcòn\b|được không|kịp|có được|làm sao'), _OFF + r'|đóng (?:được )?\d+ năm|tuổi',
     f'Theo khoản 1 Điều 91 {LAW}, thân nhân nộp hồ sơ tuất, mai táng trong 90 ngày kể từ ngày người đóng bảo hiểm mất. Theo khoản 1 Điều 92 Luật này, nộp quá hạn thì phải giải trình bằng văn bản gửi kèm hồ sơ. '
     'Như vậy, có, quá 90 ngày vẫn nộp được, gia đình viết thêm bản giải trình lý do chậm rồi gửi kèm hồ sơ. Bạn nộp ở cơ quan bảo hiểm xã hội, mang theo sổ bảo hiểm của người mất và giấy chứng tử.'),
    ((r'xuất khẩu lao động|đi (?:làm|lao động)[^.?!]{0,15}(?:nước ngoài|nhật|hàn|đài loan)', r'phải đóng|có đóng|đóng bảo hiểm', r'việt nam|trong nước|bảo hiểm xã hội|ở nhà'), _OFF + rf'|\brút\b|hai nơi|về nước|công ty cử|phần trăm|%|{HOW_MANY}',
     f'Theo điểm g khoản 1 Điều 2 {LAW}, người lao động đi làm việc ở nước ngoài theo hợp đồng thuộc diện đóng bảo hiểm xã hội bắt buộc, trừ khi điều ước quốc tế có quy định khác. '
     'Như vậy, có, đi làm việc ở nước ngoài theo hợp đồng thì vẫn phải đóng bảo hiểm xã hội bắt buộc ở Việt Nam. Nước nào có hiệp định về bảo hiểm xã hội với Việt Nam thì theo hiệp định đó, bạn hỏi công ty đưa đi.'),
    ((r'tự nguyện', r'(?:cả |luôn |nhiều |\d |một lần cho )(?:\d{1,2} )?năm|\d năm (?:một lần|liền|luôn)|trước (?:cho )?nhiều năm', r'một lần|1 lần|\bluôn\b|\btrước\b', r'được không|có được|có thể'), _OFF + r'|\brút\b|còn thiếu|tuổi|thai sản|đã đóng|lương hưu',
     f'Theo điểm đ khoản 2 Điều 36 {LAW}, người tham gia tự nguyện được chọn đóng một lần cho nhiều năm về sau, với số tiền thấp hơn so với đóng hằng tháng. Theo khoản 1 Điều 6 Nghị định số 159/2025/NĐ-CP, mỗi lần không quá 5 năm. '
     'Như vậy, có, bạn được đóng một lần cho nhiều năm về sau, mỗi lần tối đa 5 năm, và số tiền còn được giảm so với đóng từng tháng. Bạn đăng ký với cơ quan bảo hiểm xã hội hoặc điểm thu gần nhà.'),
    ((r'lương hưu', r'vừa[^.?!]{0,40}(?:đi làm|làm việc|lương)|đi làm (?:thêm|tiếp|lại)|làm thêm', _CAN), _OFF + r'|suy giảm|tai nạn|\d+ năm|tuổi|có phải đóng',
     f'Theo khoản 2 Điều 149 {LABOUR}, người đang hưởng lương hưu mà làm việc theo hợp đồng mới thì vẫn hưởng chế độ hưu trí, cộng với tiền lương và quyền lợi theo hợp đồng. '
     'Như vậy, có, bạn vừa nhận lương hưu vừa nhận lương đi làm bình thường. Lúc này không phải đóng bảo hiểm xã hội nữa, công ty trả thêm phần tiền đó vào lương cho bạn.'),
    ((r'lương hưu|nghỉ hưu|về hưu', r'đóng (?:tiền )?(?:bảo hiểm y tế|bhyt)|mua (?:bảo hiểm y tế|bhyt|thẻ)', r'có phải|có cần|phải (?:đóng|mua)|ai đóng'), _OFF + r'|chưa (?:đủ|được)|chờ',
     f'Theo điểm a khoản 2 Điều 12 {HEALTH}, người đang hưởng lương hưu thuộc nhóm do cơ quan bảo hiểm xã hội đóng bảo hiểm y tế. '
     'Như vậy, không, đang nhận lương hưu thì cơ quan bảo hiểm xã hội đóng bảo hiểm y tế cho bạn, không trừ vào lương hưu. Đi khám đúng quy định được trả 95% chi phí.'),
    ((r'thất nghiệp', rf'(?:tối đa|cao nhất|nhiều nhất)[^.?!]{{0,25}}(?:{HOW_MANY}|tiền)|{HOW_MANY}[^.?!]{{0,15}}(?:tối đa|cao nhất)|trần'), _OFF + r'|(?:mấy|bao nhiêu) tháng|\bđóng\b|phạt|\d+ (?:năm|tháng)|học nghề',
     f'Theo khoản 1 Điều 39 {_JOB_LAW}, trợ cấp thất nghiệp mỗi tháng bằng 60% bình quân lương đóng 06 tháng gần nhất, tối đa bằng 05 lần lương tối thiểu tháng theo vùng. '
     f'Như vậy, mức cao nhất một tháng ở vùng I là {vnd(5 * 5_310_000)}, vùng II là {vnd(5 * 4_730_000)}. Vùng III là {vnd(5 * 4_140_000)}, vùng IV là {vnd(5 * 3_700_000)}. Vùng tính theo nơi công ty bạn làm.'),
    ((r'sinh đôi|thai đôi|song thai|hai thai', r'khám', r'nghỉ', r'nhiều hơn|thêm|gấp đôi|mấy lần|bao nhiêu'), _OFF,
     f'Theo khoản 1 Điều 51 {LAW}, lao động nữ mang thai được nghỉ khám thai tối đa 05 lần, mỗi lần không quá 02 ngày, không phân biệt một thai hay nhiều thai. '
     'Như vậy, không, mang thai đôi vẫn được nghỉ khám thai tối đa 5 lần, mỗi lần tối đa 2 ngày, bảo hiểm xã hội trả tiền. Khám nhiều hơn thì dùng phép năm hoặc xin nghỉ không lương.'),
    ((r'tiền (?:ốm|nghỉ ốm|ốm đau)|trợ cấp ốm', r'bao lâu|khi nào|mấy ngày|bao giờ', r'\bcó\b|\bvề\b|nhận|\btrả\b|lãnh'), _OFF + r'|tối đa|được nghỉ|nộp (?:giấy|hồ sơ) (?:trễ|muộn)|chưa (?:có|nhận|trả)',
     f'Theo khoản 2 và khoản 3 Điều 48 {LAW}, công ty lập hồ sơ gửi cơ quan bảo hiểm xã hội trong 07 ngày làm việc, cơ quan bảo hiểm xã hội giải quyết trong 07 ngày làm việc. '
     'Như vậy, từ lúc bạn nộp đủ giấy cho công ty thì khoảng 14 ngày làm việc là có tiền, gồm 7 ngày làm việc của công ty và 7 ngày làm việc của cơ quan bảo hiểm xã hội. Bạn nộp giấy trong 45 ngày kể từ ngày đi làm lại.'),
    ((r'(?:căn cứ|tính|dùng)[^.?!]{0,12}đóng (?:bảo hiểm|bhxh)|đóng (?:bảo hiểm|bhxh)[^.?!]{0,25}(?:gồm|tính trên|khoản nào)|lương đóng (?:bảo hiểm|bhxh)', r'\blương\b|phụ cấp', r'những khoản|khoản nào|lương nào|mức lương|gồm|phụ cấp'),
     _OFF + r'|thấp nhất|cao nhất|tối thiểu|tối đa|tự nguyện|lương hưu|thất nghiệp|(?:%|phần trăm)|hộ kinh doanh|chủ hộ|ăn trưa|xăng|điện thoại|thưởng',
     f'Theo khoản 1 Điều 7 {DECREE}, tiền lương làm căn cứ đóng bảo hiểm xã hội bắt buộc là tiền lương tháng, gồm mức lương theo công việc hoặc chức danh, phụ cấp lương và các khoản bổ sung khác. '
     'Như vậy, lương đóng bảo hiểm gồm mức lương theo công việc hoặc chức danh, phụ cấp lương, và khoản bổ sung ghi trong hợp đồng, trả thường xuyên, ổn định mỗi kỳ lương. Khoản thay đổi theo năng suất thì không tính.'),
    ((r'(?:trả|chuyển|phát)? ?lương', r'thấp hơn[^.?!]{0,20}tối thiểu|dưới (?:mức )?(?:lương )?tối thiểu', r'công ty|\bchủ\b|\bsếp\b|quán'), _OFF + r'|bảo hiểm|\d triệu',
     f'Theo khoản 2 Điều 90 {LABOUR}, mức lương theo công việc hoặc chức danh không được thấp hơn mức lương tối thiểu. Theo khoản 3 Điều 23 {_FINES}, trả thấp hơn thì bị phạt ít nhất từ 20.000.000 đồng đến 30.000.000 đồng. '
     'Như vậy, công ty trả thấp hơn lương tối thiểu vùng là trái luật và phải trả bù phần thiếu cho bạn. Bạn yêu cầu bằng văn bản, không được thì báo công đoàn hoặc cơ quan lao động địa phương.'),
    ((r'công ty|\bsếp\b|\bchủ\b|đơn vị|nghỉ việc', _BOOK, r'(?:không|chưa|chẳng)[^.?!]{0,12}(?:trả|chốt|đưa)|\bgiữ\b|hẹn[^.?!]{0,25}trả|mới (?:trả|chốt)'), _OFF + r'|\bnợ\b|\bphạt\b|phá sản|hai sổ|2 sổ|giữ hay|giải thể',
     f'Theo điểm a khoản 3 Điều 48 {LABOUR}, khi chấm dứt hợp đồng công ty phải hoàn thành thủ tục xác nhận thời gian đóng bảo hiểm và trả lại sổ. '
     'Như vậy, không đúng, bạn nghỉ việc là công ty phải chốt và trả sổ, không được giữ lại. Bạn gửi yêu cầu bằng văn bản, vẫn không trả thì báo cơ quan bảo hiểm xã hội nơi công ty đóng.'),
    ((r'viết đơn|làm đơn|ký đơn|đơn (?:xin )?(?:tự nguyện )?nghỉ|đơn xin thôi', r'công ty|\bsếp\b|\bchủ\b|quản lý|nhân sự|\bép\b', r'\bkêu\b|\bép\b|\bbắt\b|yêu cầu|bảo|gợi ý', r'nên|có phải|làm sao|được không|thì sao'), _OFF + r'|thai sản|lương hưu',
     f'Theo khoản 1 Điều 47 {LABOUR}, công ty cho nghỉ vì đổi cơ cấu hoặc lý do kinh tế thì phải trả trợ cấp mất việc làm, thấp nhất 02 tháng lương. Tự xin nghỉ thì không có khoản này. '
     'Như vậy, bạn không nên viết đơn nếu mình không muốn nghỉ. Viết đơn thì thành bạn tự xin nghỉ, mất trợ cấp mất việc và khó đòi bồi thường. Công ty muốn cho nghỉ thì phải có lý do đúng luật và báo trước.'),
    ((r'\bbầu\b|mang thai|có thai|thai \d', r'hết (?:hạn )?hợp đồng|hợp đồng[^.?!]{0,12}hết', r'không ký (?:tiếp|lại|nữa)|cho nghỉ|chấm dứt|có được'), _OFF + r'|thất nghiệp',
     f'Theo khoản 3 Điều 137 {LABOUR}, hợp đồng hết hạn trong lúc người lao động mang thai hoặc nuôi con dưới 12 tháng tuổi thì được ưu tiên ký hợp đồng mới. Theo khoản 1 Điều 34 Bộ luật này, hết hạn là một trường hợp chấm dứt hợp đồng. '
     'Như vậy, được, hết hạn thì công ty có quyền không ký tiếp, nhưng nếu cần người thì phải ưu tiên bạn. Bạn đã đóng đủ 6 tháng trong 12 tháng trước khi sinh thì nghỉ rồi vẫn hưởng thai sản.'),
    ((_BOOK, r'\bbán\b|\bmua\b|cầm (?:cố|đồ|sổ)|thế chấp|\bvay\b|đặt cọc'), _OFF + r'|bảo hiểm y tế|bán hàng|mua (?:tiếp|thêm|bảo hiểm)|mua nhà',
     f'Theo khoản 9 Điều 9 {LAW}, cầm cố, mua bán, thế chấp, đặt cọc sổ bảo hiểm xã hội dưới mọi hình thức là hành vi bị nghiêm cấm. '
     'Như vậy, không, luật cấm mua bán, cầm cố, thế chấp sổ bảo hiểm xã hội. Cần tiền gấp thì bạn hỏi cơ quan bảo hiểm xã hội xem mình có đủ điều kiện nhận trợ cấp hoặc rút một lần không, đừng bán sổ.'),
    ((r'bán hàng|buôn bán|làm (?:ruộng|nông|tự do)|nội trợ|ở nhà|freelance|tự làm', r'lương hưu', r'đóng|tham gia', r'kiểu gì|thế nào|cách nào|ra sao|làm sao|được không|loại nào'), _OFF + r'|công ty|\d+ (?:năm|tuổi)|hộ kinh doanh',
     f'Theo khoản 4 Điều 2 {LAW}, công dân Việt Nam từ đủ 15 tuổi trở lên không thuộc diện bắt buộc thì được tham gia bảo hiểm xã hội tự nguyện. Theo Điều 98 Luật này, đủ tuổi nghỉ hưu và đóng từ đủ 15 năm thì có lương hưu. '
     'Như vậy, bạn đóng bảo hiểm xã hội tự nguyện, đủ 15 năm và đủ tuổi thì có lương hưu hằng tháng. Mỗi tháng đóng 22% mức thu nhập mình chọn, đăng ký ở cơ quan bảo hiểm xã hội. Có đăng ký hộ kinh doanh nộp thuế kê khai thì lại phải đóng bắt buộc.'),
    ((r'covid|\bcúm\b|sốt xuất huyết|sốt siêu vi|đau mắt|thủy đậu|quai bị|viêm (?:phổi|họng|dạ dày|ruột)|đau (?:lưng|dạ dày|ruột thừa)', r'nghỉ', r'có (?:được )?(?:tiền|lương|trả|hưởng)|được trả|được hưởng|bảo hiểm (?:có )?trả'), _OFF + r'|\bcon\b|\bbé\b|\bcháu\b|y tế|bhyt|tự nguyện',
     f'Theo điểm a khoản 1 Điều 42 và Điều 45 {LAW}, nghỉ việc điều trị bệnh không phải bệnh nghề nghiệp thì được hưởng ốm đau, mỗi ngày bằng 75% lương đóng bảo hiểm chia cho 24. '
     'Như vậy, có, bạn đang đóng bắt buộc thì được tiền ốm đau cho những ngày nghỉ. Bạn cần giấy ra viện hoặc giấy chứng nhận nghỉ việc hưởng bảo hiểm xã hội, tự nghỉ ở nhà không có giấy thì không được.'),
    ((r'cận thị|viễn thị|loạn thị|tật khúc xạ|mắt lác|mổ (?:mắt )?cận|bắn mắt', r'bảo hiểm|bhyt|\bthẻ\b'), _OFF,
     f'Theo khoản 7 Điều 23 {HEALTH}, điều trị lác và tật khúc xạ của mắt cho người từ đủ 18 tuổi trở lên thì không được bảo hiểm y tế trả. '
     'Như vậy, từ đủ 18 tuổi thì không được bảo hiểm y tế trả tiền chữa cận thị, bạn tự trả hết. Chưa đủ 18 tuổi thì được trả theo mức hưởng của thẻ. Tiền mua kính thì tuổi nào cũng tự trả.'),
    ((r'sinh viên|học đại học|đi học', r'đi làm|làm (?:thêm|công ty|việc)', r'bảo hiểm y tế|bhyt', r'ở đâu|bên nào|chỗ nào|theo (?:đâu|ai|trường)|hai (?:nơi|bên|thẻ)|cả hai|ở trường'), _OFF + r'|hộ gia đình',
     f'Theo điểm a khoản 5 Điều 13 {HEALTH}, một người thuộc nhiều diện thì đóng bảo hiểm y tế theo diện đầu tiên tính theo thứ tự ở Điều 12. Người lao động ở khoản 1, học sinh, sinh viên ở khoản 4. '
     'Như vậy, đi làm có hợp đồng thuộc diện đóng bắt buộc thì bạn đóng bảo hiểm y tế ở công ty, không đóng ở trường nữa. Bạn báo với trường mã thẻ đang có. Làm thêm mà không thuộc diện đóng thì vẫn đóng ở trường.'),
    ((r'bệnh binh|thương binh', r'\bbà\b|\bmẹ\b|\bbố\b|\bông\b|người nhà|gia đình', r'thẻ|bảo hiểm y tế|bhyt', r'có được|được (?:cấp|không)|miễn phí'), _OFF + r'|bao nhiêu phần trăm|mức hưởng',
     f'Theo điểm k khoản 3 Điều 12 {HEALTH}, thân nhân của người có công được nhà nước đóng bảo hiểm y tế. Theo điểm b khoản 2 Điều 2 Thông tư số 30/2019/TT-BLĐTBXH, với thương binh, bệnh binh thì phải có tỷ lệ tổn thương từ 61% trở lên. '
     'Như vậy, có, nếu thương binh, bệnh binh có tỷ lệ tổn thương từ 61% trở lên thì vợ, chồng, cha mẹ được cấp thẻ miễn phí. Con thì từ trên 6 tuổi đến dưới 18 tuổi, lớn hơn phải còn đi học hoặc khuyết tật nặng.'),
    ((r'tự nguyện', _DIED, r'mai táng|ma chay|đám tang'), _OFF + r'|\d+ (?:năm|tháng)|triệu',
     f'Theo khoản 1 và khoản 2 Điều 109 {LAW}, người đóng bảo hiểm xã hội từ đủ 60 tháng trở lên hoặc đang hưởng lương hưu mà chết thì người lo mai táng được trợ cấp bằng 10 lần mức tham chiếu. '
     f'Như vậy, người lo mai táng nhận {vnd(10 * REFERENCE_LEVEL)}, nếu người mất đã đóng từ đủ 60 tháng trở lên. Đóng chưa đủ 60 tháng thì không có khoản này, gia đình vẫn được xét tuất một lần.'),
    ((r'thử việc|học việc|học nghề|tập nghề', r'dập|\bép\b|\bcắt\b|\bcán\b|\bkẹt\b|\bbỏng\b|điện giật|' + _HURT, r'\bchủ\b|công ty|xưởng'), _OFF + r'|\d ?%|phần trăm|đường (?:đi|về)|sa thải|cắt (?:lương|giảm)',
     f'Theo khoản 2 Điều 70 {SAFETY}, công ty có trách nhiệm với người học nghề, tập nghề, thử việc bị tai nạn lao động như với người lao động chính thức. '
     'Như vậy, có, chủ phải trả viện phí, trả đủ lương lúc điều trị và bồi thường hoặc trợ cấp khi suy giảm từ 5% trở lên. Bạn yêu cầu lập biên bản tai nạn lao động rồi đi giám định.'),
)


def _probation_pay(text: str) -> str | None:
    """Lương thử việc có thấp hơn 85% lương chính thức không (Điều 26)."""
    pays = [float(n.replace(',', '.')) for n in re.findall(r'(\d{1,3}(?:[.,]\d)?) (?:triệu|tr\b)', text)]
    if not (_has(r'thử việc', text) and len(pays) == 2 and _has(r'\blương\b|\btrả\b', text) and _has(_CAN + r'|đúng luật|đúng hay sai', text)) or _has(r'bảo hiểm|đóng', text):
        return None
    full, trial = max(pays), min(pays)
    least = vnd(round(full * 850_000))
    said = f'không, thử việc phải được trả ít nhất {least}, mà công ty chỉ trả {vnd(round(trial * 1_000_000))} là thiếu. Bạn yêu cầu công ty trả bù phần còn thiếu' if trial < 0.85 * full else \
        f'có, mức {vnd(round(trial * 1_000_000))} không thấp hơn 85% lương chính thức, tức {least}, nên đúng luật'
    return f'Theo Điều 26 {LABOUR}, lương thử việc do hai bên thỏa thuận nhưng ít nhất bằng 85% mức lương của công việc đó. Như vậy, {said}.'


def _lump_for_extra_years(text: str) -> str | None:
    """Đóng N năm thì khi nghỉ hưu có thêm trợ cấp một lần không (Điều 68)."""
    sexes = {sex for sex, words in (('nam', r'\bnam\b|\bbố\b|\bchồng\b|\bông\b'), ('nữ', r'\bnữ\b|\bmẹ\b|\bvợ\b|\bbà\b')) if _has(words, text)}
    years = re.findall(r'(\d{2}) năm', text)
    if not (len(sexes) == 1 and len(years) == 1 and int(years[0]) >= 25 and _has(r'đóng|tham gia', text) and _has(r'thêm[^.?!]{0,20}một lần|thêm (?:tiền|khoản|trợ cấp)|trợ cấp một lần', text) and _has(_CAN + r'|được gì', text)) or \
            _has(_OFF + r'|\brút\b|' + _DIED + r'|đóng thêm|tai nạn', text):
        return None
    sex = sexes.pop()
    paid, line = int(years[0]), 35 if sex == 'nam' else 30
    extra = paid - line
    months = f'{extra / 2:g}'.replace('.', ',')
    said = (f'có, bạn đóng {paid} năm, hơn {extra} năm so với mốc {line} năm, nên khi nghỉ hưu được thêm {months} tháng lương bình quân. Đủ tuổi hưu rồi mà vẫn đóng tiếp thì mỗi năm đóng thêm sau tuổi hưu được 2 tháng' if extra > 0
            else f'không, lao động {sex} phải đóng hơn {line} năm mới có khoản này, mà bạn mới đóng {paid} năm')
    return (f'Theo khoản 1 và khoản 2 Điều 68 {LAW}, lao động nam đóng hơn 35 năm, lao động nữ đóng hơn 30 năm thì khi nghỉ hưu có trợ cấp một lần. Mỗi năm vượt được 0,5 tháng bình quân lương đóng bảo hiểm. '
            f'Như vậy, {said}.')


def _sick_child_over_the_cap(text: str) -> str | None:
    """Con ốm nghỉ N ngày trong năm có được trả hết không (khoản 1 Điều 44)."""
    away = re.search(r'nghỉ (?:chăm con )?(\d{2}) ngày', text, re.I)
    if not (away and _has(r'\bcon\b[^.?!]{0,15}(?:ốm|bệnh)', text) and _has(r'trong năm|một năm|cả năm|năm nay', text) and _has(r'hết không|đủ không|có được|được (?:trả|hưởng)', text)) or _has(_OFF + r'|\d+ tuổi|hai con|2 con', text):
        return None
    days = int(away[1])
    said = 'không, vượt mức tối đa nên không được trả hết' if days > 20 else 'có, nếu con dưới 3 tuổi. Con từ 3 đến dưới 7 tuổi thì chỉ được trả tối đa 15 ngày' if days > 15 else 'có, chưa vượt mức tối đa của năm nếu con dưới 7 tuổi'
    more = '. Con dưới 3 tuổi được trả tối đa 20 ngày, từ 3 đến dưới 7 tuổi tối đa 15 ngày. Mẹ hết ngày thì cha nghỉ tiếp được, cha có số ngày riêng' if days > 20 else ''
    return f'Theo khoản 1 Điều 44 {LAW}, mỗi năm cha hoặc mẹ được nghỉ chăm con ốm tối đa 20 ngày cho mỗi con dưới 03 tuổi, 15 ngày cho mỗi con từ 03 đến dưới 07 tuổi. Như vậy, {said}{more}.'


def _late_pay(text: str) -> str | None:
    """Trả lương chậm mấy ngày thì phải đền thêm (khoản 4 Điều 97)."""
    late = re.search(r'(?:chậm|trễ|muộn)[^.?!\d]{0,12}(\d{1,3}) ngày', text, re.I)
    if not (late and _has(r'\blương\b', text) and _has(r'\bđền\b|\blãi\b|bồi thường|trả thêm|thêm tiền', text)) or _has(_OFF + r'|bảo hiểm|lương hưu|đi (?:trễ|muộn)', text):
        return None
    days = int(late[1])
    said = f'có, trả lương chậm {days} ngày là từ 15 ngày trở lên, nên công ty phải đền thêm ít nhất bằng tiền lãi ngân hàng kỳ hạn 1 tháng của số lương trả chậm' if days >= 15 else \
        f'chưa, luật chỉ bắt đền thêm tiền lãi khi chậm từ 15 ngày trở lên, mà công ty mới chậm {days} ngày'
    return (f'Theo khoản 4 Điều 97 {LABOUR}, trả lương chậm từ 15 ngày trở lên thì phải đền bù ít nhất bằng tiền lãi của số tiền trả chậm. Dù có lý do bất khả kháng cũng không được chậm quá 30 ngày. '
            f'Như vậy, {said}. Công ty trả lương không đúng hạn thì bạn được nghỉ việc mà không cần báo trước.')


_REGIONS = (('I', 5_310_000), ('II', 4_730_000), ('III', 4_140_000), ('IV', 3_700_000))


def _below_minimum(text: str) -> str | None:
    """Lương N triệu có thấp hơn lương tối thiểu vùng không (khoản 1 Điều 3 Nghị định 293)."""
    pay = re.search(r'(\d{1,2})(?:[.,](\d))? triệu(?: (\d)(?!\d))?', text, re.I)
    if not (pay and _has(r'tối thiểu', text) and _has(r'thấp hơn|dưới|đủ|đúng (?:luật|không)|ít hơn|có được', text) and _has(r'\blương\b', text)) or _has(r'bảo hiểm|theo giờ|lương hưu', text):
        return None
    amount = int(pay[1]) * 1_000_000 + int(pay[2] or pay[3] or 0) * 100_000
    below = [f'vùng {name} là {vnd(least)}' for name, least in _REGIONS if amount < least]
    said = f'{vnd(amount)} một tháng thấp hơn mức tối thiểu {", ".join(below)}' if below else f'không, {vnd(amount)} một tháng không thấp hơn mức tối thiểu của vùng nào'
    place = ' Trung tâm Hà Nội, Thành phố Hồ Chí Minh thuộc vùng I.' if _has(r'hà nội|hồ chí minh|sài gòn', text) else ''
    return (f'Theo khoản 1 Điều 3 {_WAGES}, lương tối thiểu tháng ở vùng I là {vnd(5_310_000)}, vùng II là {vnd(4_730_000)}. Vùng III là {vnd(4_140_000)}, vùng IV là {vnd(3_700_000)}. '
            f'Như vậy, {"có, " if below and not _has(HOW_MANY, text) else ""}{said}.{place} Mức này tính cho người làm đủ giờ trong tháng.')


def _sick_days_and_paying(text: str) -> str | None:
    """Nghỉ ốm mấy ngày trong tháng thì tháng đó có đóng không (khoản 5 Điều 33)."""
    away = re.search(r'nghỉ (?:ốm|bệnh)[^.?!\d]{0,10}(\d{1,2}) ngày', text, re.I)
    if not (away and _has(r'tháng (?:đó|này|ấy)', text) and _has(r'phải đóng|có đóng|được (?:tính|cộng)', text) and _has(r'bảo hiểm', text)) or _has(_OFF + r'|triệu|y tế|bhyt|thất nghiệp', text):
        return None
    days = int(away[1])
    said = (f'không, nghỉ ốm {days} ngày làm việc không có lương thì tháng đó bạn không phải đóng, và tháng đó không cộng vào thời gian đóng' if days >= 14
            else f'có, mới nghỉ {days} ngày, chưa tới 14 ngày làm việc nên tháng đó vẫn đóng bình thường')
    return f'Theo khoản 5 Điều 33 {LAW}, không hưởng lương từ 14 ngày làm việc trở lên trong tháng thì không phải đóng bảo hiểm xã hội tháng đó. Như vậy, {said}. Tiền ốm đau của những ngày nghỉ bạn vẫn được nhận.'


def _years_add_up(text: str) -> str | None:
    """Đóng ở nhiều công ty có cộng lại không (khoản 6 Điều 3)."""
    years = [int(n) for n in re.findall(r'(\d{1,2}) năm', text)]
    if not (_has(r'cộng (?:lại|dồn|chung)|tính (?:chung|gộp)|gộp lại', text) and _has(r'công ty|chỗ|nơi|tự nguyện', text) and _has(r'đóng', text) and _has(r'bảo hiểm', text) and len(years) == 2) or \
            _has(_OFF + r'|triệu|y tế|bhyt|thất nghiệp|\brút\b|tuổi|hai sổ|2 sổ', text):
        return None
    total = sum(years)
    more = ', đủ 15 năm để hưởng lương hưu khi đủ tuổi' if total >= 15 else ''
    return (f'Theo khoản 6 Điều 3 {LAW}, thời gian đóng bảo hiểm xã hội là tổng thời gian đã đóng bắt buộc và tự nguyện. '
            f'Như vậy, có, {years[0]} năm và {years[1]} năm được cộng lại thành {total} năm{more}, dù đóng ở nhiều nơi. Bạn chỉ dùng một mã số bảo hiểm xã hội, lỡ có hai sổ thì xin gộp lại.')


def _pension_and_social_allowance(text: str) -> str | None:
    """Có lương hưu rồi thì có thêm trợ cấp hưu trí xã hội không (điểm b khoản 1 Điều 2 Nghị định 176)."""
    if not (_has(r'lương hưu', text) and _has(r'hưu trí xã hội|người (?:già|cao tuổi)|500 ?(?:nghìn|ngàn|\.000)', text) and _has(r'thêm|cộng|cả hai|\bnữa\b|cùng lúc', text) and _has(_CAN, text)) or _has(_DIED, text):
        return None
    small, big = re.search(r'lương hưu[^.?!\d]{0,20}(\d{2,3}) ?(?:nghìn|ngàn|\.000)\b', text, re.I), re.search(r'lương hưu[^.?!\d]{0,20}(\d{1,2}(?:[.,]\d)?) triệu', text, re.I)
    law = f'Theo điểm b khoản 1 Điều 2 {_OLD_AGE}, trợ cấp hưu trí xã hội dành cho người không có lương hưu, hoặc lương hưu thấp hơn mức trợ cấp {vnd(500_000)} một tháng. '
    if small and not big and int(small[1]) < 500:
        return f'{law}Như vậy, có, lương hưu {vnd(int(small[1]) * 1000)} thấp hơn {vnd(500_000)} nên được xét hưởng. Điều kiện là đủ 75 tuổi, hoặc từ 70 tuổi nếu thuộc hộ nghèo, cận nghèo, và làm đơn nộp ở xã, phường.'
    said = f'lương hưu {big[1]} triệu đồng đã cao hơn {vnd(500_000)}' if big else f'người có lương hưu từ {vnd(500_000)} trở lên'
    return f'{law}Như vậy, không, {said} {"nên " if big else ""}không được nhận thêm khoản này. Chỉ khi lương hưu thấp hơn {vnd(500_000)} một tháng thì mới được xét.'


def _found_out_late(text: str) -> str | None:
    """Nghỉ việc mấy tháng mới biết có trợ cấp thất nghiệp (điểm c khoản 1 Điều 38)."""
    gone = re.search(r'nghỉ (?:việc|làm)[^.?!\d]{0,15}(\d{1,2}) tháng', text, re.I)
    if not (gone and _has(r'thất nghiệp', text) and _has(r'mới biết|giờ mới|quên|chưa (?:làm|nộp)', text) and _has(r'còn|được không|kịp|có được', text)) or _has(_OFF + r'|triệu|đang (?:hưởng|nhận|lãnh)', text):
        return None
    months = int(gone[1])
    said = (f'không được, bạn đã nghỉ {months} tháng, quá hạn 3 tháng nên lần này không được hưởng. Thời gian đã đóng không mất mà được cộng vào lần sau' if months > 3
            else f'còn kịp, bạn mới nghỉ {months} tháng, nộp hồ sơ ngay tại trung tâm dịch vụ việc làm trước khi hết 3 tháng')
    return f'Theo điểm c khoản 1 Điều 38 {_JOB_LAW}, hồ sơ hưởng trợ cấp thất nghiệp phải nộp trong 03 tháng kể từ ngày nghỉ việc. Như vậy, {said}.'


def _parent_with_a_sick_child(text: str) -> str | None:
    """Con mấy tuổi ốm thì cha hay mẹ được nghỉ (khoản 1 Điều 44)."""
    age = re.search(r'\b(?:con|bé|cháu)\b[^.?!\d]{0,15}(\d{1,2}) tuổi', text, re.I)
    if not (age and _has(r'\bốm\b|bệnh|\bsốt\b|tay chân miệng|nằm viện|viêm|tiêu chảy', text) and _has(r'\bbố\b|\bcha\b|\bba\b|\bchồng\b', text) and _has(r'nghỉ', text) and _has(_CAN + r'|chỉ mẹ', text)) or _has(_OFF + r'|triệu|' + _DIED, text):
        return None
    years = int(age[1])
    if years >= 7:
        return f'Theo khoản 1 Điều 44 {LAW}, chế độ chăm sóc con ốm đau chỉ áp dụng khi con dưới 07 tuổi. Như vậy, không, con {years} tuổi thì cha mẹ không còn tiền chăm con ốm nữa, muốn nghỉ thì xin nghỉ phép.'
    days = 20 if years < 3 else 15
    return (f'Theo khoản 1 Điều 44 {LAW}, cha hoặc mẹ đang đóng bắt buộc được nghỉ chăm con ốm, mỗi con tối đa 20 ngày một năm nếu dưới 03 tuổi, 15 ngày nếu từ 03 đến dưới 07 tuổi. '
            f'Như vậy, có, cha nghỉ chăm con ốm được như mẹ, con {years} tuổi thì tối đa {days} ngày làm việc một năm. Mỗi ngày bằng 75% lương đóng bảo hiểm chia cho 24, cần giấy ra viện hoặc giấy nghỉ việc hưởng bảo hiểm xã hội.')


def _commune_helper_out_of_work(text: str) -> str | None:
    if not (_has(r'không chuyên trách|trưởng (?:thôn|ấp|bản)|tổ trưởng[^.?!]{0,5}dân phố', text) and _has(r'thất nghiệp', text)) or _has(_OFF + r'|đóng (?:bảo hiểm )?thất nghiệp|\d (?:năm|tháng)|trước (?:đó|đây)|chuyển sang', text):
        return None
    return (f'Theo khoản 1 Điều 31 {_JOB_LAW}, bảo hiểm thất nghiệp dành cho người làm việc theo hợp đồng lao động, hợp đồng làm việc. Người hoạt động không chuyên trách ở xã, thôn không có trong danh sách này. '
            'Như vậy, không, người hoạt động không chuyên trách không đóng bảo hiểm thất nghiệp nên nghỉ việc không có trợ cấp thất nghiệp. Thời gian đóng bảo hiểm xã hội vẫn được giữ nguyên.')


def _pregnant_not_seven_months(text: str) -> str | None:
    """Mang thai chưa tới tháng thứ 7 mà bị bắt làm đêm, tăng ca (khoản 1 và khoản 2 Điều 137, khoản 2 Điều 107)."""
    month = re.search(r'(?:mang thai|có bầu|\bbầu\b|có thai)[^.?!\d]{0,12}(?:tháng thứ )?([1-6]) ?(?:tháng|\b)', text, re.I)
    night = _has(r'ca đêm|làm đêm|ban đêm', text)
    if not (month and (night or _has(r'tăng ca|làm thêm', text)) and _has(_CAN + r'|từ chối|có quyền|\bbắt\b', text)) or _has(_OFF + r'|lương|vùng (?:cao|sâu)|hải đảo|\d tháng tuổi', text):
        return None
    if not night:
        return (f'Theo khoản 2 Điều 107 {LABOUR}, làm thêm giờ phải được người lao động đồng ý. Theo khoản 1 Điều 137 Bộ luật này, từ tháng thứ 07 của thai kỳ thì công ty không được huy động làm thêm. '
                'Như vậy, có, bạn được từ chối tăng ca, vì làm thêm giờ lúc nào cũng phải có bạn đồng ý. Bạn báo cho công ty biết mình đang mang thai.')
    return (f'Theo khoản 1 Điều 137 {LABOUR}, công ty không được dùng người mang thai từ tháng thứ 07 làm đêm. Theo khoản 2 Điều này, làm nghề nặng nhọc, độc hại mà báo có thai thì được chuyển việc nhẹ hơn hoặc bớt 01 giờ làm mỗi ngày. '
            f'Như vậy, chưa, mang thai {int(month[1])} tháng thì luật chưa cấm làm đêm, từ tháng thứ 7 bạn mới được quyền từ chối. Bạn vẫn nên đề nghị công ty đổi ca, việc nặng nhọc thì được chuyển sang việc nhẹ hơn.')


def _hour_until_a_year(text: str) -> str | None:
    """Con mấy tháng thì còn được nghỉ 60 phút mỗi ngày (khoản 4 Điều 137)."""
    age = re.search(r'\b(?:con|bé|cháu)\b[^.?!\d]{0,20}(\d{1,2}) tháng', text, re.I)
    if not (age and _has(r'về sớm|đi muộn|đi trễ|cho (?:con |bé )?bú|vắt sữa', text) and _has(r'\bcòn\b', text)) or _has(_OFF + r'|thai sản|bảo hiểm|\bốm\b|\bsốt\b|tăng ca|làm đêm', text):
        return None
    months = int(age[1])
    said = (f'có, con bạn mới {months} tháng, chưa đủ 12 tháng nên mỗi ngày bạn vẫn được nghỉ 60 phút. Muốn dồn vào cuối giờ để về sớm thì thỏa thuận với công ty' if months < 12
            else f'không, con bạn đã {months} tháng, quá 12 tháng nên không còn 60 phút này nữa')
    return f'Theo khoản 4 Điều 137 {LABOUR}, lao động nữ nuôi con dưới 12 tháng tuổi được nghỉ mỗi ngày 60 phút trong thời gian làm việc và vẫn hưởng đủ tiền lương. Như vậy, {said}.'


def _child_card_until(text: str) -> str | None:
    """Trẻ sinh tháng mấy năm nào thì thẻ trẻ em dùng tới ngày nào (khoản 2 Điều 13 Nghị định 188)."""
    born = re.search(r'sinh (?:tháng )?(\d{1,2})(?: năm |/)(20[12]\d)', text, re.I)
    if not (born and _has(r'\bcon\b|\bbé\b|\bcháu\b|trẻ', text) and _has(r'\bthẻ\b', text) and _has(r'hết hạn|khi nào|lúc nào|bao giờ|(?:tới|đến) (?:tháng|ngày)', text)) or _has(_OFF + r'|phần trăm|%', text) or not 1 <= int(born[1]) <= 12:
        return None
    month, year = int(born[1]), int(born[2]) + 6
    if month <= 9:
        point, until, why = 'a', f'30/9/{year}', 'trẻ sinh từ ngày 30 tháng 9 trở về trước thì thẻ dùng đến hết ngày 30 tháng 9 của năm trẻ đủ 6 tuổi'
    else:
        point, until, why = 'b', f'{31 if month in (10, 12) else 30}/{month}/{year}', 'trẻ sinh sau ngày 30 tháng 9 thì thẻ dùng đến hết ngày cuối của tháng trẻ đủ 6 tuổi'
    return (f'Theo điểm {point} khoản 2 Điều 13 {HEALTH_DECREE}, {why}. '
            f'Như vậy, bé sinh tháng {month} năm {born[2]} thì thẻ dùng đến hết ngày {until}. Sau đó bé tham gia theo diện học sinh ở trường, hoặc theo hộ gia đình khi chưa đi học.')


def _late_days(text: str) -> str | None:
    """Chậm đóng N ngày thì nộp thêm bao nhiêu phần trăm (khoản 1 Điều 40)."""
    days = re.search(r'(\d{1,3}) ngày', text)
    if not (days and _has(r'(?:chậm|nợ|trễ|thiếu)[^.?!]{0,20}(?:đóng|nộp|bảo hiểm)|(?:đóng|nộp)[^.?!]{0,15}(?:chậm|trễ|muộn)', text) and _has(r'bảo hiểm', text) and _has(rf'(?:thêm|phạt|lãi)[^.?!]{{0,15}}{HOW_MANY}|{HOW_MANY} (?:phần trăm|%|lãi)', text)) or \
            _has(r'triệu|tự nguyện|y tế|bhyt|thai sản|\bốm\b|lương hưu|công ty nợ (?:em|tôi)', text):
        return None
    late = int(days[1])
    rate = f'{late * 0.03:.2f}'.rstrip('0').rstrip('.').replace('.', ',')
    return (f'Theo khoản 1 Điều 40 {LAW}, chậm đóng thì phải đóng đủ số tiền còn thiếu và nộp thêm 0,03% mỗi ngày tính trên số tiền chậm đóng. '
            f'Như vậy, chậm {late} ngày thì nộp thêm {rate}% số tiền chậm đóng, tức 0,03% mỗi ngày. Ngoài ra còn có thể bị xử phạt hành chính, nên đóng đủ càng sớm càng tốt.')


def _hours_for_the_young(text: str) -> str | None:
    """Chưa đủ 18 tuổi được làm mấy giờ một ngày (Điều 146); 13, 14 tuổi có được đi làm không (Điều 145)."""
    age = re.search(r'\b(1[3-7]) tuổi', text)
    if not age or _has(_OFF + r'|bảo hiểm|\btuất\b|' + _DIED, text):
        return None
    years = int(age[1])
    if _has(rf'(?:{HOW_MANY}|tối đa)[^.?!]{{0,12}}(?:tiếng|giờ)', text) and _has(r'\blàm\b', text):
        if years >= 15:
            return (f'Theo khoản 2 Điều 146 {LABOUR}, người từ đủ 15 tuổi đến chưa đủ 18 tuổi không được làm quá 08 giờ một ngày và 40 giờ một tuần. '
                    f'Như vậy, {years} tuổi được làm tối đa 8 giờ một ngày và 40 giờ một tuần. Tăng ca hay làm đêm thì chỉ được với một số nghề trong danh mục.')
        return (f'Theo khoản 1 Điều 146 {LABOUR}, người chưa đủ 15 tuổi không được làm quá 04 giờ một ngày và 20 giờ một tuần, không được làm thêm giờ, làm đêm. '
                f'Như vậy, {years} tuổi được làm tối đa 4 giờ một ngày và 20 giờ một tuần, và chỉ làm công việc nhẹ.')
    if years < 15 and _has(r'đi làm|bưng bê|phụ (?:quán|bán|việc)|phục vụ|làm thêm', text) and _has(_CAN, text):
        return (f'Theo khoản 1 Điều 145 {LABOUR}, thuê người chưa đủ 15 tuổi phải ký hợp đồng bằng văn bản với cả người đó và người đại diện theo pháp luật, giờ làm không ảnh hưởng đến việc học. '
                f'Như vậy, {years} tuổi chỉ được làm công việc nhẹ nằm trong danh mục cho phép, và phải có cha mẹ cùng ký hợp đồng. Mỗi ngày không quá 4 giờ, không làm ban đêm.')
    return None


def _leave_for_part_of_a_year(text: str) -> str | None:
    """Làm chưa đủ 12 tháng thì ngày phép tính theo số tháng (khoản 2 Điều 113)."""
    worked = re.search(r'làm (?:việc )?(?:được |mới |có )*(\d{1,2}) tháng', text, re.I)
    if not (worked and int(worked[1]) < 12 and _has(rf'{HOW_MANY} (?:ngày|hôm)[^.?!]{{0,12}}phép|phép[^.?!]{{0,15}}{HOW_MANY}', text)) or _has(r'thử việc|bảo hiểm|thai sản|\bốm\b|không phép|giấy phép|xin phép|\d năm', text):
        return None
    months = int(worked[1])
    return (f'Theo khoản 2 Điều 113 {LABOUR}, làm chưa đủ 12 tháng thì số ngày nghỉ hằng năm tính theo tỷ lệ số tháng làm việc. Mức đủ năm là 12 ngày với công việc bình thường. '
            f'Như vậy, làm {months} tháng thì được {months} ngày phép, vẫn hưởng nguyên lương. Nghỉ việc mà chưa dùng hết thì công ty trả tiền cho những ngày còn lại.')


_JOB_WITH_LIST = re.compile(r'lò cao|luyện (?:thép|gang|kim)|đúc (?:thép|gang|đồng)|(?:công nhân |thợ )?may\b|thợ (?:hàn|sơn|mỏ|lặn)|da giày|chế biến (?:thủy|hải) sản|dệt|xi măng|hóa chất|phân bón|lái xe (?:tải|khách|container)|bốc xếp', re.I)


def _job_that_may_retire_early(text: str) -> str | None:
    """Nghề có thể nằm trong danh mục nặng nhọc: đủ 15 năm thì nghỉ hưu sớm tối đa 5 tuổi (điểm b khoản 1 Điều 64)."""
    job, age = _JOB_WITH_LIST.search(text), re.search(r'\b(4[5-9]|5\d|60|61) tuổi', text)
    years = [int(n) for n in re.findall(r'(\d{1,2}) năm', text)]
    sexes = {sex for sex, words in (('nam', r'\bnam\b|\bbố\b|\bchồng\b|\bông\b'), ('nu', r'\bnữ\b|\bmẹ\b|\bvợ\b|\bbà\b')) if _has(words, text)}
    if not (job and age and len(sexes) == 1 and years and max(years) >= 15 and _has(r'nghỉ hưu|về hưu|lương hưu', text) and _has(r'được chưa|được không|có được|đã được|sớm|cần gì', text)) or \
            _has(r'triệu|nặng nhọc|độc hại|hầm lò|suy giảm|\d ?%|sinh năm', text):
        return None
    sex = sexes.pop()
    full_years, full_months = retirement_age(sex, 2026)
    spell = lambda years: f'{years} tuổi {full_months} tháng' if full_months else f'{years} tuổi'
    now, early, who = int(age[1]), full_years - 5, 'lao động nam' if sex == 'nam' else 'lao động nữ'
    name = job[0].lower()
    if now < early:
        verdict = f'chưa, dù nghề {name} có trong danh mục nặng nhọc, độc hại thì năm 2026 {who} cũng phải từ {spell(early)}'
    else:
        verdict = f'có, nếu nghề {name} bạn làm từ đủ 15 năm và có trong danh mục nặng nhọc, độc hại, vì năm 2026 {who} làm nghề đó được nghỉ từ {spell(early)} mà không bị trừ lương hưu'
    return (f'Theo điểm b khoản 1 Điều 64 {LAW} và khoản 3 Điều 169 {LABOUR}, làm nghề nặng nhọc, độc hại, nguy hiểm từ đủ 15 năm thì được nghỉ hưu sớm tối đa 5 tuổi. '
            f'Như vậy, {verdict}. Nghề không có trong danh mục thì phải đủ {spell(full_years)}. Bạn xem chức danh nghề ghi trong sổ bảo hiểm xã hội.')


def _keep_paying(text: str) -> str | None:
    """Đã lớn tuổi, đóng 10 đến dưới 15 năm, hỏi có được đóng tiếp cho đủ không (Điều 98, khoản 1 Điều 7 Nghị định 159)."""
    age, paid = re.search(r'\b(5\d|6\d|7\d) tuổi', text), re.search(r'(?:đóng|tham gia)[^.?!\d]{0,40}(\d{1,2}) năm(?: (\d{1,2}) tháng)?', text, re.I)
    if not (age and paid and _has(r'đóng (?:tiếp|thêm|nốt|bù)', text) and _has(r'lương hưu|đủ 15 năm', text) and _has(r'có thể|được không|có được', text)) or _has(_OFF + r'|' + _DIED + r'|\brút\b|\bsinh năm\b', text):
        return None
    lack = 180 - 12 * int(paid[1]) - int(paid[2] or 0)
    if not 0 < lack <= 60:
        return None
    lacks = ' '.join(part for part in (f'{lack // 12} năm' if lack >= 12 else '', f'{lack % 12} tháng' if lack % 12 else '') if part)
    return (f'Theo Điều 98 {LAW}, đủ tuổi nghỉ hưu và đóng từ đủ 15 năm thì có lương hưu. Theo khoản 1 Điều 7 {VOLUNTARY}, đã đủ tuổi nghỉ hưu mà còn thiếu không quá 5 năm thì được đóng tự nguyện một lần cho đủ. '
            f'Như vậy, có, bạn còn thiếu {lacks}, đã nghỉ việc thì tiếp tục đóng bảo hiểm xã hội tự nguyện cho đủ 15 năm. Lúc đã đủ tuổi nghỉ hưu thì được đóng một lần cho phần còn thiếu và nhận lương hưu ngay.')


def _rows(text: str) -> str | None:
    fact, away = _said(text, _SAID), re.search(r'nghỉ (\d{1,2}) ngày', text)
    return fact.replace('nghỉ 3 ngày là được 3 ngày', f'nghỉ {away[1]} ngày là được {away[1]} ngày') if fact and away else fact


def _more_rows(text: str) -> str | None:
    fact = _said(text, _MORE)
    if not fact:
        return None
    if 'khoản 9 Điều 9' in fact and _has(r'cấm|vi phạm|bị (?:sao|phạt|gì)|có tội', text):
        return fact.replace('Như vậy, không, luật cấm mua bán', 'Như vậy, có, luật cấm mua bán')
    if 'Như vậy, không đúng, bạn nghỉ việc' in fact and not _has(_CAN + r'|đúng', text):
        return fact.replace('Như vậy, không đúng, bạn', 'Như vậy, bạn')
    if 'Như vậy, lương đóng bảo hiểm gồm' in fact and _has(r'phụ cấp', text) and _has(r'có (?:phải |được )?(?:tính|đóng)|được tính', text):
        return fact.replace('Như vậy, lương đóng bảo hiểm gồm mức lương theo công việc hoặc chức danh, phụ cấp lương, và khoản bổ sung ghi trong hợp đồng, trả thường xuyên, ổn định mỗi kỳ lương.',
                            'Như vậy, có, phụ cấp lương ghi trong hợp đồng, trả thường xuyên, ổn định mỗi kỳ lương thì tính vào lương đóng bảo hiểm.')
    return fact


EXACT_FIRST = (_commune_helper_out_of_work, _pregnant_not_seven_months, _hour_until_a_year, _child_card_until, _late_days, _hours_for_the_young, _leave_for_part_of_a_year, _job_that_may_retire_early,
               _keep_paying, _rows)
EXACT_RULES = (_probation_pay, _lump_for_extra_years, _sick_child_over_the_cap, _late_pay, _below_minimum, _sick_days_and_paying, _years_add_up, _pension_and_social_allowance, _found_out_late, _parent_with_a_sick_child, _more_rows)
