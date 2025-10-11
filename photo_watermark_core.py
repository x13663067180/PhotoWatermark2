# photo_watermark_core.py
import os
import json
import platform
from PIL import Image, ImageDraw, ImageFont
from typing import List, Tuple, Optional, Dict

SUPPORTED_INPUT = ('.jpg', '.jpeg', '.png', '.bmp', '.tiff', '.tif')
TEMPLATE_DIR = os.path.expanduser("~/.photo_watermark2/templates")
os.makedirs(TEMPLATE_DIR, exist_ok=True)

def get_system_font():
    """获取系统默认字体路径"""
    system = platform.system()
    if system == "Windows":
        # Windows系统字体路径
        font_paths = [
            "C:/Windows/Fonts/arial.ttf",
            "C:/Windows/Fonts/calibri.ttf", 
            "C:/Windows/Fonts/tahoma.ttf",
            "C:/Windows/Fonts/verdana.ttf"
        ]
    elif system == "Darwin":  # macOS
        font_paths = [
            "/System/Library/Fonts/Arial.ttf",
            "/System/Library/Fonts/Helvetica.ttc",
            "/Library/Fonts/Arial.ttf"
        ]
    else:  # Linux
        font_paths = [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
            "/usr/share/fonts/TTF/arial.ttf"
        ]
    
    # 尝试找到第一个可用的字体
    for font_path in font_paths:
        if os.path.exists(font_path):
            return font_path
    
    return None

def get_font_with_style(font_path, font_size, bold=False, italic=False, sample_text: Optional[str]=None):
    """获取带有样式的字体"""
    if not font_path:
        # 如果用户没有指定字体路径，且文本包含中文，尝试查找常见中文字体
        if sample_text and contains_cjk(sample_text):
            cf = find_chinese_font()
            if cf:
                try:
                    return ImageFont.truetype(cf, font_size)
                except Exception:
                    return ImageFont.load_default()
        return ImageFont.load_default()
    
    try:
        # 尝试加载字体
        font = ImageFont.truetype(font_path, font_size)

        # 注意：PIL的ImageFont.truetype不支持直接设置粗体和斜体
        # 这些样式需要字体文件本身支持
        # 我们可以尝试加载对应的字体变体
        if bold or italic:
            # 尝试查找对应的字体变体
            base_path = os.path.splitext(font_path)[0]
            base_name = os.path.basename(base_path).lower()

            # 常见的字体变体命名规则
            variants = []
            if bold and italic:
                variants = [
                    f"{base_path}-BoldItalic.ttf",
                    f"{base_path}-BoldItalic.otf",
                    f"{base_path}_BoldItalic.ttf",
                    f"{base_path}_BoldItalic.otf",
                    f"{base_path}BoldItalic.ttf",
                    f"{base_path}BoldItalic.otf",
                ]
            elif bold:
                variants = [
                    f"{base_path}-Bold.ttf",
                    f"{base_path}-Bold.otf",
                    f"{base_path}_Bold.ttf",
                    f"{base_path}_Bold.otf",
                    f"{base_path}Bold.ttf",
                    f"{base_path}Bold.otf",
                ]
            elif italic:
                variants = [
                    f"{base_path}-Italic.ttf",
                    f"{base_path}-Italic.otf",
                    f"{base_path}_Italic.ttf",
                    f"{base_path}_Italic.otf",
                    f"{base_path}Italic.ttf",
                    f"{base_path}Italic.otf",
                ]

            # 尝试加载变体字体
            for variant in variants:
                if os.path.exists(variant):
                    try:
                        return ImageFont.truetype(variant, font_size)
                    except Exception:
                        continue

        return font
    except Exception as e:
        print(f"字体加载失败: {e}")
        return ImageFont.load_default()


def contains_cjk(text: str) -> bool:
    """Rudimentary check whether text contains CJK (Chinese/Japanese/Korean) characters."""
    if not text:
        return False
    for ch in text:
        o = ord(ch)
        # CJK Unified Ideographs range
        if 0x4E00 <= o <= 0x9FFF:
            return True
        # CJK Extensions
        if 0x3400 <= o <= 0x4DBF or 0x20000 <= o <= 0x2A6DF:
            return True
    return False


