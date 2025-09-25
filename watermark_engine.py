# watermark_engine.py
import os
from PIL import Image, ImageDraw, ImageFont

def add_text_watermark(image_path, text, opacity=70, position='center', custom_xy=None, output_path=None):
    """
    给图片添加文本水印
    :param image_path: 输入图片路径
    :param text: 水印文本
    :param opacity: 透明度 0-100
    :param position: 预设位置 ('top-left', 'top-center', ..., 'center')
    :param custom_xy: (x, y) 自定义坐标
    :param output_path: 输出路径
    :return: PIL Image 对象（带水印）
    """
    with Image.open(image_path).convert("RGBA") as base:
        # 创建水印层
        watermark = Image.new("RGBA", base.size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(watermark, "RGBA")

        # 尝试加载默认字体（跨平台）
        try:
            font = ImageFont.truetype("arial.ttf", 48)
        except:
            try:
                font = ImageFont.truetype("Arial.ttf", 48)
            except:
                font = ImageFont.load_default()

        # 获取文本尺寸
        bbox = draw.textbbox((0, 0), text, font=font)
        text_width = bbox[2] - bbox[0]
        text_height = bbox[3] - bbox[1]

        # 计算位置
        if custom_xy is not None:
            x, y = custom_xy
        else:
            pos_map = {
                'top-left': (10, 10),
                'top-center': ((base.width - text_width) // 2, 10),
                'top-right': (base.width - text_width - 10, 10),
                'middle-left': (10, (base.height - text_height) // 2),
                'center': ((base.width - text_width) // 2, (base.height - text_height) // 2),
                'middle-right': (base.width - text_width - 10, (base.height - text_height) // 2),
                'bottom-left': (10, base.height - text_height - 10),
                'bottom-center': ((base.width - text_width) // 2, base.height - text_height - 10),
                'bottom-right': (base.width - text_width - 10, base.height - text_height - 10),
            }
            x, y = pos_map.get(position, pos_map['center'])

        # 设置颜色（黑色）和透明度
        alpha = int(255 * opacity / 100)
        draw.text((x, y), text, fill=(0, 0, 0, alpha), font=font)

        # 合并图层
        combined = Image.alpha_composite(base, watermark)

        # 若输出路径非 PNG，转为 RGB（丢弃透明）
        if output_path and not output_path.lower().endswith('.png'):
            combined = combined.convert("RGB")
            combined.save(output_path, "JPEG", quality=90)
        elif output_path:
            combined.save(output_path, "PNG")

        return combined