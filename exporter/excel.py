import os
from datetime import datetime

from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side

from config import EXPORT_DIR

HEADERS = [
    "地区", "账号名", "账号类型", "发布时间", "微博正文",
    "是否原创", "是否转发", "转发来源", "是否带话题", "话题名称",
    "是否@其他账号", "@对象", "点赞数", "评论数", "转发数", "内容类型",
]


def export_to_excel(data_list, output_dir=None):
    """
    将微博数据列表导出为Excel文件

    参数:
        data_list: 结构化数据字典列表
        output_dir: 自定义导出目录（None 时使用默认 EXPORT_DIR）

    返回:
        生成的文件路径
    """
    target_dir = output_dir or EXPORT_DIR
    os.makedirs(target_dir, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = os.path.join(target_dir, f"weibo_data_{timestamp}.xlsx")

    wb = Workbook()
    ws = wb.active
    ws.title = "微博数据"

    # 表头样式
    header_font = Font(bold=True, color="FFFFFF", size=11)
    header_fill = PatternFill(start_color="1DA1F2", end_color="1DA1F2", fill_type="solid")
    header_alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    thin_border = Border(
        left=Side(style="thin"),
        right=Side(style="thin"),
        top=Side(style="thin"),
        bottom=Side(style="thin"),
    )

    # 写表头
    for col, header in enumerate(HEADERS, 1):
        cell = ws.cell(row=1, column=col, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_alignment
        cell.border = thin_border

    # 数据样式
    data_alignment = Alignment(vertical="center", wrap_text=True)

    # 写数据
    for row_idx, post in enumerate(data_list, 2):
        values = [
            post.get("region", ""),
            post.get("account_name", ""),
            post.get("account_type", ""),
            post.get("publish_time", ""),
            post.get("content", ""),
            "是" if post.get("is_original") else "否",
            "是" if post.get("is_repost") else "否",
            post.get("repost_source", ""),
            "是" if post.get("has_topic") else "否",
            post.get("topic_names", ""),
            "是" if post.get("has_mention") else "否",
            post.get("mention_targets", ""),
            post.get("like_count", 0),
            post.get("comment_count", 0),
            post.get("repost_count", 0),
            post.get("content_type", ""),
        ]
        for col, value in enumerate(values, 1):
            cell = ws.cell(row=row_idx, column=col, value=value)
            cell.alignment = data_alignment
            cell.border = thin_border

    # 列宽设置
    col_widths = {
        1: 8,   # 地区
        2: 15,  # 账号名
        3: 12,  # 账号类型
        4: 20,  # 发布时间
        5: 60,  # 微博正文
        6: 8,   # 是否原创
        7: 8,   # 是否转发
        8: 15,  # 转发来源
        9: 10,  # 是否带话题
        10: 20, # 话题名称
        11: 12, # 是否@
        12: 20, # @对象
        13: 8,  # 点赞数
        14: 8,  # 评论数
        15: 8,  # 转发数
        16: 15, # 内容类型
    }
    for col, width in col_widths.items():
        ws.column_dimensions[chr(64 + col) if col <= 26 else ""].width = width

    # 正确设置列宽（处理超过Z的列）
    from openpyxl.utils import get_column_letter
    for col, width in col_widths.items():
        ws.column_dimensions[get_column_letter(col)].width = width

    # 冻结首行
    ws.freeze_panes = "A2"

    # 自动筛选
    if data_list:
        ws.auto_filter.ref = ws.dimensions

    wb.save(filename)
    return filename
