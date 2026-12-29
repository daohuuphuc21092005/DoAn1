"""Kiểm tra từng ý sau khi mô hình viết, trước khi hiển thị.

Mô hình phải chép nguyên văn câu nguồn rồi mới diễn đạt. Ở đây kiểm tra câu chép có thật trong đoạn được dẫn
và số liệu của ý trả lời có trong câu đó. Đây là điều kiện cần, không phải bằng chứng ý đó đúng: mô hình vẫn
có thể hiểu sai câu mình chép, nên người đọc được xem cả câu chép lẫn trang nguồn.
"""

import re
import unicodedata
from dataclasses import dataclass
from difflib import SequenceMatcher

from generation.prompt import ARROW
from retrieval.language import guess_language

_LINE = re.compile(rf'^-\s*\[S(\d+)\]\s*"(.+?)"\s*{ARROW}\s*(.+)$', re.DOTALL)
_WORD = re.compile(r"\w+")
# "Điêu" là lỗi OCR hay gặp của "Điều".
_ARTICLE_HEADING = re.compile(r"^\W*Đi[êề]u\s+(\d+)\s*[.:]", re.IGNORECASE | re.MULTILINE)
_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
# "trên 03 người", "không quá 12 (mười hai) tháng", "từ 5%".
_STRICT = "trên dưới hơn quá < >".split()
_AT_OR_PAST = "không quá|không dưới|tối đa|tối thiểu|ít nhất|nhiều nhất|từ|đến|sau|trước|trong|đủ|≤|≥"
_BOUND = re.compile(
    rf"(?:(?P<word>{_AT_OR_PAST}|{'|'.join(_STRICT)})\s*)?"
    r"(?<![\d/.,])(?P<number>\d+(?:[.,]\d+)*)(?![\d/])\s*(?:\([^()]*\)\s*)?(?P<unit>%|[^\W\d_]+)"
)
# Dòng của bảng đã ghép tên mục (generation/rows.py): "Công bố các bài báo: Thuộc danh mục Scopus Bài 500".
_NAMED_ROW = re.compile(r"(?P<name>[^:]+): .*\s\d+(?:[.,]\d+)*\W*")
_OPENERS = set("mot cac nhung moi viec khi neu dat duoc".split())
# Cấp của đề tài, hội đồng, cuộc thi; viết không dấu. "bo mon" đứng trước "bo".
_LEVEL = "quoc gia|nha nuoc|bo mon|bo|tinh|thanh pho|truong|khoa|co so|co quan"
_LEVELS = re.compile(rf"\bcap ((?:{_LEVEL})\b(?: (?:hoac |va )?(?:{_LEVEL})\b)*)")
_EACH = re.compile(r"\bmỗi\s+([^\W\d_]+)", re.IGNORECASE)
# Nguồn viết số bằng chữ, câu trả lời viết bằng chữ số. Không có "năm" và "không": hai chữ này phần lớn là
# năm tháng và phủ định, tính vào thì số 5 và số 0 bịa ra sẽ lọt.
_WORDS = {
    **dict(zip("một hai ba bốn sáu bảy tám chín mười".split(), "1 2 3 4 6 7 8 9 10".split(), strict=True)),
    **{word: str(n) for n, word in enumerate("one two three four five six seven eight nine ten".split(), 1)},
}
# Mô hình hay sửa lỗi chính tả, lỗi OCR khi chép, nên chấp nhận sai khác nhỏ rồi hiện đúng chữ trong tài liệu.
_MIN_COPIED = 0.8
_ELLIPSIS = re.compile(r"\.{3,}|…")
_MIN_PART = 4  # Số chữ ít nhất của mỗi phần; ngắn hơn thì ghép được câu không có thật từ chữ rải rác.
# Chỗ bắt đầu câu mới (ngay sau đó còn phải là chữ hoa) và chỗ bắt đầu một gạch đầu dòng hay một khoản.
_SENTENCE_END = re.compile(r"[.!?…][\"”’)\]]*\s+[\"“‘(]*")
_ITEM = re.compile(r"(?:^|\n)\s*[-+*•–]\s+|(?:^|(?<=[.;:,])\s*\n)\s*\S{1,3}[.)]\s+")
# Dòng ngắn không có dấu câu đứng trên một câu: tiêu đề mục.
_HEADING = re.compile(r"(?:^|\n)(?:\S+ ){0,4}\S*\w\n")
# Số ký tự hiện thêm ở mỗi phía của phần mô hình chép; câu dài hơn thì cắt bớt và đánh dấu "…".
_MAX_REST = 200


@dataclass(frozen=True)
class DraftClaim:
    source: int  # Số trong mã S1, S2...
    quote: str
    text: str


@dataclass(frozen=True)
class Quote:
    # Phần mô hình chép, dùng để kiểm tra số liệu.
    text: str
    # Phần đoạn nguồn đứng trước, để biết câu thuộc Điều nào.
    before: str
    # Trọn câu chứa phần đó, để người đọc xem.
    sentence: str = ""


def parse_claim(line: str) -> DraftClaim | None:
    match = _LINE.match(line.strip())
    return DraftClaim(int(match[1]), match[2].strip(), match[3].strip()) if match else None


