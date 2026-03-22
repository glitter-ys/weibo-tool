from config import CLASSIFICATION_RULES


def classify_content(text):
    """
    根据关键词对微博内容进行分类。
    按优先级顺序匹配，第一个命中的类型即为结果。
    无匹配时返回 "其他"。
    """
    if not text:
        return "其他"
    for rule in CLASSIFICATION_RULES:
        for keyword in rule["keywords"]:
            if keyword in text:
                return rule["type"]
    return "其他"
