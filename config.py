# 微博API配置
WEIBO_SEARCH_URL = "https://m.weibo.cn/api/container/getIndex"
WEIBO_LONG_TEXT_URL = "https://m.weibo.cn/statuses/extend"

# 限速配置
MIN_REQUEST_DELAY = 3.0
MAX_REQUEST_DELAY = 5.0
RATE_LIMIT_RETRY_DELAY = 60
MAX_RETRIES = 3

# 二分查找优化：目标结束日期距今超过此天数时启用快速定位
BINARY_SEARCH_DAYS_THRESHOLD = 7

# 请求头（模拟移动端浏览器）
DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (iPhone; CPU iPhone OS 15_0 like Mac OS X) "
        "AppleWebKit/605.1.15 (KHTML, like Gecko) "
        "Version/15.0 Mobile/15E148 Safari/604.1"
    ),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "zh-CN,zh;q=0.9",
    "Referer": "https://m.weibo.cn/",
    "X-Requested-With": "XMLHttpRequest",
}

# 内容分类关键词（按优先级排序，第一个匹配即返回）
CLASSIFICATION_RULES = [
    {
        "type": "预警提醒",
        "keywords": [
            "预警", "警报", "预警信号", "黄色预警", "橙色预警", "红色预警",
            "蓝色预警", "暴雨预警", "大风预警", "雷电预警", "高温预警",
            "寒潮预警", "暴雪预警", "台风预警", "提醒", "注意防范", "请注意",
            "防范", "警惕", "紧急通知", "紧急提醒",
        ],
    },
    {
        "type": "灾情通报",
        "keywords": [
            "灾情", "通报", "受灾", "灾害", "洪涝", "内涝", "积水",
            "塌方", "泥石流", "倒塌", "损毁", "受损", "伤亡",
            "降雨量", "水位", "险情", "汛情", "决堤", "溃坝",
        ],
    },
    {
        "type": "救援救助",
        "keywords": [
            "救援", "救助", "转移", "疏散", "安置", "搜救",
            "抢险", "消防", "营救", "被困", "救出", "脱险",
            "救灾", "增援",
        ],
    },
    {
        "type": "交通/运行信息",
        "keywords": [
            "交通", "道路", "高速", "铁路", "航班", "列车",
            "停运", "恢复运行", "绕行", "封路", "管制",
            "地铁", "公交", "运行", "通行", "路况", "拥堵",
        ],
    },
    {
        "type": "灾后恢复/辟谣",
        "keywords": [
            "恢复", "重建", "修复", "辟谣", "谣言", "不实",
            "复产", "复工", "正常运行", "已恢复", "抢修完成",
            "复学", "虚假信息",
        ],
    },
    {
        "type": "民生服务",
        "keywords": [
            "供水", "供电", "供气", "物资", "捐赠", "志愿",
            "安置点", "避难", "生活", "保障", "服务",
            "热线", "求助", "便民", "饮用水", "发放",
        ],
    },
]

# ==================== LLM 分类配置 ====================
LLM_PROVIDERS = {
    "glm": {
        "name": "智谱 GLM",
        "api_base": "https://open.bigmodel.cn/api/paas/v4/chat/completions",
        "model": "glm-5",
        "key_placeholder": "请输入智谱API Key",
        "key_link": "https://open.bigmodel.cn/usercenter/apikeys",
        "key_link_text": "智谱开放平台",
    },
    "dashscope": {
        "name": "通义千问 (DashScope)",
        "api_base": "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions",
        "model": "qwen3.5-plus",
        "key_placeholder": "sk-...",
        "key_link": "https://dashscope.console.aliyun.com/apiKey",
        "key_link_text": "阿里云百炼平台",
    },
    "kimi": {
        "name": "Kimi (Moonshot)",
        "api_base": "https://api.moonshot.cn/v1/chat/completions",
        "model": "kimi-k2.5",
        "key_placeholder": "sk-...",
        "key_link": "https://platform.moonshot.cn/console/api-keys",
        "key_link_text": "Moonshot 平台",
    },
}
LLM_DEFAULT_PROVIDER = "glm"
LLM_BATCH_SIZE = 10  # 每次调用 LLM 分类的微博条数
LLM_CONCURRENCY = 3  # 默认并发数

# 默认内容类型（用户可在前端自定义编辑）
DEFAULT_CONTENT_TYPES = [
    "预警提醒",
    "灾情通报",
    "交通/运行信息",
    "救援救助",
    "民生服务",
    "灾后恢复/辟谣",
]

# 导出目录
EXPORT_DIR = "exports"

# 地区选项
REGIONS = ["北京", "天津", "河北"]

# 账号类型选项
ACCOUNT_TYPES = ["综合发布", "应急", "气象", "交通", "区县"]
