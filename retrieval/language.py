"""Phỏng đoán tiếng Việt hay tiếng Anh theo tỷ lệ chữ có dấu. Dùng chung cho tài liệu và câu hỏi."""

import re
import unicodedata

_VIETNAMESE = re.compile(
    r"[àáảãạăằắẳẵặâầấẩẫậđèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵ]", re.IGNORECASE
)
# Đo trên 1.005 tài liệu của kho thử: bài tiếng Anh cao nhất 0,037, bài tiếng Việt thấp nhất 0,176.
# Câu hỏi tiếng Việt lẫn nhiều thuật ngữ tiếng Anh vẫn trên mức này; câu tiếng Anh nhắc tên người Việt
# thì dưới.
_MIN_SHARE = 0.08


def guess_language(text: str) -> str:
    text = unicodedata.normalize("NFC", text)
    letters = sum(c.isalpha() for c in text)
    return "vi" if letters and len(_VIETNAMESE.findall(text)) / letters > _MIN_SHARE else "en"
