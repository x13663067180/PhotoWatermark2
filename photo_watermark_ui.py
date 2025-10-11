# photo_watermark_ui.py
import os
import sys
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QLineEdit, QListWidget, QListWidgetItem,
    QFileDialog, QMessageBox, QComboBox, QGroupBox, QRadioButton,
    QButtonGroup, QAbstractItemView, QSizePolicy, QSlider, QGridLayout,
    QInputDialog, QSplitter, QCheckBox, QColorDialog, QSpinBox, QFontComboBox,
    QMenu
)
from PyQt5.QtCore import Qt, QSize, QMimeData, pyqtSignal, QPoint
from PyQt5.QtGui import QPixmap, QImage, QDragEnterEvent, QDropEvent, QIcon, QColor, QFontDatabase, QMouseEvent, QPainter
from PIL import Image
from io import BytesIO
from photo_watermark_core import WatermarkEngine, TemplateManager
import platform
import glob

def pil_to_qpixmap(pil_image: Image.Image) -> QPixmap:
    if pil_image.mode == "RGBA":
        data = pil_image.tobytes("raw", "RGBA")
        qimage = QImage(data, pil_image.width, pil_image.height, QImage.Format_RGBA8888)
    else:
        data = pil_image.tobytes("raw", "RGB")
        qimage = QImage(data, pil_image.width, pil_image.height, QImage.Format_RGB8888)
    return QPixmap.fromImage(qimage)

class DraggablePreviewLabel(QLabel):
    """支持鼠标拖拽水印位置的预览标签"""
    positionChanged = pyqtSignal(int, int)  # 发送新的x, y坐标
    filesDropped = pyqtSignal(list)  # 发送拖拽的文件路径
    
    def __init__(self):
        super().__init__()
        self.setAcceptDrops(True)
        self.setMouseTracking(True)
        self.dragging = False
        self.watermark_position = None
        self.image_size = None
        self.preview_size = None  # content (pixmap) size
        self.watermark_bbox = None
        self.content_offset = (0, 0)  # top-left offset where pixmap is drawn within label
        self.content_size = (0, 0)
        
    def setWatermarkPosition(self, position):
        """设置水印位置"""
        self.watermark_position = position
        
    def setImageInfo(self, image_size, preview_size, watermark_bbox):
        """设置图像信息"""
        self.image_size = image_size
        self.preview_size = preview_size
        self.watermark_bbox = watermark_bbox

    def setDisplayInfo(self, content_size, content_offset):
        """设置显示区域信息（内容区域尺寸与偏移）"""
        self.content_size = content_size
        self.content_offset = content_offset
        
    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton and self.watermark_position is not None:
            # 检查点击是否在水印区域内
            if self.isPointInWatermark(event.pos()):
                self.dragging = True
                self.drag_start_pos = event.pos()
                
    def mouseMoveEvent(self, event: QMouseEvent):
        if self.dragging and self.watermark_position is not None:
            # 计算新的水印位置
            delta = event.pos() - self.drag_start_pos
            new_x = self.watermark_position[0] + delta.x()
            new_y = self.watermark_position[1] + delta.y()
            
            # 限制在预览区域内（使用显示坐标系的边界框）
            if self.watermark_bbox is not None:
                # watermark_bbox 已经是显示坐标系的边界框
                scaled_width = self.watermark_bbox[2]
                scaled_height = self.watermark_bbox[3]
                # 仅允许在内容区域内移动
                off_x, off_y = self.content_offset
                cont_w, cont_h = self.content_size
                min_x = off_x
                max_x = off_x + max(0, cont_w - scaled_width)
                min_y = off_y
                max_y = off_y + max(0, cont_h - scaled_height)
                new_x = max(min_x, min(new_x, max_x))
                new_y = max(min_y, min(new_y, max_y))
            
            # 更新拖拽起始位置
            self.drag_start_pos = event.pos()
            
            # 发送位置变化信号（转为内容坐标系）
            off_x, off_y = self.content_offset
            self.positionChanged.emit(new_x - off_x, new_y - off_y)
            
    def mouseReleaseEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton:
            self.dragging = False
            
    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            
    def dropEvent(self, event: QDropEvent):
        urls = event.mimeData().urls()
        paths = []
        for url in urls:
            path = url.toLocalFile()
            if os.path.isdir(path):
                # 如果是文件夹，递归搜索图片
                for root, _, files in os.walk(path):
                    for f in files:
                        if f.lower().endswith(('.jpg', '.jpeg', '.png', '.bmp', '.tiff', '.tif')):
                            paths.append(os.path.join(root, f))
            elif os.path.isfile(path) and path.lower().endswith(('.jpg', '.jpeg', '.png', '.bmp', '.tiff', '.tif')):
                paths.append(path)
        self.filesDropped.emit(paths)
            
    def isPointInWatermark(self, point: QPoint):
        """检查点是否在水印区域内"""
        if self.watermark_bbox is None or self.watermark_position is None:
            return False
            
        x, y = point.x(), point.y()
        bbox_x, bbox_y, bbox_w, bbox_h = self.watermark_bbox
        
        # 使用当前水印位置而不是边界框位置
        current_x, current_y = self.watermark_position
        
        # 直接使用边界框尺寸（显示坐标系），考虑内容偏移
        scaled_width = bbox_w
        scaled_height = bbox_h
        return (current_x <= x <= current_x + scaled_width and 
                current_y <= y <= current_y + scaled_height)