def find_quote(quote: str, passage: str) -> Quote | None:
    """Phần của passage ứng với câu mô hình chép, lấy đúng chữ trong tài liệu. None: câu đó không có thật.

    Mô hình có khi lược bớt chữ ở giữa và ghi "..."; khi đó từng phần còn lại đều phải có thật và đủ dài.
    """
    parts = [part for part in _ELLIPSIS.split(quote) if _WORD.search(part)]
    if len(parts) > 1 and any(len(_WORD.findall(part)) < _MIN_PART for part in parts):
        return None
    found = [_find_part(part, unicodedata.normalize("NFC", passage)) for part in parts]
    if not found or None in found:
        return None
    sentences = dict.fromkeys(part.sentence for part in found)
    return Quote(" … ".join(part.text for part in found), found[0].before, " … ".join(sentences))


def _find_part(quote: str, passage: str) -> Quote | None:
    words = list(_WORD.finditer(passage))
    copied = [word.casefold() for word in _WORD.findall(unicodedata.normalize("NFC", quote))]
    matcher = SequenceMatcher(None, [word.group().casefold() for word in words], copied, autojunk=False)
    # Bắt đầu từ chỗ khớp dài nhất rồi chỉ xét quanh đó, để không ghép chữ rải rác khắp đoạn thành một câu.
    longest = matcher.find_longest_match(0, len(words), 0, len(copied))
    slack = max(2, len(copied) // 5)
    first = max(0, longest.a - longest.b - slack)
    last = min(len(words), longest.a - longest.b + len(copied) + slack)
    matcher.set_seq1([word.group().casefold() for word in words[first:last]])
    blocks = [block for block in matcher.get_matching_blocks() if block.size]
    if sum(block.size for block in blocks) < _MIN_COPIED * len(copied):
        return None
    start = words[first + blocks[0].a].start()
    end = words[first + blocks[-1].a + blocks[-1].size - 1].end()
    return Quote(" ".join(passage[start:end].split()), passage[:start], _sentence(passage, start, end))


def _sentence(passage: str, start: int, end: int) -> str:
    """Trọn câu hoặc gạch đầu dòng chứa passage[start:end].

    Mô hình hay bỏ điều kiện đứng trước ("Nhóm tác giả trên 03 người:") hoặc phần ràng buộc phía sau. Người
    đọc phải thấy cả câu mới biết ý trả lời có đúng trường hợp mình hỏi hay không.
    """
    openings = [
        match.end()
        for pattern in (_SENTENCE_END, _HEADING)
        for match in pattern.finditer(passage)
        if passage[match.end() : match.end() + 1].isupper()
    ]
    items = list(_ITEM.finditer(passage))
    first = max([0, *(p for p in openings if p <= start), *(m.end() for m in items if m.end() <= start)])
    last = min(
        [len(passage), *(p for p in openings if p >= end), *(m.start() for m in items if m.start() >= end)]
    )
    opened = first > 0 or passage[:1].isupper()
    closed = last < len(passage) or passage.rstrip()[-1:] in ".!?;:"
    spans = ((first, start), (start, end), (end, last))
    lead, copied, rest = (re.sub(r"\s+", " ", passage[a:b]) for a, b in spans)
    if len(lead) > _MAX_REST:
        lead, opened = lead[-_MAX_REST:].partition(" ")[2], False
    if len(rest) > _MAX_REST:
        rest, closed = rest[:_MAX_REST].rpartition(" ")[0], False
    return ("" if opened else "… ") + (lead + copied + rest).strip() + ("" if closed else " …")


def same_case(question: str, sentence: str) -> bool:
    """Câu nguồn nói về "trên 03 người" thì không trả lời được câu hỏi về nhóm có đúng 03 người, và ngược lại.

    Mô hình hay chép nhầm dòng ở chỗ này. Chỉ so khi câu hỏi và câu nguồn nêu cùng một số với cùng đơn vị.
    """
    asked, written = _bounds(question), _bounds(sentence)
    return all(asked[key] & written[key] for key in asked.keys() & written.keys())


def _bounds(text: str) -> dict[tuple[str, str], set[str]]:
    """(số, đơn vị) → "bằng" hoặc "lệch" (trên, dưới số đó). "Từ 3 trở lên", "không quá 3" gồm cả hai."""
    found: dict[tuple[str, str], set[str]] = {}
    for match in _BOUND.finditer(unicodedata.normalize("NFC", text).casefold()):
        word = " ".join((match["word"] or "").split())
        cases = {"lệch"} if word in _STRICT else {"bằng"} if not word else {"bằng", "lệch"}
        for number in _forms(match["number"]):
            found.setdefault((number, match["unit"]), set()).update(cases)
    return found


def units_supported(text: str, sentence: str) -> bool:
    """Bảng ghi đơn vị trước, số giờ sau: "Quyền 500" là mỗi quyển được 500 giờ.

    Ý viết "500 quyền" là đảo nghĩa. Ý viết "cho mỗi tín chỉ" là lấy nhầm dòng, vì câu nguồn không có chữ đó;
    nguồn tiếng Anh thì không so được.
    """
    claim, written = _tokens(text), f" {' '.join(_tokens(sentence))} "
    if guess_language(sentence) == "vi":
        for unit in _EACH.findall(unicodedata.normalize("NFC", text)):
            if f" {_tokens(unit)[0]} " not in written:
                return False
    for i, token in enumerate(claim):
        for length in (1, 2, 3) if token[0].isdigit() else ():  # "quyền", "đề tài"
            unit = " ".join(claim[i + 1 : i + 1 + length])
            if f" {unit} {token} " in written and f" {token} {unit} " not in written:
                return False
    return True


def same_section(question: str, text: str, sentence: str) -> bool:
    """Dòng thuộc mục "Công bố các bài báo" không trả lời được câu hỏi về phản biện, dù cùng nói về Scopus.

    Chỉ loại khi lệch cả hai chiều: việc nêu ở đầu ý không có trong dòng nguồn, còn tên mục của dòng đó thì
    không có trong ý lẫn trong câu hỏi.
    """
    row = _NAMED_ROW.fullmatch(sentence)
    if row is None or guess_language(sentence) != "vi":
        return True
    said, section = "".join(_tokens(f"{text} {question}")), _opening(row["name"])
    return section in said or _opening(text) in "".join(_tokens(sentence))


def same_level(question: str, sentence: str) -> bool:
    """Dòng "cấp Bộ" không trả lời được câu hỏi về cấp Nhà nước. Chỉ so khi cả hai cùng nêu cấp."""
    asked, written = _levels(question), _levels(sentence)
    return not asked or not written or bool(asked & written)


def _levels(text: str) -> set[str]:
    """Các cấp nêu ngay sau chữ "cấp", kể cả khi liệt kê: "cấp Nhà nước, Bộ, Tỉnh"."""
    lists = _LEVELS.findall(" ".join(_tokens(text)))
    found = {level for levels in lists for level in re.findall(rf"\b(?:{_LEVEL})\b", levels)}
    return {"nha nuoc" if level == "quoc gia" else level for level in found}


def _opening(text: str) -> str:
    """Hai chữ đầu có nghĩa, viết liền vì OCR hay làm dính chữ: "phanbien"."""
    return "".join([word for word in _tokens(text) if word not in _OPENERS][:2])


def _tokens(text: str) -> list[str]:
    """Chữ và số theo thứ tự, bỏ dấu vì OCR hay sai dấu, cùng một số thì viết giống nhau.

    Bỏ cả phần đọc số trong ngoặc: "12 (mười hai) tháng".
    """
    text = unicodedata.normalize("NFD", text.casefold().replace("đ", "d"))
    text = re.sub(r"\([^()\d]*\)", " ", "".join(c for c in text if not unicodedata.combining(c)))
    words = re.findall(rf"{_NUMBER.pattern}|[^\W\d_]+", text)
    return [max(_forms(word), key=len) if word[0].isdigit() else word for word in words]


def numbers_supported(text: str, quote: Quote, question: str, passage: str) -> bool:
    """Mọi con số trong ý phải có trong câu chép, hoặc người hỏi đã nêu và đoạn nguồn cũng có.

    Riêng số điều được lấy từ tiêu đề gần nhất phía trên câu chép.
    """
    text = unicodedata.normalize("NFC", text)
    if headings := _ARTICLE_HEADING.findall(quote.before):
        text = re.sub(rf"\bđiều {headings[-1]}\b", "", text, flags=re.IGNORECASE)
    known = _numbers(quote.text) | (_numbers(question) & _numbers(passage))
    ratios = {number for number in known if "/" in number}
    for ratio in _ratios(text):
        # "1/3" không được ghép từ "1/2" và "03 người". Câu chép không có tỷ số nào thì có thể là ngày 30/7.
        if ratios and ratio not in ratios:
            return False
    return all(_forms(number) & known for number in _NUMBER.findall(text))


def _numbers(text: str) -> set[str]:
    text = unicodedata.normalize("NFC", text)
    found = {form for number in _NUMBER.findall(text) for form in _forms(number)}
    found |= {_WORDS[word] for word in re.findall(r"[^\W\d_]+", text.casefold()) if word in _WORDS}
    return found | _ratios(text)


def _ratios(text: str) -> set[str]:
    return {f"{int(top)}/{int(bottom)}" for top, bottom in re.findall(r"(\d+)\s*/\s*(\d+)", text)}


def _forms(number: str) -> set[str]:
    """Các cách hiểu một số: 1.000 là một nghìn hoặc 1,0. Tiếng Việt và tiếng Anh dùng dấu ngược nhau."""
    forms = set()
    if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", number):
        forms.add(re.sub(r"[.,]", "", number))
    if re.fullmatch(r"\d+[.,]\d+", number):
        whole, fraction = re.split(r"[.,]", number)
        fraction = fraction.rstrip("0")
        forms.add(f"{int(whole)}.{fraction}" if fraction else str(int(whole)))
    if number.isdigit():
        forms.add(str(int(number)))
    return forms or {number}
