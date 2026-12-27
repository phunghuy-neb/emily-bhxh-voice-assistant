"""Expand everyday insurance terms and classify questions without an LLM."""
import re

from intents import DOMAIN
from persona import normalized
from question_text import is_follow_up, is_personal_case

# Câu ngắn không nêu chủ đề bảo hiểm nào ("cụ thể là bao nhiêu năm") chỉ hiểu được nhờ câu trước.
ELLIPTICAL_MAX_WORDS = 8
# Câu nhiều ý (từ 2 dấu hỏi, hoặc kể chuyện dài) cần viết lại thành nhiều truy vấn.
MULTI_PART_WORDS = 35

GLOSSARY = {
    'rút bảo hiểm': 'hưởng bảo hiểm xã hội một lần',
    'rút bhxh': 'hưởng bảo hiểm xã hội một lần',
    'rút 1 lần': 'hưởng bảo hiểm xã hội một lần',
    'rút một lần': 'hưởng bảo hiểm xã hội một lần',
    'rút sổ': 'hưởng bảo hiểm xã hội một lần',
    'nghỉ đẻ': 'chế độ thai sản',
    'nghỉ sinh': 'chế độ thai sản khi sinh con',
    'đi đẻ': 'chế độ thai sản',
    'công ty': 'người sử dụng lao động',
    'doanh nghiệp': 'người sử dụng lao động',
    'sếp': 'người sử dụng lao động',
    'nhân viên': 'người lao động',
    'làm thêm hai nơi': 'giao kết hợp đồng lao động với nhiều người sử dụng lao động',
    'làm hai nơi': 'giao kết hợp đồng lao động với nhiều người sử dụng lao động',
    'làm việc hai nơi': 'giao kết hợp đồng lao động với nhiều người sử dụng lao động',
    'làm ở hai nơi': 'giao kết hợp đồng lao động với nhiều người sử dụng lao động',
    'làm việc ở hai nơi': 'giao kết hợp đồng lao động với nhiều người sử dụng lao động',
    # Cụm từ nguyên văn QĐ 366/QĐ-BHXH Điều 4 (Mẫu TK3-TS).
    'chuyển địa bàn': 'tờ khai đơn vị đăng ký, điều chỉnh thông tin tham gia bảo hiểm xã hội',
    'đổi địa chỉ': 'tờ khai đơn vị đăng ký, điều chỉnh thông tin tham gia bảo hiểm xã hội',
    'nghỉ không lương': 'nghỉ việc không hưởng tiền lương',
    'bị đuổi việc': 'chấm dứt hợp đồng lao động',
    'mất việc': 'trợ cấp thất nghiệp',
    'thất nghiệp': 'bảo hiểm thất nghiệp',
    # Lãnh/ăn/nhận thất nghiệp = mức và thời gian hưởng trợ cấp (Điều 39 Luật 74/2025), không phải mức đóng.
    'lãnh thất nghiệp': 'hưởng trợ cấp thất nghiệp',
    'ăn thất nghiệp': 'hưởng trợ cấp thất nghiệp',
    'nhận thất nghiệp': 'hưởng trợ cấp thất nghiệp',
    'lấy thất nghiệp': 'hưởng trợ cấp thất nghiệp',
    'hưởng thất nghiệp': 'hưởng trợ cấp thất nghiệp',
    'về hưu': 'hưởng lương hưu',
    # Hỏi "đóng bao lâu thì được lương hưu" = điều kiện hưởng (Điều 64 Luật 41/2024).
    'được hưởng lương hưu': 'điều kiện hưởng lương hưu',
    'được nhận lương hưu': 'điều kiện hưởng lương hưu',
    'được lương hưu': 'điều kiện hưởng lương hưu',
    'nghỉ hưu sớm': 'nghỉ hưu ở tuổi thấp hơn',
    'bị ốm': 'chế độ ốm đau',
    'con ốm': 'chế độ ốm đau khi con ốm',
    'tai nạn khi đi làm': 'tai nạn lao động trên tuyến đường đi và về',
    'người chết': 'chế độ tử tuất',
    'tiền ma chay': 'trợ cấp mai táng',
    'tiền mai táng': 'trợ cấp mai táng',
    'thẻ bảo hiểm': 'thẻ bảo hiểm y tế',
    'khám trái tuyến': 'khám bệnh chữa bệnh không đúng cơ sở đăng ký ban đầu',
    'chuyển viện': 'chuyển cơ sở khám bệnh chữa bệnh',
    'sổ bảo hiểm': 'sổ bảo hiểm xã hội',
    'hai sổ': 'gộp sổ bảo hiểm xã hội',
    'chốt sổ': 'xác nhận thời gian đóng bảo hiểm xã hội',
    # Công ty không chốt sổ: khoản 3 Điều 48 Bộ luật Lao động (trách nhiệm khi chấm dứt hợp đồng).
    'chưa chốt sổ': 'người sử dụng lao động hoàn thành thủ tục xác nhận thời gian đóng bảo hiểm xã hội khi chấm dứt hợp đồng lao động',
    'không chốt sổ': 'người sử dụng lao động hoàn thành thủ tục xác nhận thời gian đóng bảo hiểm xã hội khi chấm dứt hợp đồng lao động',
    'tiền thai sản': 'trợ cấp thai sản, mức hưởng chế độ thai sản',
    'dưới 6 tuổi': 'trẻ em dưới 6 tuổi, nhóm do ngân sách nhà nước đóng bảo hiểm y tế',
    'báo ở đâu': 'khiếu nại, tố cáo về bảo hiểm xã hội',
    'kiện ở đâu': 'khiếu nại, tố cáo về bảo hiểm xã hội',
    'khiếu nại ở đâu': 'khiếu nại, tố cáo về bảo hiểm xã hội',
    'phản ánh ở đâu': 'khiếu nại, tố cáo về bảo hiểm xã hội',
    'lương tối thiểu': 'lương tối thiểu vùng',
    # Người dân hay gọi lương hợp đồng là "lương cơ bản"; cũng có người hiểu là lương cơ sở.
    'lương cơ bản': 'tiền lương làm căn cứ đóng bảo hiểm xã hội',
    'thử việc': 'hợp đồng thử việc',
    'bìa xanh': 'sổ bảo hiểm xã hội',
    'tờ rời': 'tờ rời sổ bảo hiểm xã hội',
    'cắt bảo hiểm': 'báo giảm',
    'lãnh': 'nhận',
}
# Câu đời thường không có chữ nào giống tên điều luật cần tìm (vòng 1 hỏi rộng 23/12: 47/384 câu tìm trượt).
# Vế phải là tên điều hoặc cụm nguyên văn trong kho, gắn vào cuối câu tìm.
_JOIN = r'(?:đóng|tham gia|mua)\b[^?]{0,25}(?:bảo hiểm(?! y tế| thất nghiệp| tự nguyện| tai nạn| nhân thọ| xe)|bhxh)'
HINTS = tuple((re.compile(asked, re.I | re.S), term) for asked, term in (
    (rf'^(?!.*(?:thưởng|lương tháng 13|phụ cấp|\bnợ\b|chậm|trốn|bao nhiêu|mức|\brút\b)).*(?:hợp đồng|cộng tác viên|khoán|sinh viên|mùa vụ|thời vụ|bộ đội|công an|quân|hợp tác xã|giám đốc|chủ hộ|kinh doanh|bán thời gian|làm thêm|shipper|tài xế|giúp việc|thử việc|việc mới|người nước ngoài|học việc|cán bộ|viên chức|làm công)[^?]*{_JOIN}',
     'đối tượng tham gia bảo hiểm xã hội bắt buộc'),
    (r'thưởng|lương tháng 13|phụ cấp|trợ cấp (?:nuôi con|xăng|đi lại|nhà ở|ăn|điện thoại|thâm niên)|tiền (?:ăn|xăng|điện thoại|nhà ở|chuyên cần|trang phục)|hoa hồng|doanh số|năng suất|tăng ca|làm thêm giờ',
     'tiền lương làm căn cứ đóng bảo hiểm xã hội bắt buộc, mức lương, phụ cấp lương và các khoản bổ sung khác'),
    (r'(?:công ty|sếp|chủ|doanh nghiệp|đơn vị|ai)\b[^?]{0,30}(?:chi|đóng|trả|gánh|chịu)[^?]{0,40}(?:bao nhiêu|mấy phần|phần trăm|cho)[^?]{0,30}bảo hiểm|(?:nghĩa vụ|binh sĩ|hạ sĩ)[^?]{0,40}ai đóng|ai đóng bảo hiểm',
     'mức đóng, phương thức và thời hạn đóng bảo hiểm xã hội bắt buộc của người sử dụng lao động'),
    (r'(?:báo tăng|đăng ký|làm|cấp)[^?]{0,30}(?:lao động mới|người mới|sổ (?:mới|lần đầu)|nhân viên mới)|báo tăng|(?:bao lâu|mấy ngày)[^?]{0,20}(?:có|được cấp) sổ',
     'đăng ký tham gia bảo hiểm xã hội và cấp sổ bảo hiểm xã hội'),
    (r'(?:\bsai\b|nhầm|\bđổi\b|thay đổi|chỉnh|\bsửa\b|không khớp|lệch)[^?]{0,40}(?:ngày sinh|năm sinh|họ tên|\btên\b|căn cước|cccd|cmnd|chứng minh|giới tính|thông tin|quê quán|\bsổ\b)|(?:ngày sinh|họ tên|căn cước|cccd)[^?]{0,30}(?:\bsai\b|nhầm|không khớp)',
     'điều chỉnh thông tin đăng ký kê khai tham gia bảo hiểm xã hội'),
    (r'(?:hai|2|nhiều|ba|3) (?:quyển |cuốn |mã )?(?:sổ|số sổ)|\bgộp\b[^?]{0,20}sổ', 'gộp sổ bảo hiểm xã hội, sổ bảo hiểm xã hội được cấp cho từng người lao động'),
    (r'(?:xem|tra|kiểm tra|biết|theo dõi)[^?]{0,45}(?:quá trình|thông tin|đóng (?:được|đủ|bảo hiểm)|có đóng)|niêm yết|công khai',
     'được cung cấp thông tin về việc đóng bảo hiểm xã hội, quyền của người tham gia và thụ hưởng chế độ bảo hiểm xã hội'),
    (r'qua mạng|online|trực tuyến|trên mạng|dịch vụ công|điện tử|\bvssid\b', 'giao dịch điện tử trong lĩnh vực bảo hiểm xã hội'),
    (r'(?:\bnợ\b|chậm (?:đóng|nộp)|(?:không|chưa) (?:chịu )?(?:đóng|nộp))[^?]*(?:\bphạt\b|\blãi\b|xử lý|hậu quả|bị (?:gì|sao))', 'biện pháp xử lý hành vi chậm đóng, trốn đóng bảo hiểm xã hội bắt buộc, nộp số tiền bằng 0,03%/ngày'),
    (r'(?:chậm đóng|trốn đóng)', 'chậm đóng, trốn đóng bảo hiểm xã hội bắt buộc, bảo hiểm thất nghiệp'),
    (r'khiếu nại|(?<!điều )\bkiện\b|tố cáo|tố giác|kêu ai|không đồng ý với (?:quyết định|kết quả)', 'quyền khiếu nại về bảo hiểm xã hội, giải quyết khiếu nại đối với quyết định, hành vi về bảo hiểm xã hội'),
    (r'\bhiến\b', 'hiến mô, bộ phận cơ thể người, đối tượng, điều kiện hưởng chế độ ốm đau'),
    (r'tự nguyện[^?]*(?:\bốm\b|thất nghiệp|tai nạn)|(?:\bốm\b|thất nghiệp|tai nạn)[^?]*tự nguyện', 'loại hình, các chế độ bảo hiểm xã hội; bảo hiểm xã hội tự nguyện có các chế độ sau đây'),
    (r'(?:nằm viện|\bốm\b|sốt|nghỉ bệnh)[^?]*(?:tiền|bao nhiêu)', 'trợ cấp ốm đau, mức hưởng trợ cấp ốm đau bằng 75% tiền lương làm căn cứ đóng'),
    (r'đóng[^?]{0,25}\b3\d năm[^?]*(?:một lần|1 lần|thêm)|thừa năm|dư năm', 'trợ cấp một lần khi nghỉ hưu'),
    (r'(?:nhờ|người khác|con|cháu)[^?]{0,30}(?:lĩnh|lãnh|nhận|lấy)[^?]{0,20}(?:lương hưu|\bhộ\b|\bgiùm\b|\bgiúp\b)|\bủy quyền\b', 'hình thức chi trả lương hưu và chế độ bảo hiểm xã hội, ủy quyền cho người khác nhận'),
    (r'(?:\bcon\b|cháu)[^?]{0,20}(?:nhỏ|\d+ tuổi)[^?]*(?:mỗi tháng|hằng tháng|hàng tháng)|(?:\bmất\b|\bchết\b)[^?]*(?:con nhỏ|\bcon\b[^?]{0,15}tuổi)', 'các trường hợp hưởng trợ cấp tuất hằng tháng, mức trợ cấp tuất hằng tháng'),
    (r'(?:trợ cấp (?:tuất|xã hội)|khuyết tật|người có công|trợ cấp hằng tháng)[^?]*(?:hưu trí xã hội|người già|người cao tuổi)', 'đối tượng và điều kiện hưởng trợ cấp hưu trí xã hội, được hưởng chế độ trợ cấp cao hơn'),
    (r'(?:đang hưởng|đang nhận|đang lãnh|hưởng)[^?]{0,15}thất nghiệp[^?]*(?:\bsinh\b|\bcó thai\b|thai sản|\bcắt\b|việc mới|đi làm|nghĩa vụ|học|xuất cảnh|nước ngoài)', 'tạm dừng, tiếp tục, chấm dứt hưởng và hủy hưởng trợ cấp thất nghiệp'),
    (r'thất nghiệp[^?]*(?:thẻ|bảo hiểm y tế|bhyt|khám)|(?:thẻ|bảo hiểm y tế|bhyt)[^?]*thất nghiệp', 'người đang hưởng trợ cấp thất nghiệp được hưởng chế độ bảo hiểm y tế, đối tượng tham gia bảo hiểm y tế'),
    (r'học nghề|đào tạo nghề|học lái xe|nâng cao tay nghề', 'mức hỗ trợ đào tạo, nâng cao trình độ kỹ năng nghề'),
    (r'(?:hết hạn|hết hợp đồng|không (?:ký|gia hạn)|sa thải|kỷ luật|tự ý|bỏ việc|đuổi việc|nghỉ ngang)[^?]*thất nghiệp', 'điều kiện hưởng trợ cấp thất nghiệp, chấm dứt hợp đồng lao động'),
    (r'(?:viện phí|nằm viện|khám|chữa|mổ|thẻ)[^?]*(?:phải trả|trả bao nhiêu|bao nhiêu phần trăm|được trả|chi trả|bảo hiểm (?:y tế )?trả)|hộ (?:cận )?nghèo[^?]*(?:bảo hiểm y tế|viện|khám)', 'mức hưởng bảo hiểm y tế của người tham gia bảo hiểm y tế'),
    (r'(?:kính (?:cận|mắt|thuốc)|răng|thẩm mỹ|nước ngoài|\bivf\b|ống nghiệm|phá thai|nâng mũi|máy trợ thính|chân giả|tay giả|cai (?:nghiện|rượu)|xét nghiệm|khám sức khỏe|giám định)[^?]*(?:bảo hiểm|bhyt)', 'các trường hợp không được hưởng bảo hiểm y tế'),
    (r'(?:ung thư|chạy thận|hiểm nghèo|bệnh hiếm|suy thận|đột quỵ|\btim\b)[^?]*(?:bảo hiểm|chuyển viện|chuyển tuyến|giấy chuyển|tuyến trên|bhyt)', 'một số bệnh hiếm, bệnh hiểm nghèo, bệnh cần phẫu thuật hoặc sử dụng kỹ thuật cao; phạm vi được hưởng của người tham gia bảo hiểm y tế'),
    (r'(?:bảo hiểm y tế|bhyt)[^?]*(?:trốn|chậm|\bnợ\b|hoàn trả)|(?:trốn|chậm|\bnợ\b)[^?]*(?:bảo hiểm y tế|bhyt)', 'hoàn trả chi phí cho người bệnh trong trường hợp chậm đóng, trốn đóng bảo hiểm y tế'),
    (r'tai nạn[^?]*(?:lần (?:hai|2|thứ hai)|(?:hai|2) lần|tái phát|nặng (?:hơn|thêm)|giám định)', 'giám định mức suy giảm khả năng lao động, tổng hợp mức suy giảm khả năng lao động khi bị tai nạn lao động nhiều lần'),
    (r'tai nạn[^?]*(?:công ty|chủ|sếp)[^?]*(?:trả|chịu|trách nhiệm|bồi thường|trợ cấp)|(?:công ty|chủ|sếp)[^?]*tai nạn', 'trách nhiệm của người sử dụng lao động đối với người lao động bị tai nạn lao động, bệnh nghề nghiệp'),
    (r'hồ sơ[^?]*(?:tai nạn|bệnh nghề nghiệp)', 'hồ sơ hưởng chế độ tai nạn lao động'),
    (r'(?:công ty|chủ|sếp|doanh nghiệp)[^?]*(?:\bnợ\b|chậm đóng|trốn đóng|không đóng)[^?]*(?:làm gì|làm sao|thế nào|kêu ai)', 'quyền của người tham gia bảo hiểm xã hội, khiếu nại, tố cáo và khởi kiện'),
    (r'(?:thẻ|bảo hiểm y tế|bhyt)[^?]*(?:miễn phí|không mất tiền|nhà nước (?:cho|cấp|đóng))', 'đối tượng tham gia bảo hiểm y tế, nhóm do ngân sách nhà nước đóng'),
    (r'(?:hưu trí bổ sung|hưu trí cá nhân)[^?]*(?:rút|lấy|nhận|khi nào|bao giờ)|(?:rút|lấy|nhận|khi nào|bao giờ)[^?]*(?:hưu trí bổ sung|hưu trí cá nhân)', 'chi trả cho người lao động tham gia bảo hiểm hưu trí bổ sung'),
    (r'(?:đang|đã) (?:hưởng|nhận|lĩnh|có) lương hưu[^?]*(?:đóng|tham gia)', 'người đang hưởng lương hưu không thuộc đối tượng tham gia bảo hiểm xã hội'),
    (r'(?:phòng khám|bác sĩ) tư|giấy (?:khám|nghỉ (?:ốm|bệnh)|của (?:bệnh viện|phòng khám))[^?]*(?:\bốm\b|tiền|hưởng)',
     'hồ sơ đề nghị hưởng trợ cấp ốm đau, giấy chứng nhận nghỉ việc hưởng bảo hiểm xã hội'),
    # Vòng 6 (23/12): 13/130 câu tìm trượt điều luật.
    (r'(?:công chức|viên chức|cán bộ|giám đốc|hợp đồng \d|khuyết tật|người nước ngoài|giúp việc|thử việc)[^?]*thất nghiệp', 'đối tượng tham gia bảo hiểm thất nghiệp, điều kiện hưởng trợ cấp thất nghiệp'),
    (r'(?:\bmổ\b|phẫu thuật|tiền ăn|tiền giường|tiền thuốc|truyền dịch|vật lý trị liệu|châm cứu|phục hồi chức năng|chụp|siêu âm|nội soi)[^?]*(?:bảo hiểm y tế|bhyt)|(?:bảo hiểm y tế|bhyt)[^?]*(?:\bmổ\b|phẫu thuật|tiền ăn|tiền giường|vật lý trị liệu|châm cứu|chụp|siêu âm|nội soi)',
     'phạm vi được hưởng của người tham gia bảo hiểm y tế, các trường hợp không được hưởng bảo hiểm y tế'),
    (r'(?:nghĩa vụ|bộ đội|đi lính|xuất ngũ)[^?]*(?:nhận lại|quay lại|trở lại|giữ (?:chỗ|việc)|còn việc)', 'nhận lại người lao động hết thời hạn tạm hoãn thực hiện hợp đồng lao động'),
    (r'(?:phá sản|giải thể|sa thải|đuổi việc|kỷ luật|nghỉ việc|nghỉ ngang)[^?]*(?:(?:đã |số năm )đóng[^?]*\bmất\b|\bmất\b[^?]*(?:đã đóng|bảo hiểm|số năm))', 'bảo lưu thời gian đóng bảo hiểm xã hội'),
    (r'(?:chuyển|đổi|dọn|dời)[^?]*(?:lương hưu|tiền hưu)|(?:lương hưu|tiền hưu)[^?]*(?:chuyển|đổi|dọn|dời)', 'thay đổi hình thức nhận, thay đổi nơi nhận lương hưu, trợ cấp bảo hiểm xã hội hằng tháng'),
    (r'(?:sang|qua|ra)[^?]{0,20}(?:mỹ|úc|canada|nhật|hàn|đức|pháp|nước ngoài)[^?]*(?:bảo hiểm|bhxh|\brút\b)|định cư', 'bảo hiểm xã hội một lần, ra nước ngoài để định cư'),
    (r'(?:chưa|không)[^?]{0,12}(?:có|thấy|nhận|trả)[^?]{0,10}tiền[^?]*(?:thai sản|sinh)|(?:thai sản|\bsinh\b)[^?]*(?:chưa|không)[^?]{0,12}(?:có|thấy|nhận|trả)[^?]{0,6}tiền', 'giải quyết hưởng chế độ thai sản, thời hạn giải quyết'),
    (r'bảo hiểm y tế[^?]*(?:khỏi|không cần|có cần|bắt buộc)[^?]*|(?:khỏi|không cần|có cần)[^?]*bảo hiểm y tế', 'đối tượng tham gia bảo hiểm y tế, nguyên tắc bảo hiểm y tế'),
    (r'(?:đóng|nộp|thu)[^?]{0,15}(?:thừa|\bdư\b|trùng|lố)[^?]*(?:tiền|tháng|bảo hiểm)|(?:thừa|\bdư\b|trùng)[^?]{0,15}(?:tiền|tháng) (?:đóng|bảo hiểm)', 'hoàn trả tiền đóng thừa, đóng trùng bảo hiểm xã hội, danh sách hoàn trả tiền thu'),
))
# Câu hỏi về con số thì đợi bộ giải; còn lại vừa đợi vừa tra luật, viết sẵn lời đáp.
ASKS_FIGURE = re.compile(r'\d|\b(?:bao nhiêu|mấy|nhiêu|tính|tổng|cộng)\b', re.I)
MONEY = re.compile(r'\d[\d.,]*\s*(?:triệu|nghìn|ngàn|đồng)\b', re.I)
SITUATION = re.compile(r'\b(công ty|doanh nghiệp|đơn vị|tôi|mình|em|chồng tôi|vợ tôi)\b.*\b(có phải|có được|phải làm gì|làm thủ tục gì|thì sao|như thế nào|thế nào)\b', re.I)
_TERMS = re.compile(r'(?<!\w)(?:' + '|'.join(
    re.escape(key) for key in sorted(GLOSSARY, key=len, reverse=True)
) + r')(?!\w)', re.I)