class DraggableListWidget(QListWidget):
    filesDropped = pyqtSignal(list)

    def __init__(self):
        super().__init__()
        self.setAcceptDrops(True)
        self.setDragDropMode(QAbstractItemView.NoDragDrop)
        self.setSelectionMode(QAbstractItemView.ExtendedSelection)

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent):
        urls = event.mimeData().urls()
        paths = []
        for url in urls:
            path = url.toLocalFile()
            if os.path.isdir(path):
                for root, _, files in os.walk(path):
                    for f in files:
                        if f.lower().endswith(('.jpg', '.jpeg', '.png', '.bmp', '.tiff', '.tif')):
                            paths.append(os.path.join(root, f))
            elif os.path.isfile(path) and path.lower().endswith(('.jpg', '.jpeg', '.png', '.bmp', '.tiff', '.tif')):
                paths.append(path)
        self.filesDropped.emit(paths)

class WatermarkUI(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Photo Watermark 2 - MVP")
        self.resize(1300, 800)
        self.engine = WatermarkEngine()
        self.current_image_path = None
        self.image_paths = []

        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)

        # ========== 左侧：图片列表 + 导入区 ==========
        # 使用一个左侧面板，将列表放在上方，导入按钮放在下方，保证两部分能占满左侧区域
        left_panel = QWidget()
        left_panel_layout = QVBoxLayout(left_panel)

        self.list_widget = DraggableListWidget()
        self.list_widget.setIconSize(QSize(80, 80))
        self.list_widget.filesDropped.connect(self.add_image_paths)
        self.list_widget.setMinimumWidth(200)
        # 使列表在垂直方向上可扩展以占满可用空间
        self.list_widget.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)
        left_panel_layout.addWidget(self.list_widget, 1)

        # 底部导入控件区域（放在列表下方）
        import_controls = QWidget()
        import_layout = QHBoxLayout(import_controls)
        import_layout.setContentsMargins(0, 0, 0, 0)
        import_layout.setSpacing(6)
        import_btn = QPushButton("导入图片")
        import_btn.clicked.connect(self.import_images)
        import_folder_btn = QPushButton("导入文件夹")
        import_folder_btn.clicked.connect(self.import_folder)
        import_layout.addWidget(import_btn)
        import_layout.addWidget(import_folder_btn)

        left_panel_layout.addWidget(import_controls)
        main_layout.addWidget(left_panel, 1)

        # ========== 右侧：中间预览 + 右侧配置 ==========
        right_widget = QWidget()
        right_layout = QHBoxLayout(right_widget)

        # --- 中间：预览区 ---
        self.preview_label = DraggablePreviewLabel()
        self.preview_label.setText("请选择图片")
        self.preview_label.setAlignment(Qt.AlignCenter)
        self.preview_label.setMinimumHeight(400)
        # 标记为 preview_label，以便深色样式生效，并设置提示文字为白色
        self.preview_label.setObjectName("preview_label")
        self.preview_label.setStyleSheet("QLabel#preview_label { background-color: #1e1e1e; color: white; border: 1px solid #2a2a2a; }")
        self.preview_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.preview_label.setScaledContents(False)
        self.preview_label.positionChanged.connect(self.on_drag_position_changed)
        self.preview_label.filesDropped.connect(self.add_image_paths)
        right_layout.addWidget(self.preview_label, 2)

        # --- 右侧：配置区（两列）---
        config_splitter = QSplitter(Qt.Vertical)
        config_splitter.setSizes([300, 300])

        # 左列：水印设置
        left_config = QWidget()
        left_layout = QVBoxLayout(left_config)

        text_group = QGroupBox("文本水印")
        text_layout = QVBoxLayout()
        # 将标签和输入放在同一行以节省空间
        line_h = QHBoxLayout()
        line_h.addWidget(QLabel("水印文字："))
        self.text_input = QLineEdit("© Your Name")
        self.text_input.textChanged.connect(self.on_text_changed)
        line_h.addWidget(self.text_input)
        text_layout.addLayout(line_h)

        self.opacity_slider = QSlider(Qt.Horizontal)
        self.opacity_slider.setRange(0, 100)
        self.opacity_slider.setValue(70)
        self.opacity_slider.valueChanged.connect(self.on_opacity_changed)
        text_layout.addWidget(QLabel("透明度："))
        text_layout.addWidget(self.opacity_slider)

        # 将字体控件直接内嵌到文本组中（取消单独的字体设置窗口）
        font_layout = QGridLayout()
        font_layout.addWidget(QLabel("字体："), 0, 0)
        self.font_combo = QFontComboBox()
        self.font_combo.currentFontChanged.connect(self.on_font_changed)
        font_layout.addWidget(self.font_combo, 0, 1)
        font_layout.addWidget(QLabel("字号："), 1, 0)
        self.font_size = QSpinBox()
        self.font_size.setRange(8, 200)
        self.font_size.setValue(40)
        self.font_size.valueChanged.connect(self.on_font_size_changed)
        font_layout.addWidget(self.font_size, 1, 1)
        self.bold_check = QCheckBox("粗体")
        self.bold_check.stateChanged.connect(self.on_bold_changed)
        font_layout.addWidget(self.bold_check, 2, 0)
        self.italic_check = QCheckBox("斜体")
        self.italic_check.stateChanged.connect(self.on_italic_changed)
        font_layout.addWidget(self.italic_check, 2, 1)
        text_layout.addLayout(font_layout)

        # 颜色设置
        color_layout = QHBoxLayout()
        color_layout.addWidget(QLabel("颜色："))
        self.color_button = QPushButton()
        self.color_button.setFixedSize(30, 30)
        self.color_button.setStyleSheet("background-color: black;")
        self.color_button.clicked.connect(self.choose_color)
        color_layout.addWidget(self.color_button)
        color_layout.addStretch()
        text_layout.addLayout(color_layout)

        pos_group = QGroupBox("位置（九宫格）")
        pos_grid = QGridLayout()
        self.pos_buttons = {}
        # 使用中文标签并将按钮改为小矩形
        positions = [
            ("top-left", 0, 0, "左上"), ("top-center", 0, 1, "上"), ("top-right", 0, 2, "右上"),
            ("middle-left", 1, 0, "左"), ("center", 1, 1, "居中"), ("middle-right", 1, 2, "右"),
            ("bottom-left", 2, 0, "左下"), ("bottom-center", 2, 1, "下"), ("bottom-right", 2, 2, "右下"),
        ]
        for name, row, col, label in positions:
            btn = QPushButton(label)
            # 小矩形，确保文本可见且紧凑
            btn.setFixedSize(56, 28)
            btn.setCheckable(True)
            btn.clicked.connect(lambda _, n=name: self.set_position(n))
            self.pos_buttons[name] = btn
            pos_grid.addWidget(btn, row, col)
        # 使用样式高亮居中按钮
        self.pos_buttons["center"].setStyleSheet("background-color: lightblue; border-radius:4px;")
        pos_group.setLayout(pos_grid)
        text_layout.addWidget(pos_group)
        text_group.setLayout(text_layout)
        left_layout.addWidget(text_group)

        # 图片水印设置
        image_group = QGroupBox("图片水印")
        image_layout = QVBoxLayout()
        self.image_enable_check = QCheckBox("启用图片水印")
        self.image_enable_check.stateChanged.connect(self.on_image_enable_changed)
        image_layout.addWidget(self.image_enable_check)

        h = QHBoxLayout()
        self.image_path_edit = QLineEdit()
        choose_img_btn = QPushButton("选择图片水印")
        choose_img_btn.clicked.connect(self.choose_image_watermark)
        h.addWidget(self.image_path_edit)
        h.addWidget(choose_img_btn)
        image_layout.addLayout(h)

        scale_h = QHBoxLayout()
        scale_h.addWidget(QLabel("缩放(%)："))
        self.image_scale_spin = QSpinBox()
        self.image_scale_spin.setRange(1, 1000)
        self.image_scale_spin.setValue(100)
        self.image_scale_spin.valueChanged.connect(self.on_image_scale_changed)
        scale_h.addWidget(self.image_scale_spin)
        image_layout.addLayout(scale_h)

        size_h = QHBoxLayout()
        size_h.addWidget(QLabel("宽(px)："))
        self.image_width_edit = QLineEdit()
        self.image_width_edit.setPlaceholderText("可选")
        size_h.addWidget(self.image_width_edit)
        size_h.addWidget(QLabel("高(px)："))
        self.image_height_edit = QLineEdit()
        self.image_height_edit.setPlaceholderText("可选")
        size_h.addWidget(self.image_height_edit)
        image_layout.addLayout(size_h)

        op_h = QHBoxLayout()
        op_h.addWidget(QLabel("图片透明度："))
        self.image_opacity_slider = QSlider(Qt.Horizontal)
        self.image_opacity_slider.setRange(0, 100)
        self.image_opacity_slider.setValue(100)
        self.image_opacity_slider.valueChanged.connect(self.on_image_opacity_changed)
        op_h.addWidget(self.image_opacity_slider)
        image_layout.addLayout(op_h)

        image_group.setLayout(image_layout)
        left_layout.addWidget(image_group)
        left_layout.addStretch()

        # 右列：模板 + 导出 + 按钮
        right_config = QWidget()
        right_layout_inner = QVBoxLayout(right_config)

        # 模板
        template_group = QGroupBox("水印模板")
        template_layout = QHBoxLayout()
        self.template_combo = QComboBox()
        self.template_combo.addItems(TemplateManager.list_templates())
        load_btn = QPushButton("加载")
        load_btn.clicked.connect(self.load_template)
        save_btn = QPushButton("保存")
        save_btn.clicked.connect(self.save_template_dialog)
        template_layout.addWidget(self.template_combo)
        template_layout.addWidget(load_btn)
        template_layout.addWidget(save_btn)
        template_group.setLayout(template_layout)
        right_layout_inner.addWidget(template_group)

        # 导出设置
        export_group = QGroupBox("导出设置")
        export_layout = QVBoxLayout()

        self.output_dir = QLineEdit()
        browse_btn = QPushButton("选择输出目录")
        browse_btn.clicked.connect(self.select_output_dir)
        export_layout.addWidget(QLabel("输出目录："))
        export_layout.addWidget(self.output_dir)
        export_layout.addWidget(browse_btn)

        self.radio_original = QRadioButton("保留原文件名")
        self.radio_prefix = QRadioButton("添加前缀")
        self.radio_suffix = QRadioButton("添加后缀")
        self.radio_original.setChecked(True)
        self.prefix_edit = QLineEdit("wm_")
        self.suffix_edit = QLineEdit("_watermarked")
        self.prefix_edit.setEnabled(False)
        self.suffix_edit.setEnabled(False)

        def toggle_edits():
            self.prefix_edit.setEnabled(self.radio_prefix.isChecked())
            self.suffix_edit.setEnabled(self.radio_suffix.isChecked())
        self.radio_prefix.toggled.connect(toggle_edits)
        self.radio_suffix.toggled.connect(toggle_edits)

        export_layout.addWidget(self.radio_original)
        export_layout.addWidget(self.radio_prefix)
        export_layout.addWidget(self.prefix_edit)
        export_layout.addWidget(self.radio_suffix)
        export_layout.addWidget(self.suffix_edit)
        export_group.setLayout(export_layout)
        right_layout_inner.addWidget(export_group)

        # 操作按钮（仅保留导出相关按钮；导入按钮已移动到左侧）
        btn_layout = QHBoxLayout()
        export_btn = QPushButton("导出带水印图片")
        export_btn.clicked.connect(self.export_images)
        export_as_btn = QPushButton("导出为…")
        export_as_btn.clicked.connect(self.export_as_dialog)
        btn_layout.addWidget(export_as_btn)
        btn_layout.addWidget(export_btn)
        right_layout_inner.addLayout(btn_layout)

        right_layout_inner.addStretch()

        config_splitter.addWidget(left_config)
        config_splitter.addWidget(right_config)

        # 把配置区域放入可滚动容器，避免内容太多时挤压
        from PyQt5.QtWidgets import QScrollArea
        config_container = QScrollArea()
        config_container.setWidgetResizable(True)
        inner = QWidget()
        config_container_layout = QVBoxLayout(inner)
        config_container_layout.setContentsMargins(6,6,6,6)
        config_container_layout.addWidget(config_splitter)
        inner.setLayout(config_container_layout)
        config_container.setWidget(inner)
        config_container.setMinimumWidth(360)
        right_layout.addWidget(config_container, 1)

        main_layout.addWidget(right_widget, 4)

        self.list_widget.itemSelectionChanged.connect(self.on_image_selected)
        self.list_widget.setContextMenuPolicy(Qt.CustomContextMenu)
        self.list_widget.customContextMenuRequested.connect(self.show_context_menu)
        # Apply modern visual style
        self.apply_styles()

    def find_font_path_for_family(self, family: str) -> str:
        system = platform.system()
        candidates = []
        if system == "Windows":
            candidates = glob.glob(r"C:/Windows/Fonts/*.*")
        elif system == "Darwin":
            candidates = glob.glob("/System/Library/Fonts/*.*") + glob.glob("/Library/Fonts/*.*")
        else:
            candidates = glob.glob("/usr/share/fonts/**/**/*.*", recursive=True) + glob.glob("/usr/local/share/fonts/**/**/*.*", recursive=True)
        family_low = family.lower()
        for p in candidates:
            base = os.path.basename(p).lower()
            if any(base.endswith(ext) for ext in [".ttf", ".otf", ".ttc"]):
                if family_low in base:
                    return p
        return None

    def apply_styles(self):
        """Apply a modern, flat style to the whole UI."""
        # VSCode-like dark theme
        style = """
        QMainWindow, QWidget { background-color: #1e1e1e; color: #d4d4d4; font-family: "Segoe UI", "Helvetica Neue", Arial; }
        QGroupBox { background: #252526; border: 1px solid #2a2d2f; border-radius: 6px; margin-top: 12px; padding-top: 6px; }
        QGroupBox::title { subcontrol-origin: margin; subcontrol-position: top left; left: 8px; padding: 0 6px; color: #d4d4d4; font-weight: 600; }
        QPushButton { background-color: #0e639c; color: white; border: none; padding: 6px 10px; border-radius: 6px; }
        QPushButton:hover { background-color: #1177bb; }
        QPushButton:pressed { background-color: #075a86; }
        QPushButton[flat="true"] { background: transparent; color: #0e639c; }
        QLineEdit, QSpinBox, QComboBox { background: #1e1e1e; border: 1px solid #3c3c3c; border-radius: 6px; padding: 6px; color: #d4d4d4; }
        QLineEdit:disabled, QSpinBox:disabled { background: #2a2a2a; color: #8e8e8e; }
        QListWidget { background: #252526; border: 1px solid #2a2d2f; border-radius: 6px; color: #d4d4d4; }
        QLabel { color: #d4d4d4; }
        QScrollArea { background: transparent; }
        QSlider::groove:horizontal { height: 8px; background: #2a2a2a; border-radius: 4px; }
        QSlider::handle:horizontal { background: #0e639c; border-radius: 8px; width: 14px; margin: -4px 0; }
        QToolTip { background-color: #2d89ef; color: white; border: none; }
        /* 九宫格按钮样式（更紧凑的小矩形） */
        QPushButton:checked { background-color: #0e639c; color: white; }
        QPushButton[checkable="true"] { background-color: #2a2a2a; color: #d4d4d4; border: 1px solid #3c3c3c; border-radius: 4px; padding: 2px 6px; }
        QPushButton[checkable="true"]:hover { background-color: #333333; }
        /* 侧边栏缩略图样式 */
        QListWidget::item { padding: 6px; }
        /* 预览区样式：深色背景且边框更柔和 */
        QLabel { background-color: #1e1e1e; }
        QLabel#preview_label { background-color: #1e1e1e; border: 1px solid #2a2a2a; }
        """
        self.setStyleSheet(style)

    def guess_family_from_path(self, font_path: str) -> str:
        if not font_path:
            return ""
        base = os.path.basename(font_path)
        name = os.path.splitext(base)[0]
        return name

    def show_context_menu(self, position):
        """显示右键菜单"""
        item = self.list_widget.itemAt(position)
        if item:
            menu = QMenu(self)
            
            # 添加菜单项
            remove_action = menu.addAction("删除")
            remove_action.triggered.connect(self.remove_selected_images)
            
            clear_action = menu.addAction("清空列表")
            clear_action.triggered.connect(self.clear_image_list)
            
            menu.exec_(self.list_widget.mapToGlobal(position))
    
    def remove_selected_images(self):
        """删除选中的图片"""
        selected_items = self.list_widget.selectedItems()
        if selected_items:
            for item in selected_items:
                row = self.list_widget.row(item)
                if 0 <= row < len(self.image_paths):
                    del self.image_paths[row]
                self.list_widget.takeItem(row)
            
            # 更新预览
            if self.image_paths:
                self.list_widget.setCurrentRow(0)
                self.current_image_path = self.image_paths[0]
                self.update_preview()
            else:
                self.current_image_path = None
                self.preview_label.setText("请选择图片")
    
    def clear_image_list(self):
        """清空图片列表"""
        reply = QMessageBox.question(self, "确认", "确定要清空所有图片吗？", 
                                   QMessageBox.Yes | QMessageBox.No)
        if reply == QMessageBox.Yes:
            self.image_paths.clear()
            self.list_widget.clear()
            self.current_image_path = None
            self.preview_label.setText("请选择图片")

    def add_image_paths(self, paths: list):
        for p in paths:
            if p not in self.image_paths:
                self.image_paths.append(p)
                item = QListWidgetItem()
                item.setText(os.path.basename(p))
                item.setToolTip(p)
                thumb = self.get_thumbnail(p)
                item.setIcon(thumb)
                self.list_widget.addItem(item)
        # 新增代码：如果有图片添加，自动选择第一张并展示
        if self.image_paths:
            self.list_widget.setCurrentRow(0)
            self.current_image_path = self.image_paths[0]
            self.update_preview()

    def get_thumbnail(self, path: str) -> QIcon:
        img = Image.open(path)
        img.thumbnail((80, 80))
        if img.mode != "RGBA":
            img = img.convert("RGBA")
        return QIcon(pil_to_qpixmap(img))

    def import_images(self):
        files, _ = QFileDialog.getOpenFileNames(
            self, "选择图片", "", "Images (*.jpg *.jpeg *.png *.bmp *.tiff *.tif)"
        )
        self.add_image_paths(files)

    def import_folder(self):
        """导入文件夹中的所有图片"""
        folder = QFileDialog.getExistingDirectory(self, "选择图片文件夹")
        if folder:
            # 递归搜索文件夹中的所有图片
            image_files = []
            for root, _, files in os.walk(folder):
                for file in files:
                    if file.lower().endswith(('.jpg', '.jpeg', '.png', '.bmp', '.tiff', '.tif')):
                        image_files.append(os.path.join(root, file))
            
            if image_files:
                self.add_image_paths(image_files)
                QMessageBox.information(self, "导入完成", f"成功导入 {len(image_files)} 张图片")
            else:
                QMessageBox.warning(self, "提示", "所选文件夹中没有找到支持的图片文件")

    def select_output_dir(self):
        folder = QFileDialog.getExistingDirectory(self, "选择输出目录")
        if folder:
            # 检查是否与原图文件夹相同
            if self.image_paths:
                first_input_dir = os.path.dirname(self.image_paths[0])
                if os.path.normpath(folder) == os.path.normpath(first_input_dir):
                    QMessageBox.warning(
                        self, "警告",
                        "为避免覆盖原图，不能选择与原图相同的文件夹作为输出目录。"
                    )
                    return  # 不设置输出目录
            self.output_dir.setText(folder)

    def on_image_selected(self):
        items = self.list_widget.selectedItems()
        if items:
            row = self.list_widget.row(items[0])
            self.current_image_path = self.image_paths[row]
            self.update_preview()

    def update_preview(self):
        if not self.current_image_path:
            self.preview_label.setText("请选择图片")
            return
        try:
            # 先同步图片水印设置（以便预览能显示）
            if self.image_enable_check.isChecked() and self.image_path_edit.text().strip():
                self.engine.set_image_watermark(self.image_path_edit.text().strip())
                w = int(self.image_width_edit.text()) if self.image_width_edit.text().strip().isdigit() else None
                h = int(self.image_height_edit.text()) if self.image_height_edit.text().strip().isdigit() else None
                if w and h:
                    self.engine.set_image_size((w, h))
                else:
                    self.engine.set_image_size(None)
                    self.engine.set_image_scale_percent(self.image_scale_spin.value())
                self.engine.set_image_opacity_percent(self.image_opacity_slider.value())
            else:
                self.engine.set_image_watermark(None)
            
            preview_img, watermark_bbox, original_size = self.engine.get_preview_image(self.current_image_path)
            pixmap = pil_to_qpixmap(preview_img)
            # 计算在label中的显示区域（保持比例的居中显示）
            label_w = self.preview_label.width()
            label_h = self.preview_label.height()
            img_w = pixmap.width()
            img_h = pixmap.height()
            if img_w == 0 or img_h == 0:
                return
            scale = min(label_w / img_w, label_h / img_h)
            disp_w = int(img_w * scale)
            disp_h = int(img_h * scale)
            off_x = (label_w - disp_w) // 2
            off_y = (label_h - disp_h) // 2
            scaled_pixmap = pixmap.scaled(disp_w, disp_h, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
            # 使用样式在label中绘制不改变label尺寸
            painter_pixmap = QPixmap(self.preview_label.size())
            painter_pixmap.fill(Qt.transparent)
            painter = QPainter(painter_pixmap)
            painter.fillRect(self.preview_label.rect(), Qt.transparent)
            painter.drawPixmap(off_x, off_y, scaled_pixmap)
            painter.end()
            self.preview_label.setPixmap(painter_pixmap)
            # 设置显示区域信息
            self.preview_label.setDisplayInfo((disp_w, disp_h), (off_x, off_y))
            # 将预览坐标系的水印框映射到显示坐标（同一比例scale）
            scaled_bbox = (
                off_x + int(watermark_bbox[0] * scale),
                off_y + int(watermark_bbox[1] * scale),
                int(watermark_bbox[2] * scale),
                int(watermark_bbox[3] * scale)
            )
            self.preview_label.setImageInfo(original_size, (disp_w, disp_h), scaled_bbox)
            self.preview_label.setWatermarkPosition((scaled_bbox[0], scaled_bbox[1]))
            
        except Exception as e:
            self.preview_label.setText(f"预览失败: {str(e)}")

    def on_drag_position_changed(self, x, y):
        """处理拖拽位置变化"""
        if self.current_image_path:
            # 获取当前预览信息
            preview_img, watermark_bbox, original_size = self.engine.get_preview_image(self.current_image_path)
            # x, y 为内容坐标（显示区域左上为0,0）
            # 转为预览图像坐标
            # 复用 update_preview 中的当前缩放系数
            label_w = self.preview_label.width()
            label_h = self.preview_label.height()
            img_w = preview_img.size[0]
            img_h = preview_img.size[1]
            scale = min(label_w / img_w, label_h / img_h)
            if scale == 0:
                return
            preview_x = int(x / scale)
            preview_y = int(y / scale)
            # 设置新的预览位置
            self.engine.set_preview_position(preview_x, preview_y, preview_img.size, original_size)
            
            # 清除九宫格选择
            for btn in self.pos_buttons.values():
                btn.setStyleSheet("")
            
            # 更新预览
            self.update_preview()

    def on_text_changed(self, text):
        self.engine.set_text(text)
        self.update_preview()

    def on_opacity_changed(self, value):
        self.engine.set_opacity(value)
        self.update_preview()
        
    def on_font_changed(self, font):
        try:
            font_family = font.family()
            # 尝试在系统字体目录里找到匹配字体文件
            font_path = self.find_font_path_for_family(font_family)
            self.engine.set_font(font_path)
            self.update_preview()
        except Exception as e:
            print(f"字体加载错误: {e}")
            self.engine.set_font(None)
            self.update_preview()
        
    def on_font_size_changed(self, size):
        self.engine.set_font_size(size)
        self.update_preview()
        
    def on_bold_changed(self, state):
        # 注意：Pillow 的字体处理有限，这里只是设置标志
        # 实际渲染需要字体文件支持粗体
        self.engine.set_bold(state == Qt.Checked)
        self.update_preview()
        
    def on_italic_changed(self, state):
        # 注意：Pillow 的字体处理有限，这里只是设置标志
        # 实际渲染需要字体文件支持斜体
        self.engine.set_italic(state == Qt.Checked)
        self.update_preview()

    # ---- image watermark handlers ----
    def on_image_enable_changed(self, state):
        if state == Qt.Checked:
            path = self.image_path_edit.text().strip()
            if path:
                self.engine.set_image_watermark(path)
        else:
            self.engine.set_image_watermark(None)
        self.update_preview()

    def choose_image_watermark(self):
        path, _ = QFileDialog.getOpenFileName(self, "选择图片水印", "", "Images (*.png *.jpg *.jpeg *.bmp)" )
        if path:
            self.image_path_edit.setText(path)
            self.engine.set_image_watermark(path)
            # 更新缩放/size UI（保持现有值）
            self.update_preview()

    def on_image_scale_changed(self, val):
        # 使用百分比缩放（相对于水印自身）
        self.engine.set_image_scale_percent(val)
        # 清理显式宽高输入，优先使用百分比
        # 不自动清空控件，只有在导出时会读取
        self.update_preview()

    def on_image_opacity_changed(self, val):
        self.engine.set_image_opacity_percent(val)
        self.update_preview()
        
    def choose_color(self):
        color = QColorDialog.getColor()
        if color.isValid():
            self.color_button.setStyleSheet(f"background-color: {color.name()};")
            self.engine.set_color((color.red(), color.green(), color.blue()))
            self.update_preview()

    def set_position(self, pos: str):
        for btn in self.pos_buttons.values():
            btn.setStyleSheet("")
        self.pos_buttons[pos].setStyleSheet("background-color: lightblue;")
        self.engine.set_position(pos)
        self.update_preview()

    def save_template_dialog(self):
        name, ok = QInputDialog.getText(self, "保存模板", "模板名称：")
        if ok and name.strip():
            # 使用引擎当前生效的字体路径保存
            font_path = self.engine.font_path
            
            config = {
                "text": self.engine.text,
                "opacity": self.opacity_slider.value(),
                "position": self.engine.position,
                "font_path": font_path,
                "font_size": self.engine.font_size,
                "bold": self.engine.bold,
                "italic": self.engine.italic,
                "color": self.engine.color
            }
            try:
                TemplateManager.save_template(name.strip(), config)
                self.template_combo.clear()
                self.template_combo.addItems(TemplateManager.list_templates())
            except Exception as e:
                QMessageBox.critical(self, "错误", str(e))

    def load_template(self):
        name = self.template_combo.currentText()
        if not name:
            return
        try:
            config = TemplateManager.load_template(name)
            self.engine.set_text(config["text"])
            self.engine.set_opacity(config["opacity"])
            self.engine.set_position(config["position"])
            self.engine.set_font(config.get("font_path", None))
            self.engine.set_font_size(config.get("font_size", 40))
            self.engine.set_bold(config.get("bold", False))
            self.engine.set_italic(config.get("italic", False))
            self.engine.set_color(config.get("color", (0, 0, 0)))
            
            # Update UI elements
            self.text_input.setText(config["text"])
            self.opacity_slider.setValue(config["opacity"])
            self.font_size.setValue(config.get("font_size", 40))
            self.bold_check.setChecked(config.get("bold", False))
            self.italic_check.setChecked(config.get("italic", False))
            
            color = config.get("color", (0, 0, 0))
            self.color_button.setStyleSheet(f"background-color: rgb({color[0]}, {color[1]}, {color[2]});")
            
            # 尝试设置字体：优先用保存的路径反推family，否则用路径名模糊匹配
            if "font_path" in config and config["font_path"]:
                family_guess = self.guess_family_from_path(config["font_path"]) or ""
                if family_guess:
                    self.font_combo.setCurrentText(family_guess)
                else:
                    # 尝试通过family名匹配系统字体文件
                    fam = self.guess_family_from_path(config["font_path"]) or ""
                    matched = self.find_font_path_for_family(fam)
                    if matched:
                        self.engine.set_font(matched)
            
            for btn in self.pos_buttons.values():
                btn.setStyleSheet("")
            if isinstance(config["position"], str) and config["position"] in self.pos_buttons:
                self.pos_buttons[config["position"]].setStyleSheet("background-color: lightblue;")
            self.update_preview()
        except Exception as e:
            QMessageBox.critical(self, "加载失败", str(e))

    def export_images(self):
        if not self.image_paths:
            QMessageBox.warning(self, "提示", "请先导入图片")
            return
        out_dir = self.output_dir.text().strip()
        if not out_dir:
            QMessageBox.warning(self, "提示", "请选择输出目录")
            return

        # 再次检查输出目录是否与原图文件夹相同
        first_input_dir = os.path.dirname(self.image_paths[0])
        if os.path.normpath(out_dir) == os.path.normpath(first_input_dir):
            QMessageBox.warning(
                self, "错误",
                "输出目录不能与原图文件夹相同，请选择其他目录。"
            )
            return

        if self.radio_prefix.isChecked():
            prefix, suffix = self.prefix_edit.text(), ""
        elif self.radio_suffix.isChecked():
            prefix, suffix = "", self.suffix_edit.text()
        else:
            prefix, suffix = "", ""

        try:
            for path in self.image_paths:
                # 在导出前，根据UI同步图片水印设置到engine
                if self.image_enable_check.isChecked() and self.image_path_edit.text().strip():
                    self.engine.set_image_watermark(self.image_path_edit.text().strip())
                    # 读取显式宽高（优先）
                    w = int(self.image_width_edit.text()) if self.image_width_edit.text().strip().isdigit() else None
                    h = int(self.image_height_edit.text()) if self.image_height_edit.text().strip().isdigit() else None
                    if w and h:
                        self.engine.set_image_size((w, h))
                    else:
                        self.engine.set_image_size(None)
                        self.engine.set_image_scale_percent(self.image_scale_spin.value())
                    self.engine.set_image_opacity_percent(self.image_opacity_slider.value())
                else:
                    self.engine.set_image_watermark(None)

                base = os.path.basename(path)
                name, ext = os.path.splitext(base)
                new_name = f"{prefix}{name}{suffix}{ext}"
                out_path = os.path.join(out_dir, new_name)
                self.engine.apply_watermark(path, out_path)
            QMessageBox.information(self, "完成", f"成功导出 {len(self.image_paths)} 张图片！")
        except Exception as e:
            QMessageBox.critical(self, "导出失败", str(e))

    def export_as_dialog(self):
        """弹出导出对话框，选择格式、质量和缩放"""
        if not self.image_paths:
            QMessageBox.warning(self, "提示", "请先导入图片")
            return
        # 构建对话框
        dlg = QWidget(self, Qt.Dialog)
        dlg.setWindowTitle("导出为")
        v = QVBoxLayout(dlg)
        # 格式选择
        fmt_group = QGroupBox("格式")
        fmt_layout = QHBoxLayout()
        fmt_combo = QComboBox()
        fmt_combo.addItems(["JPEG", "PNG"])
        fmt_layout.addWidget(QLabel("输出格式："))
        fmt_layout.addWidget(fmt_combo)
        fmt_group.setLayout(fmt_layout)
        v.addWidget(fmt_group)
        # JPEG质量
        quality_group = QGroupBox("JPEG 质量")
        quality_layout = QHBoxLayout()
        quality_slider = QSlider(Qt.Horizontal)
        quality_slider.setRange(0, 100)
        quality_slider.setValue(90)
        quality_label = QLabel("90")
        quality_slider.valueChanged.connect(lambda val: quality_label.setText(str(val)))
        quality_layout.addWidget(QLabel("质量："))
        quality_layout.addWidget(quality_slider)
        quality_layout.addWidget(quality_label)
        quality_group.setLayout(quality_layout)
        v.addWidget(quality_group)
        # 缩放设置
        scale_group = QGroupBox("缩放")
        grid = QGridLayout()
        width_input = QLineEdit()
        height_input = QLineEdit()
        percent_input = QSpinBox()
        percent_input.setRange(1, 1000)
        percent_input.setValue(100)
        grid.addWidget(QLabel("按宽度像素："), 0, 0)
        grid.addWidget(width_input, 0, 1)
        grid.addWidget(QLabel("按高度像素："), 1, 0)
        grid.addWidget(height_input, 1, 1)
        grid.addWidget(QLabel("按百分比："), 2, 0)
        grid.addWidget(percent_input, 2, 1)
        tip = QLabel("留空表示不按该项缩放；仅填宽或高将等比缩放。若填写百分比，将优先生效。")
        tip.setWordWrap(True)
        grid.addWidget(tip, 3, 0, 1, 2)
        scale_group.setLayout(grid)
        v.addWidget(scale_group)
        # 输出目录
        out_layout = QHBoxLayout()
        out_dir_edit = QLineEdit(self.output_dir.text())
        out_btn = QPushButton("选择输出目录")
        def pick_out():
            folder = QFileDialog.getExistingDirectory(self, "选择输出目录")
            if folder:
                out_dir_edit.setText(folder)
        out_btn.clicked.connect(pick_out)
        out_layout.addWidget(QLabel("输出目录："))
        out_layout.addWidget(out_dir_edit)
        out_layout.addWidget(out_btn)
        v.addLayout(out_layout)
        # 确认取消
        btns = QHBoxLayout()
        ok = QPushButton("导出")
        cancel = QPushButton("取消")
        btns.addStretch()
        btns.addWidget(ok)
        btns.addWidget(cancel)
        v.addLayout(btns)

        # 交互逻辑
        def on_ok():
            out_dir = out_dir_edit.text().strip()
            if not out_dir:
                QMessageBox.warning(self, "提示", "请选择输出目录")
                return
            fmt = fmt_combo.currentText()
            quality = quality_slider.value() if fmt == "JPEG" else None
            # 解析缩放
            resize_tuple = None
            if percent_input.value() != 100:
                pct = percent_input.value() / 100.0
                # 按百分比：对每张依据其原始尺寸
                resize_tuple = (None, None)  # 占位，在逐张时计算
            elif width_input.text().strip() or height_input.text().strip():
                w = int(width_input.text()) if width_input.text().strip().isdigit() else None
                h = int(height_input.text()) if height_input.text().strip().isdigit() else None
                resize_tuple = (w, h)

            try:
                for path in self.image_paths:
                    # 在每张图片导出前同步图片水印设置
                    if self.image_enable_check.isChecked() and self.image_path_edit.text().strip():
                        self.engine.set_image_watermark(self.image_path_edit.text().strip())
                        w = int(self.image_width_edit.text()) if self.image_width_edit.text().strip().isdigit() else None
                        h = int(self.image_height_edit.text()) if self.image_height_edit.text().strip().isdigit() else None
                        if w and h:
                            self.engine.set_image_size((w, h))
                        else:
                            self.engine.set_image_size(None)
                            self.engine.set_image_scale_percent(self.image_scale_spin.value())
                        self.engine.set_image_opacity_percent(self.image_opacity_slider.value())
                    else:
                        self.engine.set_image_watermark(None)

                    base = os.path.basename(path)
                    name, _ext = os.path.splitext(base)
                    ext = '.jpg' if fmt == 'JPEG' else '.png'
                    out_path = os.path.join(out_dir, f"{name}{ext}")
                    # 计算百分比缩放
                    final_resize = resize_tuple
                    if resize_tuple == (None, None) or (resize_tuple and resize_tuple[0] is None and resize_tuple[1] is None):
                        # 百分比
                        with Image.open(path) as _img:
                            tw = max(1, int(_img.width * (percent_input.value()/100.0)))
                            th = max(1, int(_img.height * (percent_input.value()/100.0)))
                            final_resize = (tw, th)
                    self.engine.apply_watermark(path, out_path, output_format=fmt, quality=quality, resize=final_resize)
                QMessageBox.information(self, "完成", f"成功导出 {len(self.image_paths)} 张图片！")
            except Exception as e:
                QMessageBox.critical(self, "导出失败", str(e))
            finally:
                dlg.close()

        ok.clicked.connect(on_ok)
        cancel.clicked.connect(dlg.close)
        dlg.setMinimumWidth(520)
        dlg.show()