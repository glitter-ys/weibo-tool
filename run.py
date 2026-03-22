"""
微博内容采集工具 - 打包入口
双击运行后自动打开浏览器
"""
import os
import sys
import threading
import webbrowser

# PyInstaller 打包后的资源路径处理
if getattr(sys, "frozen", False):
    BASE_DIR = sys._MEIPASS
    os.chdir(BASE_DIR)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

sys.path.insert(0, BASE_DIR)

# 设置环境变量确保 Flask 能找到 templates 和 static
os.environ.setdefault("FLASK_BASE_DIR", BASE_DIR)

from app import app
from config import EXPORT_DIR

PORT = 5001


def open_browser():
    """延迟打开浏览器"""
    import time
    time.sleep(1.5)
    webbrowser.open(f"http://127.0.0.1:{PORT}")


if __name__ == "__main__":
    # 确保导出目录存在（使用用户目录下的路径）
    export_dir = os.path.join(os.path.expanduser("~"), "Desktop", "weibo_exports")
    os.makedirs(export_dir, exist_ok=True)

    # 动态修改导出目录为用户桌面
    import config
    config.EXPORT_DIR = export_dir

    print(f"微博内容采集工具正在启动...")
    print(f"浏览器将自动打开 http://127.0.0.1:{PORT}")
    print(f"Excel文件将导出到: {export_dir}")
    print(f"按 Ctrl+C 停止服务")

    # 后台线程打开浏览器
    threading.Thread(target=open_browser, daemon=True).start()

    # 启动 Flask（关闭 debug 模式，避免重复启动）
    app.run(host="127.0.0.1", port=PORT, debug=False)
