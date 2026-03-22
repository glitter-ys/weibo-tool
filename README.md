# 微博内容采集工具

一个基于 Flask 的微博内容采集工具，可以按账号和时间范围批量采集微博内容，支持关键词分类和 AI 智能分类，结果导出为 Excel 文件。

![Python](https://img.shields.io/badge/Python-3.9+-blue.svg)
![Flask](https://img.shields.io/badge/Flask-3.1-green.svg)
![License](https://img.shields.io/badge/License-MIT-yellow.svg)

## 功能特点

- **批量采集**：支持同时配置多个微博账号，按指定时间范围批量采集
- **两种分类模式**：
  - 关键词分类：基于预设关键词自动匹配，无需额外配置
  - AI 智能分类：接入大模型 API（智谱 GLM / 通义千问 / Kimi），分类更精准
- **自定义内容类型**：可自由增删内容分类标签
- **快速时间定位**：通过二分查找算法快速跳转到目标时间段，大幅减少无效翻页
- **Excel 导出**：采集结果一键导出为格式化的 `.xlsx` 文件
- **Web 界面**：浏览器操作，无需命令行

## 采集字段

| 字段 | 说明 |
|------|------|
| 地区 | 账号所属地区 |
| 账号名称 | 微博昵称 |
| 账号类型 | 自定义分类（综合发布、应急、气象等） |
| 发布时间 | 微博发布时间 |
| 微博正文 | 完整文本内容（含长文本展开） |
| 原创/转发 | 是否为原创内容 |
| 转发来源 | 转发微博的原作者 |
| 话题 | 是否包含话题标签 |
| @提及 | 是否 @其他用户 |
| 点赞/评论/转发数 | 互动数据 |
| 内容类型 | 分类结果 |

## 快速开始

### 环境要求

- Python 3.9+

### 安装

```bash
git clone https://github.com/your-username/weibo-tool.git
cd weibo-tool
pip install -r requirements.txt
```

### 运行

```bash
python app.py
```

浏览器访问 `http://127.0.0.1:5001` 即可使用。

### 打包为可执行文件

```bash
pip install pyinstaller
pyinstaller weibo_tool.spec --clean --noconfirm
```

生成的可执行文件位于 `dist/微博内容采集工具`，双击即可运行。

## 使用说明

### 1. 配置 Cookie

工具需要微博登录 Cookie 才能正常采集：

1. 在浏览器中打开 [m.weibo.cn](https://m.weibo.cn) 并登录
2. 按 `F12` 打开开发者工具，切换到 **Network** 标签
3. 刷新页面，点击任意 XHR 请求
4. 在 Request Headers 中找到 `Cookie` 字段，复制完整内容
5. 粘贴到工具的 Cookie 配置框中

### 2. 添加采集账号

- **逐个添加**：点击"添加账号"，填写账号名称、地区和类型
- **批量导入**：点击"批量输入"，每行一个账号，格式为 `账号名,地区,账号类型`

```
北京发布,北京,综合发布
天津发布,天津,综合发布
河北应急管理,河北,应急
```

### 3. 设置时间范围

选择开始日期和结束日期。工具会自动采集该时间段内的所有微博。

> 对于发帖量大的账号，当目标时间距今较远时，工具会自动启用二分查找算法快速定位，无需从最新一页逐页翻到目标时间。

### 4. 分类配置（可选）

- **关键词分类**（默认）：根据预设关键词匹配内容类型，适合大多数场景
- **AI 智能分类**：需要提供大模型 API Key，支持：
  - 智谱 GLM
  - 通义千问（DashScope）
  - Kimi（Moonshot）

### 5. 开始采集

点击"开始采集"后，页面会实时显示进度。采集完成后可在线预览结果或导出 Excel。

## 项目结构

```
├── app.py                 # Flask 主应用，路由和任务调度
├── config.py              # 配置文件（API地址、限速、分类规则等）
├── run.py                 # 打包入口，启动后自动打开浏览器
├── requirements.txt       # Python 依赖
├── weibo_tool.spec        # PyInstaller 打包配置
├── scraper/
│   ├── weibo_api.py       # 微博 API 客户端（请求、翻页、二分查找）
│   ├── parser.py          # 微博数据解析（时间、HTML、话题等）
│   ├── classifier.py      # 关键词分类器
│   └── llm_classifier.py  # LLM 智能分类器
├── exporter/
│   └── excel.py           # Excel 导出
├── templates/
│   └── index.html         # Web 界面
└── static/
    ├── css/style.css
    └── js/app.js
```

## 注意事项

- Cookie 有效期有限，过期后需要重新获取
- 工具内置了请求限速（3-5秒/次），请勿修改以避免被封禁
- 遇到限流（HTTP 418/403/429）时会自动等待后重试
- 采集结果仅保存在内存中，关闭程序后需重新采集

## License

MIT
