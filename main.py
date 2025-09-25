# main.py
import os
import json
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from PIL import Image, ImageTk
from watermark_engine import add_text_watermark

CONFIG_FILE = "config.json"
TEMPLATE_DIR = "templates"

os.makedirs(TEMPLATE_DIR, exist_ok=True)

class WatermarkApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Photo Watermark 2 - MVP")
        self.root.geometry("1000x700")

        # 状态
        self.image_paths = []
        self.current_image_index = 0
        self.current_image_pil = None
        self.current_image_tk = None

        # 默认配置
        self.config = {
            "watermark_text": "© My Watermark",
            "opacity": 70,
            "position": "bottom-right",
            "custom_x": 0,
            "custom_y": 0,
            "output_dir": "",
            "naming_rule": "suffix",  # "original", "prefix", "suffix"
            "prefix": "wm_",
            "suffix": "_watermarked",
            "last_input_dir": os.path.expanduser("~"),
            "last_output_dir": os.path.expanduser("~"),
        }
        self.load_config() # 从 config.json 读取
        self.create_widgets()
        # 加载配置后，恢复定位模式（安全写法）
        saved_mode = self.config.get("position_mode")
        if saved_mode in ("preset", "custom"):
            self.position_mode.set(saved_mode)
        else:
            self.position_mode.set("preset")  # 默认 fallback

        self.on_position_mode_change()  # 立即更新 UI 状态（禁用/启用控件）

        self.update_preview()

    def create_widgets(self):
        # === 左侧：图片列表 ===
        list_frame = ttk.Frame(self.root)
        list_frame.pack(side=tk.LEFT, fill=tk.Y, padx=5, pady=5)

        ttk.Button(list_frame, text="导入图片", command=self.import_images).pack(pady=5)0
        ttk.Button(list_frame, text="导入文件夹", command=self.import_folder).pack(pady=5)
        ttk.Button(list_frame, text="删除选中图片", command=self.delete_selected_images).pack(pady=5)

        self.listbox = tk.Listbox(list_frame, width=30, height=30)
        self.listbox.pack(pady=5, fill=tk.Y, expand=True)
        self.listbox.bind('<<ListboxSelect>>', self.on_image_select)

        # === 中央：预览区 ===
        preview_frame = ttk.Frame(self.root)
        preview_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=5)

        self.preview_label = ttk.Label(preview_frame, text="预览区")
        self.preview_label.pack(expand=True)

        # === 右侧：水印设置 ===
        control_frame = ttk.Frame(self.root)
        control_frame.pack(side=tk.RIGHT, fill=tk.Y, padx=5, pady=5)

        # 文本水印
        ttk.Label(control_frame, text="水印文本:").pack(anchor=tk.W)
        self.text_var = tk.StringVar(value=self.config["watermark_text"])
        ttk.Entry(control_frame, textvariable=self.text_var, width=25).pack(pady=2)

        # 透明度
        ttk.Label(control_frame, text="透明度 (0-100):").pack(anchor=tk.W)
        self.opacity_var = tk.IntVar(value=self.config["opacity"])
        ttk.Scale(control_frame, from_=0, to=100, variable=self.opacity_var, orient=tk.HORIZONTAL).pack(fill=tk.X)

        # ====== 定位方式选择 ======
        ttk.Label(control_frame, text="定位方式:").pack(anchor=tk.W, pady=(10, 0))
        self.position_mode = tk.StringVar(value="preset")  # 默认使用预设

        mode_frame = ttk.Frame(control_frame)
        mode_frame.pack()
        ttk.Radiobutton(mode_frame, text="预设位置", variable=self.position_mode, value="preset",
                        command=self.on_position_mode_change).pack(side=tk.LEFT)
        ttk.Radiobutton(mode_frame, text="自定义坐标", variable=self.position_mode, value="custom",
                        command=self.on_position_mode_change).pack(side=tk.LEFT)

        # ====== 预设位置（九宫格） ======
        self.preset_frame = ttk.Frame(control_frame)
        self.preset_frame.pack(pady=5)
        ttk.Label(self.preset_frame, text="预设位置:").pack(anchor=tk.W)
        self.pos_var = tk.StringVar(value=self.config.get("position", "bottom-right"))
        positions = [
            "top-left", "top-center", "top-right",
            "middle-left", "center", "middle-right",
            "bottom-left", "bottom-center", "bottom-right"
        ]
        pos_grid = ttk.Frame(self.preset_frame)
        pos_grid.pack()
        for i, pos in enumerate(positions):
            ttk.Radiobutton(pos_grid, text="", variable=self.pos_var, value=pos,
                            command=self.update_preview).grid(row=i//3, column=i%3)

        # ====== 自定义坐标 ======
        self.custom_frame = ttk.Frame(control_frame)
        self.custom_frame.pack(pady=5)
        ttk.Label(self.custom_frame, text="自定义坐标 (X, Y):").pack(anchor=tk.W)
        coord_entry_frame = ttk.Frame(self.custom_frame)
        coord_entry_frame.pack()
        ttk.Label(coord_entry_frame, text="X:").pack(side=tk.LEFT)
        self.x_var = tk.IntVar(value=self.config.get("custom_x", 0))
        x_entry = ttk.Entry(coord_entry_frame, textvariable=self.x_var, width=6)
        x_entry.pack(side=tk.LEFT, padx=2)
        ttk.Label(coord_entry_frame, text="Y:").pack(side=tk.LEFT)
        self.y_var = tk.IntVar(value=self.config.get("custom_y", 0))
        y_entry = ttk.Entry(coord_entry_frame, textvariable=self.y_var, width=6)
        y_entry.pack(side=tk.LEFT, padx=2)
        # 绑定回车或修改后自动预览（可选）
        x_entry.bind("<KeyRelease>", lambda e: self.update_preview())
        y_entry.bind("<KeyRelease>", lambda e: self.update_preview())

        # 初始化时调用一次模式切换
        self.on_position_mode_change()

        # 模板管理
        ttk.Button(control_frame, text="保存模板", command=self.save_template).pack(pady=5)
        ttk.Button(control_frame, text="加载模板", command=self.load_template).pack(pady=5)

        # 导出设置
        ttk.Label(control_frame, text="输出目录:").pack(anchor=tk.W, pady=(10,0))
        self.output_dir_var = tk.StringVar(value=self.config["output_dir"])
        ttk.Entry(control_frame, textvariable=self.output_dir_var, width=25).pack()
        ttk.Button(control_frame, text="选择目录", command=self.select_output_dir).pack(pady=2)

        ttk.Label(control_frame, text="命名规则:").pack(anchor=tk.W, pady=(5,0))
        self.naming_var = tk.StringVar(value=self.config["naming_rule"])
        naming_frame = ttk.Frame(control_frame)
        naming_frame.pack()
        ttk.Radiobutton(naming_frame, text="原文件名", variable=self.naming_var, value="original").pack(anchor=tk.W)
        ttk.Radiobutton(naming_frame, text="前缀", variable=self.naming_var, value="prefix").pack(anchor=tk.W)
        ttk.Radiobutton(naming_frame, text="后缀", variable=self.naming_var, value="suffix").pack(anchor=tk.W)

        self.prefix_var = tk.StringVar(value=self.config["prefix"])
        self.suffix_var = tk.StringVar(value=self.config["suffix"])
        ttk.Entry(control_frame, textvariable=self.prefix_var, width=15).pack(pady=2)
        ttk.Entry(control_frame, textvariable=self.suffix_var, width=15).pack(pady=2)

        # 导出按钮
        ttk.Button(control_frame, text="导出所有图片", command=self.export_all).pack(pady=10)

    # 在类中新增方法
    def delete_selected_images(self):
        selected_indices = self.listbox.curselection()
        if not selected_indices:
            messagebox.showinfo("提示", "请先选择要删除的图片")
            return

        for i in reversed(selected_indices):
            del self.image_paths[i]
            self.listbox.delete(i)

        if self.image_paths:
            new_index = min(self.current_image_index, len(self.image_paths) - 1)
            self.listbox.selection_set(new_index)
            self.current_image_index = new_index
            self.update_preview()
        else:
            self.current_image_index = -1
            self.preview_label.config(image='', text="无图片")

    def on_image_select(self, event):
        selection = self.listbox.curselection()
        if selection:
            self.current_image_index = selection[0]
            self.update_preview()
        # 否则不更新（保持当前状态）

    def import_images(self):
        files = filedialog.askopenfilenames(
            title="选择图片",
            filetypes=[("Image Files", "*.jpg *.jpeg *.png *.bmp *.tiff")]
        )
        if files:
            self.image_paths.extend(files)
            self.update_listbox()

    def on_position_mode_change(self):
        # 仅控制 Entry 的可用性
        mode = self.position_mode.get()
        for child in self.custom_frame.winfo_children():
            if isinstance(child, ttk.Frame):
                for c in child.winfo_children():
                    if isinstance(c, ttk.Entry):
                        c.config(state="normal" if mode == "custom" else "disabled")
        self.update_preview()
    
    def import_folder(self):
        folder = filedialog.askdirectory()
        if folder:
            supported_ext = ('.jpg', '.jpeg', '.png', '.bmp', '.tiff')
            for file in os.listdir(folder):
                if file.lower().endswith(supported_ext):
                    self.image_paths.append(os.path.join(folder, file))
            self.update_listbox()

    def update_listbox(self):
        self.listbox.delete(0, tk.END)
        for path in self.image_paths:
            self.listbox.insert(tk.END, os.path.basename(path))
        if self.image_paths:
            self.listbox.selection_set(0)
            self.current_image_index = 0
            self.update_preview()

    def on_image_select(self, event):
        if self.listbox.curselection():
            self.current_image_index = self.listbox.curselection()[0]
            self.update_preview()

    def update_preview(self):
        if not self.image_paths:
            self.preview_label.config(image='', text="无图片")
            return

        path = self.image_paths[self.current_image_index]
        try:
            # === 根据定位模式决定参数 ===
            if self.position_mode.get() == "preset":
                position = self.pos_var.get()
                custom_xy = None
            else:
                position = None
                custom_xy = (self.x_var.get(), self.y_var.get())

            pil_img = add_text_watermark(
                path,
                text=self.text_var.get(),
                opacity=self.opacity_var.get(),
                position=position,          # 可为 None
                custom_xy=custom_xy         # 可为 None
            )
        except Exception as e:
            messagebox.showerror("错误", f"预览失败: {str(e)}")

    def select_output_dir(self):
        folder = filedialog.askdirectory(initialdir=self.config["last_output_dir"])
        if folder:
            self.output_dir_var.set(folder)

    def export_all(self):
        output_dir = self.output_dir_var.get().strip()
        if not output_dir:
            messagebox.showwarning("警告", "请指定输出目录")
            return

        # 检查是否为原图目录
        if self.image_paths:
            first_input_dir = os.path.dirname(self.image_paths[0])
            if os.path.abspath(output_dir) == os.path.abspath(first_input_dir):
                if not messagebox.askyesno("警告", "输出目录与原图目录相同，可能导致覆盖！是否继续？"):
                    return

        naming_rule = self.naming_var.get()
        prefix = self.prefix_var.get()
        suffix = self.suffix_var.get()

        success = 0
        for path in self.image_paths:
            try:
                filename = os.path.basename(path)
                name, ext = os.path.splitext(filename)
                ext = ext.lower()

                if naming_rule == "prefix":
                    new_name = prefix + filename
                elif naming_rule == "suffix":
                    new_name = name + suffix + ext
                else:
                    new_name = filename

                output_path = os.path.join(output_dir, new_name)
                # 在 export_all() 的循环内
                if self.position_mode.get() == "preset":
                    position = self.pos_var.get()
                    custom_xy = None
                else:
                    position = None
                    custom_xy = (self.x_var.get(), self.y_var.get())

                add_text_watermark(
                    path,
                    text=self.text_var.get(),
                    opacity=self.opacity_var.get(),
                    position=position,
                    custom_xy=custom_xy,
                    output_path=output_path
                )
                success += 1
            except Exception as e:
                print(f"导出失败 {path}: {e}")

        messagebox.showinfo("完成", f"成功导出 {success} 张图片到 {output_dir}")
        self.save_config()  # 自动保存配置

    def save_template(self):
        name = tk.simpledialog.askstring("保存模板", "模板名称:")
        if not name:
            return
        template = {
            "watermark_text": self.text_var.get(),
            "opacity": self.opacity_var.get(),
            "position": self.pos_var.get(),
            "custom_x": self.x_var.get(),
            "custom_y": self.y_var.get(),
        }
        with open(os.path.join(TEMPLATE_DIR, f"{name}.json"), "w", encoding="utf-8") as f:
            json.dump(template, f, indent=2)
        messagebox.showinfo("成功", f"模板 '{name}' 已保存")

    def load_template(self):
        templates = [f for f in os.listdir(TEMPLATE_DIR) if f.endswith(".json")]
        if not templates:
            messagebox.showinfo("提示", "无可用模板")
            return
        name = tk.simpledialog.askstring("加载模板", f"可用模板:\n{', '.join([t[:-5] for t in templates])}\n输入模板名:")
        if not name or not f"{name}.json" in templates:
            return
        with open(os.path.join(TEMPLATE_DIR, f"{name}.json"), "r", encoding="utf-8") as f:
            template = json.load(f)
        self.text_var.set(template.get("watermark_text", ""))
        self.opacity_var.set(template.get("opacity", 70))
        self.pos_var.set(template.get("position", "bottom-right"))
        self.x_var.set(template.get("custom_x", 0))
        self.y_var.set(template.get("custom_y", 0))
        self.update_preview()

    def save_config(self):
        self.config.update({
            "watermark_text": self.text_var.get(),
            "opacity": self.opacity_var.get(),
            "position": self.pos_var.get(),
            "custom_x": self.x_var.get(),
            "custom_y": self.y_var.get(),
            "output_dir": self.output_dir_var.get(),
            "naming_rule": self.naming_var.get(),
            "prefix": self.prefix_var.get(),
            "suffix": self.suffix_var.get(),
            "position_mode": self.position_mode.get(),
        })
        if self.image_paths:
            self.config["last_input_dir"] = os.path.dirname(self.image_paths[0])
        if self.output_dir_var.get():
            self.config["last_output_dir"] = self.output_dir_var.get()
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(self.config, f, indent=2)

    def load_config(self):
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    saved = json.load(f)
                    self.config.update(saved)
            except:
                pass
                
    def on_closing(self):
        self.save_config()
        self.root.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    app = WatermarkApp(root)
    root.protocol("WM_DELETE_WINDOW", app.on_closing)
    root.mainloop()