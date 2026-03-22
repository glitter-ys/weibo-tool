import os
import sys
import uuid
import logging
import threading
from datetime import datetime

from flask import Flask, render_template, request, jsonify, send_file

# 将项目根目录加入路径
if getattr(sys, "frozen", False):
    _base_dir = sys._MEIPASS
else:
    _base_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _base_dir)

# 配置日志 - 输出到控制台方便排查
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    datefmt="%H:%M:%S",
)

from scraper.weibo_api import WeiboAPI
from scraper.parser import parse_post
from scraper.classifier import classify_content
from scraper.llm_classifier import llm_classify_batch
from exporter.excel import export_to_excel
from config import (EXPORT_DIR, DEFAULT_CONTENT_TYPES, REGIONS, ACCOUNT_TYPES,
                     LLM_PROVIDERS, LLM_DEFAULT_PROVIDER, BINARY_SEARCH_DAYS_THRESHOLD)

app = Flask(
    __name__,
    template_folder=os.path.join(_base_dir, "templates"),
    static_folder=os.path.join(_base_dir, "static"),
)
logger = logging.getLogger(__name__)

# 存储爬取任务的全局字典
scrape_jobs = {}


def run_scrape_job(job_id, cookie, accounts, start_date, end_date,
                   use_llm=False, llm_api_key="", llm_provider="glm",
                   llm_concurrency=3, content_types=None):
    """后台线程执行爬取任务"""
    job = scrape_jobs[job_id]
    api = WeiboAPI(cookie)

    if content_types is None:
        content_types = list(DEFAULT_CONTENT_TYPES)

    start_dt = datetime.strptime(start_date, "%Y-%m-%d")
    end_dt = datetime.strptime(end_date, "%Y-%m-%d").replace(
        hour=23, minute=59, second=59
    )

    total_accounts = len(accounts)
    logger.info(f"[任务启动] job={job_id}, 账号数={total_accounts}, 时间={start_date}~{end_date}")

    for i, account in enumerate(accounts):
        if job["stop_flag"]:
            break

        account_name = account["name"]
        job["current_account"] = account_name
        job["account_progress"] = f"{i + 1}/{total_accounts}"
        job["current_page"] = 0
        logger.info(f"[处理账号] {account_name} ({i+1}/{total_accounts})")

        try:
            # 搜索用户UID
            uid = api.search_user(account_name)
            if not uid:
                msg = f"未找到用户: {account_name}"
                logger.warning(msg)
                job["errors"].append(msg)
                continue

            logger.info(f"[找到用户] {account_name} -> uid={uid}")

            # 获取containerid
            containerid = api.get_user_containerid(uid)

            # 二分查找优化：当目标时间较早时，快速定位起始页
            start_page = 1
            days_ago = (datetime.now() - end_dt).days
            if days_ago > BINARY_SEARCH_DAYS_THRESHOLD:
                job["search_phase"] = "locating"
                logger.info(f"[二分查找] 目标距今{days_ago}天，启用快速定位")
                start_page = api.find_start_page(
                    uid, containerid, end_dt,
                    progress_callback=lambda msg: job.update({"search_phase_detail": msg}),
                    should_stop=lambda: job["stop_flag"],
                )
                job["search_phase"] = None
                job["search_phase_detail"] = ""
                logger.info(f"[二分查找] {account_name} 从第{start_page}页开始扫描")

            page = start_page
            reached_before_start = False
            consecutive_old_count = 0  # 连续早于开始时间的计数

            while not job["stop_flag"]:
                job["current_page"] = page
                mblogs = api.get_timeline(uid, page, containerid)

                if not mblogs:
                    logger.info(f"[翻页结束] {account_name} 第{page}页无数据")
                    break

                for mblog in mblogs:
                    if job["stop_flag"]:
                        break

                    parsed = parse_post(mblog, account)
                    post_time = parsed["publish_time_dt"]

                    # 超出结束时间，跳过（可能是置顶微博）
                    if post_time > end_dt:
                        logger.info(f"  [跳过] 晚于结束时间: {post_time}")
                        continue

                    # 早于开始时间，可能是置顶微博，不立即停止
                    if post_time < start_dt:
                        consecutive_old_count += 1
                        logger.info(f"  [跳过] 早于开始时间: {post_time} (连续第{consecutive_old_count}条)")
                        # 第1页可能有置顶，宽容处理；连续多条旧帖才停止
                        if consecutive_old_count >= 3 and page > 1:
                            reached_before_start = True
                            break
                        continue

                    # 时间在范围内，重置连续旧帖计数
                    consecutive_old_count = 0

                    # 长文本处理
                    if parsed.get("is_long_text") and parsed.get("post_id"):
                        long_text = api.get_long_text(parsed["post_id"])
                        if long_text:
                            from scraper.parser import strip_html
                            parsed["content"] = strip_html(long_text)

                    # 先用关键词分类（如果不用LLM则为最终结果，用LLM则后续覆盖）
                    parsed["content_type"] = classify_content(parsed["content"])

                    # 移除不需要导出的临时字段
                    parsed.pop("publish_time_dt", None)
                    parsed.pop("is_long_text", None)
                    parsed.pop("post_id", None)

                    job["results"].append(parsed)
                    job["total_collected"] = len(job["results"])

                if reached_before_start:
                    break

                page += 1

        except Exception as e:
            logger.error(f"[异常] {account_name}: {e}", exc_info=True)
            job["errors"].append(f"{account_name}: {str(e)}")

    # LLM 批量分类
    if use_llm and llm_api_key and job["results"]:
        job["status"] = "classifying"
        logger.info(f"[LLM分类] 开始对 {len(job['results'])} 条微博进行AI分类")
        provider_cfg = LLM_PROVIDERS.get(llm_provider, LLM_PROVIDERS[LLM_DEFAULT_PROVIDER])
        try:
            llm_classify_batch(
                llm_api_key, content_types, job["results"],
                api_base=provider_cfg["api_base"],
                model=provider_cfg["model"],
                concurrency=llm_concurrency,
            )
        except Exception as e:
            logger.error(f"[LLM分类异常] {e}", exc_info=True)
            job["errors"].append(f"AI分类失败，已回退关键词分类: {str(e)}")

    logger.info(f"[任务完成] 共采集 {len(job['results'])} 条")
    job["status"] = "completed"


