import time
import random
import logging
import requests
from urllib.parse import quote

from config import (
    WEIBO_SEARCH_URL,
    WEIBO_LONG_TEXT_URL,
    DEFAULT_HEADERS,
    MIN_REQUEST_DELAY,
    MAX_REQUEST_DELAY,
    RATE_LIMIT_RETRY_DELAY,
    MAX_RETRIES,
)
from scraper.parser import parse_weibo_time

logger = logging.getLogger(__name__)


class WeiboAPI:
    """微博移动端API客户端"""

    def __init__(self, cookie_str):
        self.session = requests.Session()
        self.session.headers.update(DEFAULT_HEADERS)
        # 将Cookie直接作为header传递，避免解析问题
        if cookie_str:
            self.session.headers["Cookie"] = cookie_str
        # 绕过本地代理，直连微博
        self.session.trust_env = False

    def _request(self, url, params=None):
        """带限速和重试的请求方法"""
        for attempt in range(MAX_RETRIES):
            time.sleep(random.uniform(MIN_REQUEST_DELAY, MAX_REQUEST_DELAY))
            try:
                resp = self.session.get(url, params=params, timeout=30)
                logger.info(f"[请求] {resp.url} -> 状态码: {resp.status_code}")

                if resp.status_code == 200:
                    try:
                        data = resp.json()
                    except Exception:
                        logger.error(f"[错误] 响应不是JSON: {resp.text[:200]}")
                        return None

                    ok_val = data.get("ok")
                    logger.info(f"[响应] ok={ok_val}, 数据keys: {list(data.keys())}")

                    if ok_val == 1:
                        return data.get("data")

                    # 有些接口ok值不是1但仍有数据
                    if "data" in data and data["data"]:
                        logger.info("[响应] ok!=1 但有data字段，尝试使用")
                        return data["data"]

                    logger.warning(f"[警告] ok={ok_val}, msg={data.get('msg', '')}")
                    return None

                if resp.status_code in (418, 403, 429):
                    wait = RATE_LIMIT_RETRY_DELAY * (attempt + 1)
                    logger.warning(f"[限流] 状态码 {resp.status_code}，等待 {wait}s")
                    time.sleep(wait)
                    continue

                logger.error(f"[错误] 状态码 {resp.status_code}: {resp.text[:200]}")
                resp.raise_for_status()

            except requests.exceptions.RequestException as e:
                logger.error(f"[异常] 请求失败 (第{attempt+1}次): {e}")
                if attempt == MAX_RETRIES - 1:
                    raise
                time.sleep(RATE_LIMIT_RETRY_DELAY)
        return None

    def search_user(self, username):
        """根据用户名搜索，返回 uid 或 None"""
        logger.info(f"[搜索用户] {username}")

        # 方法1: 通过搜索API查找
        containerid = f"100103type=1&q={quote(username)}"
        params = {"containerid": containerid, "page_type": "searchall"}
        data = self._request(WEIBO_SEARCH_URL, params)

        if data:
            cards = data.get("cards", [])
            logger.info(f"[搜索结果] 共 {len(cards)} 个card")

            for card in cards:
                card_type = card.get("card_type")
                logger.info(f"  card_type={card_type}")

                # card_type 11: 包含card_group的用户卡片
                if card_type == 11:
                    for item in card.get("card_group", []):
                        user = item.get("user")
                        if user:
                            logger.info(f"    找到用户: {user.get('screen_name')} (id={user.get('id')})")
                            if user.get("screen_name") == username:
                                return user["id"]

                # card_type 10: 直接的用户卡片
                if card_type == 10:
                    user = card.get("user")
                    if user:
                        logger.info(f"    找到用户: {user.get('screen_name')} (id={user.get('id')})")
                        if user.get("screen_name") == username:
                            return user["id"]

            # 没有精确匹配，取第一个用户
            for card in cards:
                if card.get("card_type") == 11:
                    for item in card.get("card_group", []):
                        user = item.get("user")
                        if user:
                            logger.info(f"[模糊匹配] 使用用户: {user.get('screen_name')} (id={user.get('id')})")
                            return user["id"]
                if card.get("card_type") == 10:
                    user = card.get("user")
                    if user:
                        logger.info(f"[模糊匹配] 使用用户: {user.get('screen_name')} (id={user.get('id')})")
                        return user["id"]

        # 方法2: 如果搜索API没找到，尝试直接用用户名作为slug查个人页
        logger.info(f"[搜索] 搜索API未找到，尝试用户主页API")
        params = {"containerid": f"100505_{quote(username)}", "type": "uid", "value": quote(username)}
        data = self._request(WEIBO_SEARCH_URL, params)
        if data:
            user_info = data.get("userInfo")
            if user_info:
                uid = user_info.get("id")
                logger.info(f"[用户主页] 找到用户: {user_info.get('screen_name')} (id={uid})")
                return uid

        logger.warning(f"[搜索用户] 未找到: {username}")
        return None

    def get_user_containerid(self, uid):
        """获取用户微博时间线的containerid"""
        params = {"type": "uid", "value": str(uid)}
        data = self._request(WEIBO_SEARCH_URL, params)
        if not data:
            containerid = f"107603{uid}"
            logger.info(f"[containerid] 使用默认值: {containerid}")
            return containerid

        tabs = data.get("tabsInfo", {}).get("tabs", [])
        for tab in tabs:
            logger.info(f"  tab: tabKey={tab.get('tabKey')}, containerid={tab.get('containerid')}")
            if tab.get("tabKey") == "weibo":
                containerid = tab.get("containerid", f"107603{uid}")
                logger.info(f"[containerid] {containerid}")
                return containerid

        containerid = f"107603{uid}"
        logger.info(f"[containerid] 未找到weibo tab，使用默认值: {containerid}")
        return containerid

    def get_timeline(self, uid, page=1, containerid=None):
        """获取用户时间线的一页微博，返回 mblog 列表"""
        if not containerid:
            containerid = f"107603{uid}"
        params = {"containerid": containerid, "page": str(page)}
        logger.info(f"[时间线] uid={uid}, page={page}, containerid={containerid}")

        data = self._request(WEIBO_SEARCH_URL, params)
        if not data:
            logger.warning(f"[时间线] 无数据返回")
            return []

        cards = data.get("cards", [])
        mblogs = []
        for card in cards:
            if card.get("card_type") == 9:
                mblog = card.get("mblog")
                if mblog:
                    mblogs.append(mblog)

        logger.info(f"[时间线] 获取到 {len(mblogs)} 条微博 (共 {len(cards)} 个card)")
        return mblogs

    def get_long_text(self, post_id):
        """获取长文本微博的完整内容"""
        params = {"id": str(post_id)}
        data = self._request(WEIBO_LONG_TEXT_URL, params)
        if data:
            return data.get("longTextContent", "")
        return ""

    def _get_page_date_range(self, mblogs):
        """
        解析一页微博的时间范围，返回 (newest_dt, oldest_dt)。
        如果无法解析则返回 (None, None)。
        """
        dates = []
        for mblog in mblogs:
            created_at = mblog.get("created_at", "")
            if created_at:
                dt = parse_weibo_time(created_at)
                dates.append(dt)
        if not dates:
            return None, None
        return max(dates), min(dates)

    def find_start_page(self, uid, containerid, end_dt,
                        progress_callback=None, should_stop=None):
        """
        使用指数探测 + 二分查找，快速定位目标结束日期所在的大致页码。
        返回建议的起始页（含安全余量），从该页开始线性扫描即可。
        如果不需要优化或查找失败，返回 1。
        """
        MAX_PROBE_PAGE = 5000
        SAFETY_MARGIN = 3  # 往前多扫几页，避免边界遗漏

        def _notify(msg):
            if progress_callback:
                progress_callback(msg)

        def _stopped():
            return should_stop and should_stop()

        def _page_newest_date(page_num):
            """获取某页最新帖子的时间，返回 datetime 或 None"""
            mblogs = self.get_timeline(uid, page_num, containerid)
            if not mblogs:
                return None
            newest, _ = self._get_page_date_range(mblogs)
            return newest

        # 阶段A：指数探测，找到一个帖子时间早于 end_dt 的页码作为上界
        logger.info(f"[二分查找] 开始指数探测, end_dt={end_dt}")
        low = 1
        high = None
        probe = 2

        while probe <= MAX_PROBE_PAGE:
            if _stopped():
                return 1

            _notify(f"探测范围: 第{probe}页")
            newest = _page_newest_date(probe)

            if newest is None:
                # 空页 = 已超出用户全部微博范围
                high = probe
                logger.info(f"[二分查找] 第{probe}页为空，设为上界")
                break

            if newest <= end_dt:
                # 该页最新帖子已在目标结束日期之内或更早
                high = probe
                logger.info(f"[二分查找] 第{probe}页最新={newest} <= end_dt，设为上界")
                break

            # 还太新，继续翻倍
            low = probe
            probe *= 2

        if high is None:
            # 探测到 MAX_PROBE_PAGE 仍未找到，放弃优化
            logger.warning(f"[二分查找] 探测到第{probe}页仍未找到目标，放弃优化")
            return 1

        # 如果 low 和 high 已经很接近，无需二分
        if high - low <= SAFETY_MARGIN + 1:
            result = max(1, low - SAFETY_MARGIN)
            logger.info(f"[二分查找] 区间已收敛 [{low}, {high}]，起始页={result}")
            return result

        # 阶段B：二分查找精确定位
        logger.info(f"[二分查找] 开始二分, 区间=[{low}, {high}]")
        while high - low > 1:
            if _stopped():
                return 1

            mid = (low + high) // 2
            _notify(f"二分查找: 第{mid}页")
            newest = _page_newest_date(mid)

            if newest is None:
                # 空页，当作超出范围
                high = mid
            elif newest > end_dt:
                # 仍然太新
                low = mid
            else:
                # 已进入目标时间范围
                high = mid

            logger.info(f"[二分查找] mid={mid}, newest={newest}, 新区间=[{low}, {high}]")

        result = max(1, high - SAFETY_MARGIN)
        logger.info(f"[二分查找] 完成，边界={high}，起始页={result}")
        return result
