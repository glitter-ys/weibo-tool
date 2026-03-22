import re
import locale
import logging
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


def parse_weibo_time(time_str):
    """解析微博的各种时间格式，返回 datetime 对象"""
    now = datetime.now()

    if not time_str:
        return now

    time_str = time_str.strip()

    # "刚刚"
    if "刚刚" in time_str:
        return now

    # "X分钟前"
    m = re.match(r"(\d+)分钟前", time_str)
    if m:
        return now - timedelta(minutes=int(m.group(1)))

    # "X小时前"
    m = re.match(r"(\d+)小时前", time_str)
    if m:
        return now - timedelta(hours=int(m.group(1)))

    # "昨天 HH:MM"
    m = re.match(r"昨天\s*(\d{1,2}):(\d{2})", time_str)
    if m:
        yesterday = now - timedelta(days=1)
        return yesterday.replace(
            hour=int(m.group(1)), minute=int(m.group(2)), second=0, microsecond=0
        )

    # 标准格式 "Sun Jan 05 14:30:00 +0800 2025"
    # 强制使用英文locale解析，避免中文系统解析失败
    # 方法1: 手动解析（最可靠）
    m = re.match(
        r"[A-Za-z]+\s+([A-Za-z]+)\s+(\d{1,2})\s+(\d{2}):(\d{2}):(\d{2})\s+\+\d{4}\s+(\d{4})",
        time_str,
    )
    if m:
        month_map = {
            "Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "Jun": 6,
            "Jul": 7, "Aug": 8, "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12,
        }
        month_str = m.group(1)
        month = month_map.get(month_str)
        if month:
            try:
                return datetime(
                    int(m.group(6)), month, int(m.group(2)),
                    int(m.group(3)), int(m.group(4)), int(m.group(5)),
                )
            except ValueError:
                pass

    # "MM-DD HH:MM" 格式（今年带时分）
    m = re.match(r"(\d{1,2})-(\d{1,2})\s+(\d{1,2}):(\d{2})", time_str)
    if m:
        try:
            return datetime(
                now.year, int(m.group(1)), int(m.group(2)),
                int(m.group(3)), int(m.group(4)),
            )
        except ValueError:
            pass

    # "MM-DD" 格式（当年）
    m = re.match(r"^(\d{1,2})-(\d{1,2})$", time_str)
    if m:
        month, day = int(m.group(1)), int(m.group(2))
        try:
            return now.replace(month=month, day=day, hour=0, minute=0, second=0, microsecond=0)
        except ValueError:
            pass

    # "YYYY-MM-DD" 格式
    m = re.match(r"(\d{4})-(\d{1,2})-(\d{1,2})", time_str)
    if m:
        try:
            return datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            pass

    logger.warning(f"[时间解析失败] 无法识别的格式: '{time_str}'，使用当前时间")
    return now


def strip_html(html_text):
    """去除HTML标签，保留纯文本"""
    if not html_text:
        return ""
    text = re.sub(r"<br\s*/?>", "\n", html_text)
    text = re.sub(r"<[^>]+>", "", text)
    text = text.replace("&nbsp;", " ").replace("&amp;", "&")
    text = text.replace("&lt;", "<").replace("&gt;", ">")
    text = text.replace("&quot;", '"')
    return text.strip()


def extract_topics(text):
    """提取话题标签 #话题名#"""
    if not text:
        return []
    return re.findall(r"#(.+?)#", text)


def extract_mentions(text):
    """提取@用户"""
    if not text:
        return []
    return re.findall(r"@([\w\u4e00-\u9fff\-]+)", text)


def parse_post(mblog, account_info):
    """
    将微博API的mblog对象解析为结构化数据
    """
    # 原始HTML文本
    raw_text = mblog.get("text", "")
    # 纯文本内容
    content = strip_html(raw_text)

    # 发布时间
    created_at = mblog.get("created_at", "")
    publish_time = parse_weibo_time(created_at)
    logger.info(f"  [解析微博] 原始时间='{created_at}' -> 解析={publish_time}, 内容={content[:40]}...")

    # 转发检测
    retweeted = mblog.get("retweeted_status")
    is_repost = retweeted is not None
    repost_source = ""
    if is_repost and retweeted:
        repost_user = retweeted.get("user")
        if repost_user:
            repost_source = repost_user.get("screen_name", "")
        # 拼接转发内容
        retweet_text = strip_html(retweeted.get("text", ""))
        if retweet_text:
            content = f"{content} //@{repost_source}: {retweet_text}"

    # 话题
    topics = extract_topics(raw_text)
    if is_repost and retweeted:
        topics.extend(extract_topics(retweeted.get("text", "")))
    topics = list(dict.fromkeys(topics))  # 去重保序

    # @提及
    mentions = extract_mentions(raw_text)
    if is_repost and retweeted:
        mentions.extend(extract_mentions(retweeted.get("text", "")))
    mentions = list(dict.fromkeys(mentions))

    # 互动数据
    like_count = mblog.get("attitudes_count", 0) or 0
    comment_count = mblog.get("comments_count", 0) or 0
    repost_count = mblog.get("reposts_count", 0) or 0

    return {
        "region": account_info.get("region", ""),
        "account_name": mblog.get("user", {}).get("screen_name", account_info.get("name", "")),
        "account_type": account_info.get("type", ""),
        "publish_time": publish_time.strftime("%Y-%m-%d %H:%M:%S"),
        "publish_time_dt": publish_time,  # 用于时间比较，不导出
        "content": content,
        "is_original": not is_repost,
        "is_repost": is_repost,
        "repost_source": repost_source,
        "has_topic": len(topics) > 0,
        "topic_names": "、".join(topics),
        "has_mention": len(mentions) > 0,
        "mention_targets": "、".join(mentions),
        "like_count": like_count,
        "comment_count": comment_count,
        "repost_count": repost_count,
        "content_type": "",  # 由分类器填充
        "is_long_text": mblog.get("isLongText", False),
        "post_id": mblog.get("id", ""),
    }