def glossary_suffix(text: str) -> str:
    """' (thuật ngữ luật; ...)' cho các từ đời thường trong câu, '' nếu không có."""
    terms = list(dict.fromkeys(GLOSSARY[match.group().lower()]
                              for match in _TERMS.finditer(text)) | dict.fromkeys(term for asked, term in HINTS if asked.search(text)))
    return ' (' + '; '.join(terms) + ')' if terms else ''


def expand_terms(text: str) -> str:
    return text + glossary_suffix(text)


def names_topic(text: str) -> bool:
    """Câu có nêu chủ đề bảo hiểm (thai sản, lương hưu, thất nghiệp...)."""
    words = normalized(text)
    return any(key in words for key in DOMAIN)


def is_elliptical(text: str) -> bool:
    words = normalized(text)
    return len(words.split()) <= ELLIPTICAL_MAX_WORDS and not names_topic(text)


def classify(text: str, has_history: bool) -> str:
    if has_history and (is_follow_up(text) or is_elliptical(text)):
        return 'follow_up'
    # Suy luận = áp quy định vào hoàn cảnh riêng, hoặc phải tính tiền. Năm/số năm/số hiệu văn bản trong câu
    # tra cứu thì không (B6: 20/45 câu tra cứu bị xếp suy luận, chậm gấp 2–3 lần mà không đúng hơn).
    if text.count('?') >= 2 or len(text.split()) > MULTI_PART_WORDS:
        return 'reasoning'
    if is_personal_case(text) or SITUATION.search(text) or MONEY.search(text):
        return 'reasoning'
    return 'lookup'
