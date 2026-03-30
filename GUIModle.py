'''
UI处理
'''
import os
from configobj import ConfigObj
import threading
import tkinter as tk
import tkinter.messagebox as tkMessageBox
from tkinter import scrolledtext
import pystray
from PIL import Image, ImageTk
import subprocess

CONFIGFILE = "config.txt"
myconfig = ConfigObj(CONFIGFILE, encoding='utf-8')
qtsPath = myconfig["sys"].get("qtsPath")
appName = myconfig["sys"].get("appName")
appIcon = myconfig["sys"].get("appIcon")
saveDKFilePath = myconfig['sys'].get('saveDKFilePath')


class ImagePixelPicker:
    '''
    截图处理器
    '''

    def __init__(self, root, image_path, max_display_size=(1200, 800), click_callback=None):
        # 初始化主窗口
        self.root = root
        self.click_callback = click_callback
        self.root.title("图片像素坐标拾取器")
        self.root.wm_attributes("-topmost", True)
        # 加载原始图片
        try:
            self.original_image = Image.open(image_path)
            self.original_width, self.original_height = self.original_image.size
        except Exception as e:
            print(f"加载图片失败: {e}")
            self.root.quit()
            return

        self.label = tk.Label(root, text="鼠标左键点击图片选中位置坐标")
        self.label.pack(side=tk.TOP,  # 贴顶
                        fill=tk.X,
                        pady=0,
                        padx=5
                        )

        # ========== 核心逻辑：等比例缩放图片 ==========
        self.max_w, self.max_h = max_display_size
        # 计算缩放比例（取宽度/高度缩放比例的最小值，保证图片完整显示）
        scale_w = self.max_w / self.original_width
        scale_h = self.max_h / self.original_height
        self.scale = min(scale_w, scale_h)  # 等比例缩放的最终比例

        # 计算缩放后的尺寸
        self.scaled_width = int(self.original_width * self.scale)
        self.scaled_height = int(self.original_height * self.scale)

        # 缩放图片（保持原图比例）
        self.scaled_image = self.original_image.resize(
            (self.scaled_width, self.scaled_height),
            Image.Resampling.LANCZOS  # 高质量缩放算法
        )
        self.tk_image = ImageTk.PhotoImage(self.scaled_image)

        # 创建画布，尺寸与缩放后的图片一致（保证完整显示）
        self.canvas = tk.Canvas(
            root,
            width=self.scaled_width,
            height=self.scaled_height
        )
        self.canvas.pack()

        # 显示缩放后的图片
        self.canvas.create_image(0, 0, anchor=tk.NW, image=self.tk_image)

        # 绑定鼠标左键点击事件
        self.canvas.bind("<Button-1>", self.on_mouse_click)


    def on_mouse_click(self, event):
        """处理鼠标点击事件，换算出原始图片的真实像素坐标"""
        # 获取点击缩放后图片的坐标
        scaled_x = event.x
        scaled_y = event.y

        # 校验点击位置是否在缩放后的图片范围内
        if 0 <= scaled_x < self.scaled_width and 0 <= scaled_y < self.scaled_height:
            # ========== 核心换算：缩放坐标 -> 原始坐标 ==========
            original_x = int(scaled_x / self.scale)
            original_y = int(scaled_y / self.scale)

            # 最终校验原始坐标（避免浮点精度问题导致越界）
            original_x = min(max(original_x, 0), self.original_width - 1)
            original_y = min(max(original_y, 0), self.original_height - 1)

            # 获取原始图片该坐标的RGB值
            pixel_rgb = self.original_image.getpixel((original_x, original_y))
            self.label.config(
                text=f"缩放后坐标：X={scaled_x}, Y={scaled_y} | "
                     f"原始像素坐标：X={original_x}, Y={original_y} | "
                     f"RGB值：{pixel_rgb}"
            )
            # 释放界面
            if self.click_callback is not None:
                self.click_callback(original_x, original_y)
        else:
            self.label.config(text="点击位置超出图片范围")
            print("点击位置超出图片范围")


