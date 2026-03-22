import json
import logging
import requests
from concurrent.futures import ThreadPoolExecutor, as_completed

from config import LLM_BATCH_SIZE, LLM_CONCURRENCY
from scraper.classifier import classify_content as keyword_classify

logger = logging.getLogger(__name__)


def _call_llm(api_key, api_base, model, content_types, posts_text_list):
    """
    调用 LLM API 对一批微博进行内容分类（兼容 OpenAI 格式）。

    参数:
        api_key: API Key
        api_base: API 请求地址
        model: 模型名称
        content_types: 用户自定义的内容类型列表
        posts_text_list: 微博正文列表

    返回:
        分类结果列表，与输入顺序对应
    """
    types_str = "、".join(content_types)

    posts_block = ""
    for i, text in enumerate(posts_text_list):
        truncated = text[:300] if len(text) > 300 else text
        posts_block += f"[{i}] {truncated}\n"

    prompt = f"""你是一个内容分类助手。请将以下微博内容分别归入最合适的一个类型。

可选的内容类型有：{types_str}、其他

如果微博内容不属于以上任何类型，请归为"其他"。

微博内容列表：
{posts_block}
请严格按 JSON 格式返回，格式为：{{"results": ["类型1", "类型2", ...]}}
results 数组长度必须与微博条数一致（{len(posts_text_list)}条），按序号对应。"""

    session = requests.Session()
    session.trust_env = False

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    }

    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": "你是一个专业的内容分类助手，只返回JSON格式的分类结果。"},
            {"role": "user", "content": prompt},
        ],
        "response_format": {"type": "json_object"},
    }

    resp = session.post(api_base, headers=headers, json=payload, timeout=120)
    resp.raise_for_status()

    data = resp.json()
    content = data["choices"][0]["message"]["content"]

    result = json.loads(content)
    results = result.get("results", [])

    if len(results) != len(posts_text_list):
        logger.warning(
            f"[LLM] 返回数量不匹配: 期望{len(posts_text_list)}, 实际{len(results)}"
        )
        while len(results) < len(posts_text_list):
            results.append("其他")
        results = results[: len(posts_text_list)]

    return results


def _process_batch(api_key, api_base, model, content_types, batch, batch_start, total):
    """处理单个批次的分类任务，供并发调用。"""
    batch_end = batch_start + len(batch)
    texts = [p.get("content", "") for p in batch]

    try:
        results = _call_llm(api_key, api_base, model, content_types, texts)
        for j, content_type in enumerate(results):
            if content_type not in content_types and content_type != "其他":
                content_type = "其他"
            batch[j]["content_type"] = content_type
        logger.info(
            f"[LLM分类] 批次 {batch_start+1}-{batch_end}/{total} 完成"
        )
    except Exception as e:
        logger.error(f"[LLM分类] 批次 {batch_start+1}-{batch_end} 失败: {e}")
        logger.info("[LLM分类] 回退到关键词分类")
        for p in batch:
            p["content_type"] = keyword_classify(p.get("content", ""))


def llm_classify_batch(api_key, content_types, posts,
                       api_base=None, model=None, concurrency=None):
    """
    使用 LLM 对微博列表进行批量分类（支持并发）。

    参数:
        api_key: API Key
        content_types: 用户自定义的内容类型列表
        posts: 微博数据字典列表（需包含 "content" 字段）
        api_base: API 请求地址（None 时使用默认提供商配置）
        model: 模型名称（None 时使用默认提供商配置）
        concurrency: 并发数（None 时使用默认配置）

    返回:
        更新了 content_type 字段的 posts 列表
    """
    if not posts:
        return posts

    if api_base is None or model is None:
        from config import LLM_PROVIDERS, LLM_DEFAULT_PROVIDER
        provider = LLM_PROVIDERS[LLM_DEFAULT_PROVIDER]
        api_base = api_base or provider["api_base"]
        model = model or provider["model"]

    if concurrency is None:
        concurrency = LLM_CONCURRENCY

    total = len(posts)
    logger.info(f"[LLM分类] 开始，共 {total} 条，每批 {LLM_BATCH_SIZE} 条，并发 {concurrency}")

    # 构建批次列表
    batches = []
    for batch_start in range(0, total, LLM_BATCH_SIZE):
        batch_end = min(batch_start + LLM_BATCH_SIZE, total)
        batches.append((batch_start, posts[batch_start:batch_end]))

    # 并发执行
    with ThreadPoolExecutor(max_workers=concurrency) as executor:
        futures = {
            executor.submit(
                _process_batch, api_key, api_base, model,
                content_types, batch, batch_start, total
            ): batch_start
            for batch_start, batch in batches
        }
        for future in as_completed(futures):
            future.result()  # 触发异常传播（已在 _process_batch 内部处理）

    return posts