def find_chinese_font() -> Optional[str]:
    """Try common Chinese fonts across platforms and return the first existing path."""
    candidates = []
    system = platform.system()
    if system == 'Windows':
        candidates = [
            r'C:/Windows/Fonts/msyh.ttf',
            r'C:/Windows/Fonts/msyh.ttc',
            r'C:/Windows/Fonts/simhei.ttf',
            r'C:/Windows/Fonts/simsun.ttc',
            r'C:/Windows/Fonts/SimSun.ttf'
        ]
    elif system == 'Darwin':
        candidates = [
            '/System/Library/Fonts/STHeiti Medium.ttc',
            '/System/Library/Fonts/PingFang.ttc',
            '/Library/Fonts/Songti.ttc'
        ]
    else:
        # Linux common Chinese fonts
        candidates = [
            '/usr/share/fonts/truetype/arphic/uming.ttf',
            '/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc',
            '/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc',
            '/usr/share/fonts/truetype/noto/NotoSansCJK.ttc'
        ]
    for p in candidates:
        if os.path.exists(p):
            return p
    return None

def draw_text_with_style(draw, position, text, font, fill_color, bold=False, italic=False):
    """绘制带有样式的文本"""
    x, y = position
    
    if bold and italic:
        # 粗体+斜体：先绘制粗体，再应用斜体变换
        # 粗体效果：多次绘制并轻微偏移
        offsets = [(0, 0), (1, 0), (0, 1), (1, 1)]
        for offset_x, offset_y in offsets:
            draw.text((x + offset_x, y + offset_y), text, font=font, fill=fill_color)
        
        # 斜体效果：使用字符级变换
        bbox = draw.textbbox((0, 0), text, font=font)
        text_width = bbox[2] - bbox[0]
        text_height = bbox[3] - bbox[1]
        
        # 创建临时图像
        temp_img = Image.new('RGBA', (text_width + 20, text_height + 20), (0, 0, 0, 0))
        temp_draw = ImageDraw.Draw(temp_img)
        temp_draw.text((10, 10), text, font=font, fill=fill_color)
        
        # 应用斜体变换：逐行剪切并偏移
        shear_factor = 0.3
        italic_img = Image.new('RGBA', (int(text_width + text_height * shear_factor), text_height), (0, 0, 0, 0))
        
        for row in range(text_height):
            offset = int(row * shear_factor)
            row_img = temp_img.crop((0, row, text_width, row + 1))
            italic_img.paste(row_img, (offset, row))
        
        # 合成到原图像
        draw._image.paste(italic_img, (x - 10, y - 10), italic_img)
        
    elif bold:
        # 粗体效果：多次绘制并轻微偏移
        offsets = [(0, 0), (1, 0), (0, 1), (1, 1)]
        for offset_x, offset_y in offsets:
            draw.text((x + offset_x, y + offset_y), text, font=font, fill=fill_color)
            
    elif italic:
        # 斜体效果：使用字符级变换
        bbox = draw.textbbox((0, 0), text, font=font)
        text_width = bbox[2] - bbox[0]
        text_height = bbox[3] - bbox[1]
        
        # 创建临时图像
        temp_img = Image.new('RGBA', (text_width + 20, text_height + 20), (0, 0, 0, 0))
        temp_draw = ImageDraw.Draw(temp_img)
        temp_draw.text((10, 10), text, font=font, fill=fill_color)
        
        # 应用斜体变换：逐行剪切并偏移
        shear_factor = 0.3
        italic_img = Image.new('RGBA', (int(text_width + text_height * shear_factor), text_height), (0, 0, 0, 0))
        
        for row in range(text_height):
            offset = int(row * shear_factor)
            row_img = temp_img.crop((0, row, text_width, row + 1))
            italic_img.paste(row_img, (offset, row))
        
        # 合成到原图像
        draw._image.paste(italic_img, (x - 10, y - 10), italic_img)
        
    else:
        # 正常文本
        draw.text((x, y), text, font=font, fill=fill_color)