class Ui_MainWindow(threading.Thread):
    def __init__(self, refreshWX, checkADB, clickDK, adbScreenshot, testDBClick,ui_mwInitStop):
        super().__init__()
        self.refreshWX = refreshWX
        self.checkADB = checkADB
        self.clickDK = clickDK
        self.adbScreenshot = adbScreenshot
        self.testDBClick = testDBClick
        self.ui_mwInitStop = ui_mwInitStop

        # 存储三个校准点位的原始像素坐标，初始为None（未校准）
        self.workbench_pos = None  # 工作台图标点位 (x, y)
        self.checkin_pos = None  # 考勤打卡入口点位 (x, y)
        self.click_dk_pos = None  # 最终打卡按钮点位 (x, y)
        # 新增：点位拾取完成标志位（核心解决卡死问题），初始为False
        self.workbench_picked = False  # 工作台点位是否拾取完成
        self.checkin_picked = False  # 考勤打卡点位是否拾取完成
        self.click_dk_picked = False  # 打卡按钮点位是否拾取完成
        pass

    def run(self):
        self.createTKWindowThread()

    def createTKWindowThread(self):
        self.tkWindow = tk.Tk()
        self.tkWindow.title(appName)
        self.tkWindow.geometry("300x620")
        self.tkWindow.iconphoto(False, tk.PhotoImage(file=appIcon))
        self.tkWindow.resizable(False, False)

        tkRootFrame = tk.Frame(self.tkWindow)
        tkRootFrame.grid()

        downFrame = tk.Frame(tkRootFrame)
        downFrame.grid(row=1, column=0)

        upFragment = tk.Frame(tkRootFrame)
        upFragment.grid(row=0, column=0, columnspan=6)

        self.text_ = scrolledtext.ScrolledText(upFragment,
                                               width=40,
                                               height=41,
                                               undo=True,
                                               autoseparators=False,
                                               wrap="word"
                                               )
        self.text_.config(state=tk.DISABLED)  # 默认不可输入
        self.text_.grid(row=0,
                        column=0,
                        sticky=tk.W,
                        padx=0,
                        pady=0)
        tk.Button(downFrame,
                  text="刷新wx",
                  font=("Helvetica", 10),
                  activebackground="#6495ED",
                  activeforeground="#F5F5F5",
                  bg="#567BF5",
                  fg="#B0E0E6",
                  width=8,
                  height=1,
                  command=lambda: self.myRefreshWX()
                  ).grid(row=0, column=0, sticky=tk.W, padx=10, pady=5)

        tk.Button(downFrame,
                  text="检测adb",
                  font=("Helvetica", 10),
                  activebackground="#B8860B",
                  activeforeground="#F5F5F5",
                  bg="#FC9944",
                  fg="#B0E0E6",
                  width=8,
                  height=1,
                  command=lambda: self.myCheckADB()
                  ).grid(row=0, column=1, sticky=tk.W, padx=10, pady=5)

        tk.Button(downFrame,
                  text="QtScrcpy",
                  font=("Helvetica", 10),
                  activebackground="#6495ED",
                  activeforeground="#F5F5F5",
                  bg="#567BF5",
                  fg="#B0E0E6",
                  width=8,
                  height=1,
                  command=lambda: self.startQTS()
                  ).grid(row=0, column=2, sticky=tk.W, padx=10, pady=5)
        tk.Button(downFrame,
                  text="clearLog",
                  font=("Helvetica", 10),
                  activebackground="#B8860B",
                  activeforeground="#F5F5F5",
                  bg="#FC9944",
                  fg="#B0E0E6",
                  width=8,
                  height=1,
                  command=lambda: self.clearLog()
                  ).grid(row=1, column=0, sticky=tk.W, padx=10, pady=5)
        tk.Button(downFrame,
                  text="dddk",
                  font=("Helvetica", 10),
                  activebackground="#B8860B",
                  activeforeground="#F5F5F5",
                  bg="#567BF5",
                  fg="#B0E0E6",
                  width=8,
                  height=1,
                  command=lambda: self.myClickDK()
                  ).grid(row=1, column=1, sticky=tk.W, padx=10, pady=5)

        tk.Button(downFrame,
                  text="屏幕校准",
                  font=("Helvetica", 10),
                  activebackground="#B8860B",
                  activeforeground="#F5F5F5",
                  bg="#567BF5",
                  fg="#B0E0E6",
                  width=8,
                  height=1,
                  command=lambda: self.captureDeviceScreen()
                  ).grid(row=1, column=2, sticky=tk.W, padx=10, pady=5)

        trayWindow = TrayWindow(self.tkWindow)
        trayWindow.start()
        self.ui_mwInitStop(self)
        print("tkWindow GUI启动")
        self.tkWindow.mainloop()
        print("tkWindow GUI终止")
        os._exit(0)
        pass

    def myRefreshWX(self):
        self.refreshWX()
        self.addMsgToText("wx状态刷新完毕", "warn")
        pass

    def myCheckADB(self):
        checkMsg = self.checkADB()
        self.addMsgToText(checkMsg, "warn")
        pass

    def startQTS(self):
        subprocess.Popen(qtsPath)
        self.addMsgToText("已启动QTS", "warn")
        pass

    def clearLog(self):
        self.text_.config(state=tk.NORMAL)
        self.text_.delete('1.0', tk.END)
        self.addMsgToText("已清空日志信息", "warn")
        pass

    def myClickDK(self):
        self.clickDK(self.addDKMsgToText, 1)
        pass

    def addDKMsgToText(self, msg):
        if msg == "dddkEnd":
            os.system("start " + saveDKFilePath)
            self.addMsgToText("打卡完毕请核对桌面截图是否正常", "warn")  # 发送消息
            pass
        else:
            self.addMsgToText(msg, "warn")
        pass

    def addWXMsgToText(self, msg):
        self.addMsgToText(msg, "black")

    def addMsgToText(self, msg, tag="general"):  # UI信息
        if self.text_ is None:
            return
        self.text_.config(state=tk.NORMAL)
        self.text_.insert(tk.INSERT, msg, tag)
        if tag == "warn":
            self.text_.tag_config(tag, foreground="red")
        elif tag == "text":
            self.text_.tag_config(tag, foreground="black")
        elif tag == "general":
            self.text_.tag_config(tag, foreground="grey")
        self.text_.insert(tk.INSERT, "\n")
        self.text_.see(tk.END)
        self.text_.config(state=tk.DISABLED)
        pass

    def tipOffWork(self):
        return tkMessageBox.askyesno("提示", "已经到下班打卡点,是否需要延期操作(10分钟)?", default="no")

    # 捕捉屏幕点
    def captureDeviceScreen(self):
        clickState = tkMessageBox.askyesno("校准准备提示!(0)",
                                           "请在移动端设备上[启动dd],等待跳转到[主界面],点击是(Y)开始进入校准状态(0/3)",
                                           icon=tkMessageBox.WARNING,
                                           default="yes")
        if clickState:
            # 获取dd跳转到work界面位置
            result = self.adbScreenshot(self.addMsgToText)
            if result:  # 校准
                clickState = tkMessageBox.askyesno("设备屏幕操作提示!(1)", "点击是(Y)显示移动设备截图,请在截图中点击图片[中下部]'工作台'图标位置(1/3)",
                                                   icon=tkMessageBox.WARNING,
                                                   default="no")
                if clickState:
                    self.workbench_picked = False
                    self.workbench_pos = None
                    IMAGE_PATH = "adb_screenshot.png"  # 示例：当前目录下的adb_screenshot.jpg
                    # 初始化像素拾取器（可自定义最大显示尺寸，比如改为(1920, 1080)）
                    attach_win = tk.Toplevel(self.tkWindow)
                    attach_win.transient(self.tkWindow)  # 让子窗口依附主窗口（可选，提升体验）
                    # 绑定子窗口关闭事件（防止用户直接关窗口导致无限等待）
                    attach_win.protocol("WM_DELETE_WINDOW", lambda: self._capture_workbench_pos(attach_win, 1))

                    imagePixelPicker = ImagePixelPicker(attach_win, IMAGE_PATH, max_display_size=(1200, 800),
                                                        click_callback=self._capture_workbench_pos)
                    if not self._wait_for_pick("workbench_picked") or self.workbench_pos is None:
                        if attach_win.winfo_exists():  # 若窗口还在，关闭它
                            attach_win.destroy()
                        return
                    if attach_win.winfo_exists():
                        attach_win.destroy()
                    # 同步发送消息触发点击事件
                    self.testDBClick(str(self.workbench_pos[0]), str(self.workbench_pos[1]))

                    # 获取dd跳转到dk界面位置
                    clickState = tkMessageBox.askyesno("设备屏幕操作提示!(2)", "点击是(Y)显示移动设备截图,请在截图中点击图片[中部]'考勤打卡'图标位置(2/3)",
                                                       icon=tkMessageBox.WARNING,
                                                       default="no")
                    if clickState:
                        result = self.adbScreenshot(self.addMsgToText)
                        if result:  # 校准
                            self.checkin_picked = False
                            self.checkin_pos = None
                            attach_win = tk.Toplevel(self.tkWindow)  # 创建主窗口
                            # 初始化像素拾取器（可自定义最大显示尺寸，比如改为(1920, 1080)）
                            ImagePixelPicker(attach_win, IMAGE_PATH, max_display_size=(1200, 800),
                                             click_callback=self._capture_checkin_pos)
                            # 启动主循环
                            if not self._wait_for_pick("checkin_picked") or self.checkin_pos is None:
                                if attach_win.winfo_exists():
                                    attach_win.destroy()
                                return
                            if attach_win.winfo_exists():
                                attach_win.destroy()
                            self.testDBClick(str(self.checkin_pos[0]), str(self.checkin_pos[1]))
                            # 获取dd跳转到dk界面中间点位置
                            clickState = tkMessageBox.askyesno("设备屏幕操作提示!(3)", "点击确认显示移动设备截图,请在截图中点击图片[打卡]图标位置(3/3)",
                                                               icon=tkMessageBox.WARNING,
                                                               default="no")
                            if clickState:
                                result = self.adbScreenshot(self.addMsgToText)
                                if result:  # 校准
                                    self.click_dk_picked = False
                                    self.click_dk_pos = None
                                    attach_win = tk.Toplevel(self.tkWindow)  # 创建主窗口
                                    # 初始化像素拾取器（可自定义最大显示尺寸，比如改为(1920, 1080)）
                                    ImagePixelPicker(attach_win, IMAGE_PATH, max_display_size=(1200, 800),
                                                     click_callback=self._capture_click_dk_pos)
                                    # 启动主循环
                                    if not self._wait_for_pick("click_dk_picked") or self.click_dk_pos is None:
                                        if attach_win.winfo_exists():
                                            attach_win.destroy()
                                        return
                                    if attach_win.winfo_exists():
                                        attach_win.destroy()
                                    tkMessageBox.showinfo("校准提示!", "校准操作完成")
                                    # 缓存定位数据
                                    myconfig["virtualXY"]["DDToWorkX"] = str(self.workbench_pos[0])
                                    myconfig["virtualXY"]["DDToWorkY"] = str(self.workbench_pos[1])
                                    myconfig["virtualXY"]["DDToDKX"] = str(self.checkin_pos[0])
                                    myconfig["virtualXY"]["DDToDKY"] = str(self.checkin_pos[1])
                                    myconfig["virtualXY"]["DDDKClickX"] = str(self.click_dk_pos[0])
                                    myconfig["virtualXY"]["DDDKClickY"] = str(self.click_dk_pos[1])
                                    myconfig.write()
                                else:
                                    tkMessageBox.showerror("校准提示!", "校准操作已经取消")
                            else:
                                tkMessageBox.showerror("校准提示!", "校准操作已经取消")
                        else:
                            tkMessageBox.showerror("校准提示!", "校准操作已经取消")
                    else:
                        tkMessageBox.showerror("校准提示!", "校准操作已经取消")
                pass

                # 点击回调

    def captureDeviceScreenBack(self, original_x, original_y):
        print(f"原始像素坐标 -> X: {original_x}, Y: {original_y}")
        pass

    # 工作台点位专属回调 - 存储坐标+标记拾取完成
    def _capture_workbench_pos(self, original_x, original_y):
        self.workbench_pos = (original_x, original_y)
        self.workbench_picked = True  # 标记：工作台点位拾取完成
        self.addMsgToText("临时拾取：工作台原始坐标 X={}, Y={}".format(original_x, original_y), "general")

    # 考勤打卡点位专属回调 - 存储坐标+标记拾取完成
    def _capture_checkin_pos(self, original_x, original_y):
        self.checkin_pos = (original_x, original_y)
        self.checkin_picked = True  # 标记：考勤打卡点位拾取完成
        self.addMsgToText("临时拾取：考勤打卡原始坐标 X={}, Y={}".format(original_x, original_y), "general")

    # 打卡按钮点位专属回调 - 存储坐标+标记拾取完成
    def _capture_click_dk_pos(self, original_x, original_y):
        self.click_dk_pos = (original_x, original_y)
        self.click_dk_picked = True  # 标记：打卡按钮点位拾取完成
        self.addMsgToText("临时拾取：打卡按钮原始坐标 X={}, Y={}".format(original_x, original_y), "general")

    def _wait_for_pick(self, flag_name):
        """
        修复版：非阻塞等待点位拾取完成（真正返回结果，避免提前销毁子窗口）
        :param flag_name: 标志位名称（如"workbench_picked"）
        :return: True=拾取完成，False=等待超时/被取消
        """
        self._pick_wait_result = None  # 新增：实例变量存储等待结果
        poll_interval = 100  # 轮询间隔100ms
        max_wait_ms = 30 * 1000  # 最大等待30秒
        wait_count = 0

        def check_flag():
            nonlocal wait_count
            is_picked = getattr(self, flag_name, False)
            if is_picked:
                self._pick_wait_result = True  # 拾取完成，存结果为True
                return
            if wait_count * poll_interval >= max_wait_ms:
                # 超时，存结果为False并弹窗
                self._pick_wait_result = False
                tkMessageBox.showerror("校准超时", f"点位拾取超时（{max_wait_ms / 1000}秒），请重新执行校准！")
                self.addMsgToText(f"点位拾取失败：等待{max_wait_ms / 1000}秒超时", "warn")
                return
            # 未完成未超时，继续轮询（非阻塞）
            wait_count += 1
            self.tkWindow.after(poll_interval, check_flag)

        # 启动轮询+强制刷新主窗口事件循环
        check_flag()
        # 循环等待结果（由tkinter after驱动，不阻塞主事件循环）
        while self._pick_wait_result is None:
            self.tkWindow.update_idletasks()
            self.tkWindow.update()
        # 返回最终结果
        return self._pick_wait_result


class TrayWindow(threading.Thread):  # 托盘控制
    def __init__(self, root):
        super().__init__()
        self.root = root
        self.root.protocol("WM_DELETE_WINDOW", self.on_withdraw)  # 捕捉窗口关闭事件
        self.menu = (
            pystray.MenuItem("显示窗口", self.on_open, default=True),
            pystray.MenuItem("退出", self.on_close),
        )
        iconJpg = Image.open(appIcon)
        self.icon = pystray.Icon("name", iconJpg, appName, self.menu)

    def run(self):
        print("TrayWindow GUI启动")
        self.starLoop()
        print("TrayWindow GUI停止")
        self.root.destroy()  # 关闭窗口--tray和tk无法同时释放

    def starLoop(self):
        self.icon.run()
        pass

    def on_withdraw(self):
        self.root.withdraw()

    def on_open(self):
        self.root.deiconify()  # 还原窗口

    def on_close(self):
        self.icon.stop()


if __name__ == '__main__':
    # ui_mw = Ui_MainWindow(None, None, None, adbScreenshot)
    # ui_mw.tipOffWork()
    print("等待处理中")