# ==================== 路由 ====================

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/scrape", methods=["POST"])
def start_scrape():
    """启动爬取任务"""
    data = request.json
    cookie = data.get("cookie", "")
    accounts = data.get("accounts", [])
    start_date = data.get("start_date", "")
    end_date = data.get("end_date", "")
    use_llm = data.get("use_llm", False)
    llm_provider = data.get("llm_provider", LLM_DEFAULT_PROVIDER)
    llm_api_key = data.get("llm_api_key", "")
    llm_concurrency = data.get("llm_concurrency", 3)
    content_types = data.get("content_types", list(DEFAULT_CONTENT_TYPES))

    if not cookie:
        return jsonify({"error": "请提供微博Cookie"}), 400
    if not accounts:
        return jsonify({"error": "请添加至少一个账号"}), 400
    if not start_date or not end_date:
        return jsonify({"error": "请设置时间范围"}), 400
    if use_llm and not llm_api_key:
        return jsonify({"error": "使用LLM分类需要提供API Key"}), 400

    # 限制并发范围
    llm_concurrency = max(1, min(10, int(llm_concurrency)))

    job_id = str(uuid.uuid4())[:8]
    scrape_jobs[job_id] = {
        "status": "running",
        "current_account": "",
        "account_progress": "0/0",
        "current_page": 0,
        "total_collected": 0,
        "results": [],
        "errors": [],
        "stop_flag": False,
        "search_phase": None,
        "search_phase_detail": "",
    }

    thread = threading.Thread(
        target=run_scrape_job,
        args=(job_id, cookie, accounts, start_date, end_date,
              use_llm, llm_api_key, llm_provider, llm_concurrency, content_types),
    )
    thread.daemon = True
    thread.start()

    return jsonify({"job_id": job_id})


@app.route("/api/status/<job_id>")
def get_status(job_id):
    """查询任务进度"""
    job = scrape_jobs.get(job_id)
    if not job:
        return jsonify({"error": "任务不存在"}), 404
    return jsonify({
        "status": job["status"],
        "current_account": job["current_account"],
        "account_progress": job["account_progress"],
        "current_page": job["current_page"],
        "total_collected": job["total_collected"],
        "errors": job["errors"],
        "search_phase": job.get("search_phase"),
        "search_phase_detail": job.get("search_phase_detail", ""),
    })


@app.route("/api/results/<job_id>")
def get_results(job_id):
    """获取爬取结果"""
    job = scrape_jobs.get(job_id)
    if not job:
        return jsonify({"error": "任务不存在"}), 404
    return jsonify({"results": job["results"]})


@app.route("/api/export/<job_id>")
def export_excel_route(job_id):
    """导出Excel文件"""
    job = scrape_jobs.get(job_id)
    if not job:
        return jsonify({"error": "任务不存在"}), 404
    if not job["results"]:
        return jsonify({"error": "暂无数据可导出"}), 400

    output_dir = request.args.get("output_dir", "").strip() or None
    filepath = export_to_excel(job["results"], output_dir=output_dir)
    return send_file(
        filepath,
        as_attachment=True,
        download_name=os.path.basename(filepath),
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


@app.route("/api/stop/<job_id>", methods=["POST"])
def stop_scrape(job_id):
    """停止爬取任务"""
    job = scrape_jobs.get(job_id)
    if job:
        job["stop_flag"] = True
        job["status"] = "stopped"
    return jsonify({"ok": True})


@app.route("/api/config")
def get_config():
    """返回前端需要的配置信息"""
    return jsonify({
        "default_content_types": DEFAULT_CONTENT_TYPES,
        "regions": REGIONS,
        "account_types": ACCOUNT_TYPES,
        "llm_providers": {
            k: {"name": v["name"], "key_placeholder": v["key_placeholder"],
                 "key_link": v["key_link"], "key_link_text": v["key_link_text"]}
            for k, v in LLM_PROVIDERS.items()
        },
        "llm_default_provider": LLM_DEFAULT_PROVIDER,
    })


if __name__ == "__main__":
    os.makedirs(EXPORT_DIR, exist_ok=True)
    app.run(host="0.0.0.0", port=5001, debug=True)
