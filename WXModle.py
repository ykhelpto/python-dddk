'''
微信控制模块
'''
import wmi
import time
from configobj import ConfigObj
from wxauto import WeChat, Chat
import threading
import subprocess
import pythoncom
import pyautogui

CONFIGFILE = "config.txt"
myconfig = ConfigObj(CONFIGFILE, encoding='utf-8', indent_type=4)
saveDKFilePath = myconfig['sys'].get('saveDKFilePath')
dkText = myconfig['sys'].get("dkText")

stepDK1 = myconfig['sys'].get("stepDK1")
stepDK2 = myconfig['sys'].get("stepDK2")
stepDK3 = myconfig['sys'].get("stepDK3")
stepDK4 = myconfig['sys'].get("stepDK4")
stepStop = myconfig['sys'].get("stepStop")

wxUserName = myconfig['sys'].get("wxUserName")
wxPath = myconfig['sys'].get("wxPath")
msgConfigTag = "tipMsg"


class WXControlModle(threading.Thread):

    def __init__(self, wxDK):
        super().__init__()
        self.addWXMsgToText = None
        self.wxWindowObj = None
        self.wxDK = wxDK
        self.msgList = []
        self.dkState = False  # 打卡状态

    def run(self):  # 发送消息到窗口的避免退出登录后消息发送失败
        pythoncom.CoInitialize()
        while True:
            try:
                if len(self.msgList) > 0:
                    if self.checkConnectWX():
                        msg = self.msgList[0]
                        self.checkWXWindow()  # 必须保证窗口启动
                        if self.wxWindowObj is not None:
                            if msg == "dddkEnd":
                                self.wxWindowObj.SendFiles(saveDKFilePath, who=wxUserName, exact=False)  # 发送消息
                            else:
                                self.wxWindowObj.SendMsg(msg, who=wxUserName, exact=False)
                        else:
                            if self.addWXMsgToText is not None:
                                self.addWXMsgToText("窗口丢失,未发送消息:" + msg)
                        del self.msgList[0]
                    else:
                        time.sleep(1)
                else:
                    time.sleep(0.5)
                pass
            except Exception as e:  # 当微信断开连接,且设备未检测到时(比如手动启动了微信) 发送数据就会导致异常 等重新连接就会正常
                if self.addWXMsgToText is not None:
                    self.addWXMsgToText(f"窗口异常,可能丢失了窗口!!,{e}")
            pass

    pythoncom.CoUninitialize()

    def checkConnectWX(self):  # 判断微信是否启动如果启动判断微信是否关联
        processWmi = wmi.WMI()
        isRUN = False
        for process in processWmi.Win32_Process():
            if process.Name == 'WeChatOCR.exe' or process.Name == 'WeChatUtility.exe' or process.Name == 'WeChatPlayer.exe':
                if self.wxWindowObj is not None:
                    try:
                        sessions = self.wxWindowObj.GetSession()
                        if sessions is not None and len(sessions) > 0:
                            isRUN = True
                        else:
                            if self.addWXMsgToText is not None:
                                self.addWXMsgToText(f"检测到已登录微信可能丢失关联,正在等待程序重新关联")
                    except Exception as e:
                        if self.addWXMsgToText is not None:
                            self.addWXMsgToText(f"监测到已登录微信丢失关联,{e}")
                        isRUN = False
                else:
                    isRUN = False
                break
        return isRUN

    def connectWX(self):  # 判断微信是否启动,如果微信未启动,重启微信并登录,如果启动判断是否关联,如果未关联则进行关联
        processWmi = wmi.WMI()
        isRUN = False
        for process in processWmi.Win32_Process():
            if process.Name == 'WeChatOCR.exe' or process.Name == 'WeChatUtility.exe' or process.Name == 'WeChatPlayer.exe':
                if self.wxWindowObj is not None:
                    try:
                        sessions = self.wxWindowObj.GetSession()
                        if sessions is None or len(sessions) == 0:
                            if self.addWXMsgToText is not None:
                                self.addWXMsgToText(f"检测到已登录微信可能丢失关联,正在重新关联")
                            self.wxWindowObj = None
                    except Exception as e:
                        if self.addWXMsgToText is not None:
                            self.addWXMsgToText(f"监测到已登录微信丢失关联,正在重新关联{e}")
                        self.wxWindowObj = None
                isRUN = True
                break
        if not isRUN:  # 微信未启动,启动曾经登录过的微信程序
            for process in processWmi.Win32_Process():
                if process.Name == 'WeChat.exe':
                    process.Terminate()
            time.sleep(1)
            subprocess.Popen(wxPath)
            time.sleep(2)
            pyautogui.moveTo(968, 615, duration=1)  # 屏幕微信启动默认坐标968/615
            pyautogui.click()
            time.sleep(5)  # 等待登录启动
            if self.wxWindowObj is not None:
                self.wxWindowObj.StopListening(remove=True)
                self.wxWindowObj = None
        else:  # 微信已经启动
            if self.wxWindowObj is None:
                try:  # 在微信刚登陆阶段  访问产生异常 连接被拒绝
                    print("connectWX 初始化")
                    self.wxWindowObj = WeChat()
                    self.wxWindowObj.AddListenChat(nickname=wxUserName, callback=self.myCallback)
                    self.wxWindowObj.Close()  # 关闭主体窗口,只保留对话框
                except Exception as e:
                    self.wxWindowObj = None
                    if self.addWXMsgToText is not None:
                        self.addWXMsgToText(f"初始化失败,正在重新尝试: {e}")
        return isRUN

    def myCallback(self, msg, chat):
        if self.addWXMsgToText is not None:
            self.addWXMsgToText(msg.content)
        else:
            print("GUI消息对象为None,接收到消息:" + msg.content)
        if msg.type == "text":
            if msg.content == dkText:
                self.dkState = True  # 进入打卡状态
                self.wxDK(self.addDKMsgToWX, 0)
                pass

            if self.dkState:  # 必须在打卡中才响应这些事件
                if msg.content == stepDK1:  # 打卡失败重新从主界面开始打卡
                    self.wxDK(self.addDKMsgToWX, 2)
                    pass
                elif msg.content == stepDK2:  # 打卡失败重新从工作区开始打卡
                    self.wxDK(self.addDKMsgToWX, 3)
                    pass
                elif msg.content == stepDK3:  # 尝试强制打卡,如果需要刷脸还是会导致打卡不通过
                    self.wxDK(self.addDKMsgToWX, 4)
                    pass
                elif msg.content == stepDK4:  # 截图
                    self.wxDK(self.addDKMsgToWX, 6)
                    pass
                elif msg.content == stepStop:  # 打卡成功
                    self.wxDK(self.addDKMsgToWX, 5)
                    self.dkState = False
                    pass
        pass

    def syncMsgText(self, addWXMsgToText):  # 同步UI文本消息对象
        self.addWXMsgToText = addWXMsgToText

    def addDKMsgToWX(self, msg):
        self.msgList.append(msg)

    def refreshWX(self):  # 刷新微信窗口
        try:
            self.checkWXWindow()
        except Exception as e:
            if self.addWXMsgToText is not None:
                self.addWXMsgToText(f"微信刷新功能异常: {e}")
        pass

    def checkWXWindow(self):  # 检查微信通信窗口是否启动,如果未启动则重新启动
        if self.wxWindowObj is not None:
            wxUserNameWindow = self.wxWindowObj.GetSubWindow(nickname=wxUserName)  # 获取窗口实例
            if wxUserNameWindow is None:  # 注意这里这个判断是判断当前窗口是否存在,有可能窗口存在但是wxauto没关联上
                self.wxWindowObj.AddListenChat(nickname=wxUserName, callback=self.myCallback)
                self.wxWindowObj.Close()  # 关闭主体窗口
        pass

    def getWXWindow(self):
        if self.wxWindowObj is not None:
            return self.wxWindowObj.GetSubWindow(nickname=wxUserName)  # 获取窗口实例
        return None


if __name__ == '__main__':
    wx_cm = WXControlModle(None)
    wx_cm.start()
    state = wx_cm.connectWX()
    while True:
        time.sleep(1)