class WatermarkEngine:
    def __init__(self):
        self.text = "© Your Name"
        self.opacity = 178  # 0-255, default 70% ≈ 178
        self.position = "center"  # one of 9 positions or (x, y)
        # 尝试使用系统字体，如果找不到则使用None（默认字体）
        self.font_path = get_system_font()
        self.font_size = 100
        self.bold = False
        self.italic = False
        self.color = (0, 0, 0)  # Black color by default
        # 图片水印相关设置
        # 支持 PNG 带 alpha
        self.image_watermark_path: Optional[str] = None
        # 缩放：优先使用 image_size（绝对像素），否则使用 image_scale_percent（相对于水印自身的百分比）
        self.image_scale_percent: int = 100
        self.image_size: Optional[Tuple[int, int]] = None
        # 图片水印整体透明度（0-100）
        self.image_opacity_percent: int = 100

    def set_text(self, text: str):
        self.text = text

    def set_opacity(self, percent: int):
        self.opacity = int(255 * (percent / 100))

    def set_position(self, pos: str):
        self.position = pos

    def set_custom_position(self, x: int, y: int):
        self.position = (x, y)
        
    def set_preview_position(self, preview_x: int, preview_y: int, preview_size, image_size: tuple):
        """将预览坐标转换为实际图像坐标"""
        # 处理QSize对象
        if hasattr(preview_size, 'width') and hasattr(preview_size, 'height'):
            preview_w, preview_h = preview_size.width(), preview_size.height()
        else:
            preview_w, preview_h = preview_size
            
        image_w, image_h = image_size
        
        # 计算缩放比例
        scale_x = image_w / preview_w
        scale_y = image_h / preview_h
        
        # 转换坐标
        actual_x = int(preview_x * scale_x)
        actual_y = int(preview_y * scale_y)
        
        self.position = (actual_x, actual_y)
        
    def set_font(self, font_path: str):
        self.font_path = font_path
        
    def set_font_size(self, size: int):
        self.font_size = size
        
    def set_bold(self, bold: bool):
        self.bold = bold
        
    def set_italic(self, italic: bool):
        self.italic = italic
        
    def set_color(self, color: tuple):
        self.color = color

    # ---- image watermark setters ----
    def set_image_watermark(self, path: Optional[str]):
        """Set path to an image (PNG recommended with alpha)."""
        self.image_watermark_path = path

    def set_image_scale_percent(self, percent: int):
        self.image_scale_percent = max(1, int(percent))

    def set_image_size(self, size: Optional[Tuple[int, int]]):
        """Set absolute pixel size for the watermark image (w, h) or None to use percent."""
        self.image_size = None if size is None else (int(size[0]), int(size[1]))

    def set_image_opacity_percent(self, percent: int):
        self.image_opacity_percent = max(0, min(100, int(percent)))

    def apply_watermark(self, image_path: str, output_path: str, *, output_format: Optional[str] = None, quality: Optional[int] = None, resize: Optional[Tuple[Optional[int], Optional[int]]] = None):
        with Image.open(image_path).convert("RGBA") as img:
                # 可选缩放：resize=(target_width, target_height); 其中一项为None时按等比缩放
                if resize:
                    target_w, target_h = resize
                    if target_w is not None and target_h is not None:
                        new_size = (int(target_w), int(target_h))
                    elif target_w is not None:
                        ratio = target_w / img.width
                        new_size = (int(target_w), max(1, int(img.height * ratio)))
                    elif target_h is not None:
                        ratio = target_h / img.height
                        new_size = (max(1, int(img.width * ratio)), int(target_h))
                    else:
                        new_size = None
                    if new_size and new_size[0] > 0 and new_size[1] > 0:
                        img = img.resize(new_size, Image.LANCZOS)
                txt_layer = Image.new("RGBA", img.size, (255, 255, 255, 0))
                draw = ImageDraw.Draw(txt_layer)

                # 使用带样式的字体加载函数
                font = get_font_with_style(self.font_path, self.font_size, self.bold, self.italic)

                bbox = draw.textbbox((0, 0), self.text, font=font)
                text_width = bbox[2] - bbox[0]
                text_height = bbox[3] - bbox[1]

                if isinstance(self.position, tuple):
                    x, y = self.position
                else:
                    w, h = img.size
                    pad = 20
                    pos_map = {
                        "top-left": (pad, pad),
                        "top-center": ((w - text_width) // 2, pad),
                        "top-right": (w - text_width - pad, pad),
                        "middle-left": (pad, (h - text_height) // 2),
                        "center": ((w - text_width) // 2, (h - text_height) // 2),
                        "middle-right": (w - text_width - pad, (h - text_height) // 2),
                        "bottom-left": (pad, h - text_height - pad),
                        "bottom-center": ((w - text_width) // 2, h - text_height - pad),
                        "bottom-right": (w - text_width - pad, h - text_height - pad),
                    }
                    x, y = pos_map.get(self.position, pos_map["center"])

                # Apply color with opacity
                fill_color = (*self.color, self.opacity)
                # 如果存在图片水印（已设置且文件存在），则不绘制文本水印，使图片水印优先并隐藏文本
                if not (self.image_watermark_path and os.path.exists(self.image_watermark_path)):
                    draw_text_with_style(draw, (x, y), self.text, font, fill_color, self.bold, self.italic)
                    combined = Image.alpha_composite(img, txt_layer)
                else:
                    # 直接不添加文本图层
                    combined = img

                # 如果设置了图片水印，则加载并合成（支持 PNG alpha）
                if self.image_watermark_path and os.path.exists(self.image_watermark_path):
                    try:
                        with Image.open(self.image_watermark_path).convert("RGBA") as mark:
                            # 计算目标水印尺寸（基于水印自身尺寸或显式尺寸）
                            if self.image_size:
                                target_w, target_h = self.image_size
                            else:
                                pct = max(1, self.image_scale_percent) / 100.0
                                target_w = max(1, int(mark.width * pct))
                                target_h = max(1, int(mark.height * pct))
                            mark_resized = mark.resize((target_w, target_h), Image.LANCZOS)

                            # 应用整体透明度到 alpha 通道
                            if self.image_opacity_percent < 100:
                                alpha = mark_resized.split()[-1].point(lambda p: int(p * (self.image_opacity_percent / 100.0)))
                                mark_resized.putalpha(alpha)

                            # 计算水印位置
                            if isinstance(self.position, tuple):
                                mx, my = self.position
                            else:
                                w, h = combined.size
                                pad = 20
                                pos_map = {
                                    "top-left": (pad, pad),
                                    "top-center": ((w - target_w) // 2, pad),
                                    "top-right": (w - target_w - pad, pad),
                                    "middle-left": (pad, (h - target_h) // 2),
                                    "center": ((w - target_w) // 2, (h - target_h) // 2),
                                    "middle-right": (w - target_w - pad, (h - target_h) // 2),
                                    "bottom-left": (pad, h - target_h - pad),
                                    "bottom-center": ((w - target_w) // 2, h - target_h - pad),
                                    "bottom-right": (w - target_w - pad, h - target_h - pad),
                                }
                                mx, my = pos_map.get(self.position, pos_map["center"])

                            # 合成图片水印到 combined
                            layer = Image.new('RGBA', combined.size, (255, 255, 255, 0))
                            layer.paste(mark_resized, (mx, my), mark_resized)
                            combined = Image.alpha_composite(combined, layer)
                    except Exception:
                        # 如果水印图片加载失败，忽略图片水印
                        pass

                # 保存
                fmt = output_format
                if not fmt:
                    fmt = 'PNG' if output_path.lower().endswith('.png') else 'JPEG'
                fmt = fmt.upper()
                if fmt == 'PNG':
                    combined.save(output_path, format='PNG')
                else:
                    q = 90 if quality is None else max(0, min(100, int(quality)))
                    combined.convert("RGB").save(output_path, format='JPEG', quality=q)

    def get_preview_image(self, image_path: str, max_size=(800, 600)) -> Image.Image:
        with Image.open(image_path).convert("RGBA") as img:
            img.thumbnail(max_size, Image.LANCZOS)
            txt_layer = Image.new("RGBA", img.size, (255, 255, 255, 0))
            draw = ImageDraw.Draw(txt_layer)

            # 使用带样式的字体加载函数
            original_width, original_height = Image.open(image_path).size
            preview_width, preview_height = img.size
            scale_factor = preview_width / original_width
            scaled_size = max(12, int(self.font_size * scale_factor))
            
            font = get_font_with_style(self.font_path, scaled_size, self.bold, self.italic)

            bbox = draw.textbbox((0, 0), self.text, font=font)
            text_width = bbox[2] - bbox[0]
            text_height = bbox[3] - bbox[1]

            if isinstance(self.position, tuple):
                x, y = self.position
                # 如果坐标是自定义坐标，需要从原始图像坐标转换到预览坐标
                original_img = Image.open(image_path)
                original_w, original_h = original_img.size
                preview_w, preview_h = img.size
                
                # 计算缩放比例
                scale_x = preview_w / original_w
                scale_y = preview_h / original_h
                
                # 转换坐标
                x = int(x * scale_x)
                y = int(y * scale_y)
            else:
                w, h = img.size
                pad = 10
                pos_map = {
                    "top-left": (pad, pad),
                    "top-center": ((w - text_width) // 2, pad),
                    "top-right": (w - text_width - pad, pad),
                    "middle-left": (pad, (h - text_height) // 2),
                    "center": ((w - text_width) // 2, (h - text_height) // 2),
                    "middle-right": (w - text_width - pad, (h - text_height) // 2),
                    "bottom-left": (pad, h - text_height - pad),
                    "bottom-center": ((w - text_width) // 2, h - text_height - pad),
                    "bottom-right": (w - text_width - pad, h - text_height - pad),
                }
                x, y = pos_map.get(self.position, pos_map["center"])

            # Apply color with opacity
            fill_color = (*self.color, self.opacity)
            # 如果存在图片水印，则跳过绘制文本水印，直接使用原预览图；否则绘制文本并合成
            if not (self.image_watermark_path and os.path.exists(self.image_watermark_path)):
                draw_text_with_style(draw, (x, y), self.text, font, fill_color, self.bold, self.italic)
                # 计算文本水印边界框（若后续图片水印存在，会被覆盖）
                watermark_bbox = (x, y, text_width, text_height)
                # 先合成文本到预览
                preview_combined = Image.alpha_composite(img, txt_layer)
            else:
                # 不绘制文本水印，preview_combined 直接为缩放后的原图
                watermark_bbox = (0, 0, 0, 0)
                preview_combined = img

            # 如果存在图片水印，则在预览上合成并返回图片水印的 bbox（用于拖拽定位）
            if self.image_watermark_path and os.path.exists(self.image_watermark_path):
                try:
                    with Image.open(self.image_watermark_path).convert("RGBA") as mark:
                        # 计算预览上水印尺寸：先基于水印自身的百分比或显式尺寸，然后按预览与原图的比例缩放
                        orig = Image.open(image_path)
                        orig_w, orig_h = orig.size
                        pv_w, pv_h = img.size

                        if self.image_size:
                            # image_size 是针对原图/输出的像素大小，需按预览比例缩放
                            target_w = int(self.image_size[0] * (pv_w / orig_w))
                            target_h = int(self.image_size[1] * (pv_h / orig_h))
                        else:
                            pct = max(1, self.image_scale_percent) / 100.0
                            target_w = max(1, int(mark.width * pct * (pv_w / orig_w)))
                            target_h = max(1, int(mark.height * pct * (pv_h / orig_h)))

                        mark_resized = mark.resize((target_w, target_h), Image.LANCZOS)
                        if self.image_opacity_percent < 100:
                            alpha = mark_resized.split()[-1].point(lambda p: int(p * (self.image_opacity_percent / 100.0)))
                            mark_resized.putalpha(alpha)

                        # 计算位置（预览坐标系）
                        if isinstance(self.position, tuple):
                            mx, my = self.position
                            mx = int(mx * (pv_w / orig_w))
                            my = int(my * (pv_h / orig_h))
                        else:
                            w, h = img.size
                            pad = 10
                            pos_map = {
                                "top-left": (pad, pad),
                                "top-center": ((w - target_w) // 2, pad),
                                "top-right": (w - target_w - pad, pad),
                                "middle-left": (pad, (h - target_h) // 2),
                                "center": ((w - target_w) // 2, (h - target_h) // 2),
                                "middle-right": (w - target_w - pad, (h - target_h) // 2),
                                "bottom-left": (pad, h - target_h - pad),
                                "bottom-center": ((w - target_w) // 2, h - target_h - pad),
                                "bottom-right": (w - target_w - pad, h - target_h - pad),
                            }
                            mx, my = pos_map.get(self.position, pos_map["center"])

                        layer = Image.new('RGBA', preview_combined.size, (255, 255, 255, 0))
                        layer.paste(mark_resized, (mx, my), mark_resized)
                        preview_combined = Image.alpha_composite(preview_combined, layer)

                        watermark_bbox = (mx, my, target_w, target_h)
                        return preview_combined, watermark_bbox, (orig_w, orig_h)
                except Exception:
                    pass

            original_img = Image.open(image_path)
            original_size = original_img.size
            return preview_combined, watermark_bbox, original_size


class TemplateManager:
    @staticmethod
    def save_template(name: str, config: dict):
        if len(TemplateManager.list_templates()) >= 20:
            raise ValueError("最多保存20个模板")
        path = os.path.join(TEMPLATE_DIR, f"{name}.json")
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(config, f, ensure_ascii=False, indent=2)

    @staticmethod
    def load_template(name: str) -> dict:
        path = os.path.join(TEMPLATE_DIR, f"{name}.json")
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)

    @staticmethod
    def list_templates() -> List[str]:
        return [os.path.splitext(f)[0] for f in os.listdir(TEMPLATE_DIR) if f.endswith(".json")]

    @staticmethod
    def delete_template(name: str):
        path = os.path.join(TEMPLATE_DIR, f"{name}.json")
        if os.path.exists(path):
            os.remove(path)

    @staticmethod
    def rename_template(old_name: str, new_name: str):
        old_path = os.path.join(TEMPLATE_DIR, f"{old_name}.json")
        new_path = os.path.join(TEMPLATE_DIR, f"{new_name}.json")
        os.rename(old_path, new_path)