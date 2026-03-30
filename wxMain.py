'''
重构 自动化打卡2.0
'''
import inspect
import os
import sys

# 适配无cmd控制台导致的异常
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w")

import time
from configobj import ConfigObj
from adbutils import adb, AdbError
import threading
from WXModle import WXControlModle
from GUIModle import Ui_MainWindow

CONFIGFILE = "config.txt"
myconfig = ConfigObj(CONFIGFILE, encoding='utf-8')
saveDKFilePath = myconfig['sys'].get('saveDKFilePath')
deviceID = myconfig['sys'].get('dkDeviceIDPath')
msgConfigTag = "tipMsg"
isWarnDK = False  # 是否已经发送提示打卡信息
isAutoDK = False  # 是否已经自动打卡
timeSleepTag = 0.1  # 指令发送间隔时间


def initAdbDevice():
    allAdbDevice = adb.device_list()
    for device in allAdbDevice:
        if device.serial == deviceID:
            myDevice = adb.device(serial=device.serial)
            return myDevice
        else:
            print("检查到其他非打卡机设备编号" + device.serial)
    return None


'''
虚拟触摸事件 touchState:  1清除后台 2 dd切换到工作区 3 dd跳转到打卡界面
'''


def virtualScreenTouch_(myDevice, touchState, callbackMsg, isClickDKButton):
    cmdOutPutStr = myDevice.shell("dumpsys input | grep SurfaceOrientation")
    # callbackMsg("事件状态值:" + str(touchState) + "/屏幕状态值" + cmdOutPutStr[-1:])
    if cmdOutPutStr[-1:] == str(1) or cmdOutPutStr[-1:] == str(3):  # 横屏状态
        if touchState == 1:  # 1清除后台
            myDevice.swipe(myconfig["virtualXY"].get("landscapeSwipeXStart"), myconfig["virtualXY"].get("landscapeSwipeYStart"),
                           myconfig["virtualXY"].get("landscapeSwipeXEnd"), myconfig["virtualXY"].get("landscapeSwipeYEnd"), 1)
            pass
        elif touchState == 2 or touchState == 3:
            callbackMsg("横屏状态,需要先切换为竖屏才能进行处理")
            myDevice.shell("settings put system accelerometer_rotation 0")
            myDevice.shell(
                "content insert --uri content://settings/system --bind name:s:user_rotation --bind value:i:0")
            time.sleep(timeSleepTag)
            virtualScreenTouch(myDevice, touchState, callbackMsg)
            pass
    elif cmdOutPutStr[-1:] == str(0) or cmdOutPutStr[-1:] == str(2):  # 竖屏状态
        if touchState == 1:  # 1清除后台
            myDevice.swipe(myconfig["virtualXY"].get("portraitSwipeXStart"), myconfig["virtualXY"].get("portraitSwipeYStart"),
                           myconfig["virtualXY"].get("portraitSwipeXEnd"), myconfig["virtualXY"].get("portraitSwipeYEnd"), 1)
        elif touchState == 2:  # 2 dd切换到工作区
            myDevice.click(myconfig["virtualXY"].get("DDToWorkX"), myconfig["virtualXY"].get("DDToWorkY"))
        elif touchState == 3:  # 3 dd跳转到打卡界面
            myDevice.click(myconfig["virtualXY"].get("DDToDKX"), myconfig["virtualXY"].get("DDToDKY"))
            if isClickDKButton:  # 虚拟点击打卡按钮
                myDevice.click(myconfig["virtualXY"].get("DDDKClickX"), myconfig["virtualXY"].get("DDDKClickY"))


def virtualScreenTouch(myDevice, touchState, callbackMsg):
    virtualScreenTouch_(myDevice, touchState, callbackMsg, False)


def checkADB():  # 刷新adb连接状态
    device = initAdbDevice()
    if device is None:
        return "未检测到目标设备,请查看移动设备是否正常连接"
    else:
        if not device.is_screen_on():
            device.switch_screen(True)

        wifiState = device.shell("settings get global wifi_on")  # 检测wifi状态
        if wifiState is not str(1):
            print("检测到wif未启动,准备启动")
            device.shell("svc wifi enable")  # FIXME 注意这个方法需要实际测试,每个系统不一样,当前设备不用root可以用,如果不可用需要手动启动

        bluetoothState = device.shell("settings get global bluetooth_on")  # 检测蓝牙状态
        if bluetoothState == str(1):
            time.sleep(1)
            device.switch_screen(False)
            return "亮屏/息屏测试流程结束,请检状态"
        else:
            print("检测到蓝牙未启动")
            return "警告,检测到蓝牙已经断开打卡可能失败,请手动启动蓝牙!!!"


def executeAdbReady(myDevice, callbackMsg):  # 清理后台并打开软件
    if not myDevice.is_screen_on():
        myDevice.switch_screen(True)
        time.sleep(timeSleepTag)
    myDevice.shell("settings put system screen_brightness  0")
    time.sleep(timeSleepTag)
    myDevice.keyevent(3)
    time.sleep(timeSleepTag)
    myDevice.keyevent(187)
    time.sleep(timeSleepTag)
    virtualScreenTouch(myDevice, 1, callbackMsg)
    time.sleep(timeSleepTag)
    myDevice.keyevent(3)
    time.sleep(timeSleepTag)


'''
  打卡操作 打开dd-->跳转到任务目录界面-->跳转到dk界面-->等待自动打卡or触发点击按钮打卡--->截图-->发送打卡图片
'''


def executeAdbDK_(myDevice, callbackMsg, stepIndex, isClickDKButton):
    if stepIndex == 0:
        myDevice.app_start("com.alibaba.android.rimet", "com.alibaba.android.rimet.biz.LaunchHomeActivity")
        callbackMsg(myconfig[msgConfigTag].get("tip_3"))
        time.sleep(10)
    if stepIndex == 0 or stepIndex == 1:
        virtualScreenTouch(myDevice, 2, callbackMsg)
        callbackMsg(myconfig[msgConfigTag].get("tip_4"))
        time.sleep(5)
    if stepIndex == 0 or stepIndex == 1 or stepIndex == 2:
        virtualScreenTouch_(myDevice, 3, callbackMsg, isClickDKButton)
        callbackMsg(myconfig[msgConfigTag].get("tip_5"))
        time.sleep(10)
    if stepIndex == 0 or stepIndex == 1 or stepIndex == 2 or stepIndex == 3:
        try:
            # pil_Image = myDevice.screenshot(display_id=1, error_ok=False)
            pil_Image = myDevice.screenshot()
            pil_Image.save(saveDKFilePath, quality=100)
        except AdbError:
            callbackMsg(myconfig[msgConfigTag].get("tip_6"))
        callbackMsg(myconfig[msgConfigTag].get("tip_7"))
        time.sleep(timeSleepTag)
        callbackMsg("dddkEnd")  # 发送打卡结束消息
    pass


def executeAdbDK(myDevice, callbackMsg, stepIndex):
    executeAdbDK_(myDevice, callbackMsg, stepIndex, False)


def executeAdbStop(myDevice, callbackMsg):  # 关闭软件并清理后台
    myDevice.keyevent(3)
    time.sleep(timeSleepTag)
    myDevice.keyevent(187)
    time.sleep(timeSleepTag)
    virtualScreenTouch(myDevice, 1, callbackMsg)
    time.sleep(timeSleepTag)
    myDevice.keyevent(3)
    time.sleep(timeSleepTag)
    myDevice.shell("settings put system screen_brightness  255")
    time.sleep(timeSleepTag)
    myDevice.switch_screen(False)
    pass


def DKStepWork(myDevice, callbackMsg):  # 跳转到工作界面
    executeAdbDK(myDevice, callbackMsg, 1)
    pass


def DKStepDK(myDevice, callbackMsg):  # 跳转到打卡界面
    executeAdbDK(myDevice, callbackMsg, 2)
    pass


def DKStepConstrainDK(myDevice, callbackMsg):  # 跳转到打卡界面强制点击打卡按钮
    executeAdbDK_(myDevice, callbackMsg, 2, True)
    pass


def DKStepStop(myDevice, callbackMsg):  # 结束打卡
    executeAdbStop(myDevice, callbackMsg)
    pass


def DKScreenshot(myDevice, callbackMsg):
    executeAdbDK(myDevice, callbackMsg, 3)
    pass


'''
0 微信打卡 1 手动打卡 2 手动从dd非工作界面调到工作界面打卡  3 手动从dd工作界面开始打卡 4 手动打卡并点击中间dk按钮 5结束dk流程  6截图
'''


def executeAdb(myDevice, callbackMsg, dkType):  # 打卡指令处理
    if dkType == 0:  # 打卡后不退出软件
        executeAdbReady(myDevice, callbackMsg)
        executeAdbDK(myDevice, callbackMsg, 0)
        callbackMsg(myconfig[msgConfigTag].get("tip_14"))
    elif dkType == 1:
        executeAdbReady(myDevice, callbackMsg)
        executeAdbDK(myDevice, callbackMsg, 0)
        executeAdbStop(myDevice, callbackMsg)
    elif dkType == 2:
        DKStepWork(myDevice, callbackMsg)
        callbackMsg(myconfig[msgConfigTag].get("tip_15"))
        pass
    elif dkType == 3:
        DKStepDK(myDevice, callbackMsg)
        callbackMsg(myconfig[msgConfigTag].get("tip_15"))
        pass
    elif dkType == 4:
        DKStepConstrainDK(myDevice, callbackMsg)
        callbackMsg(myconfig[msgConfigTag].get("tip_16"))
        pass
    elif dkType == 5:
        DKStepStop(myDevice, callbackMsg)
        callbackMsg(myconfig[msgConfigTag].get("tip_17"))
    elif dkType == 6:  # 截图
        DKScreenshot(myDevice, callbackMsg)
        callbackMsg(myconfig[msgConfigTag].get("tip_19"))
        pass


def adbDK(callbackMsg, dkType):  # adb指令打卡
    if dkType == 0 or dkType == 1:  # 打卡后不退出软件
        callbackMsg(myconfig[msgConfigTag].get("tip_1"))
    elif dkType == 2:
        callbackMsg(myconfig[msgConfigTag].get("tip_10"))
        pass
    elif dkType == 3:
        callbackMsg(myconfig[msgConfigTag].get("tip_11"))
        pass
    elif dkType == 4:
        callbackMsg(myconfig[msgConfigTag].get("tip_12"))
        pass
    elif dkType == 5:
        callbackMsg(myconfig[msgConfigTag].get("tip_13"))
    elif dkType == 6:
        callbackMsg(myconfig[msgConfigTag].get("tip_18"))
    myDevice = initAdbDevice()
    if myDevice is not None:
        ymExecuteAdb = threading.Thread(target=executeAdb, args=(myDevice, callbackMsg, dkType,))
        ymExecuteAdb.start()
    else:
        callbackMsg(myconfig[msgConfigTag].get("tip_2"))
        pass


# 测试点击
def testDBClick(original_x, original_y):
    myDevice = initAdbDevice()
    myDevice.click(original_x, original_y)
    pass


# 屏幕截图
def adbScreenshot(addMsgToText):
    myDevice = initAdbDevice()
    if myDevice is not None:
        try:
            # pil_Image = myDevice.screenshot(display_id=1, error_ok=False)
            pil_Image = myDevice.screenshot()
            pil_Image.save("adb_screenshot.png", quality=100)
            return True
        except AdbError:
            addMsgToText("截图文件保存失败", "warn")
            return False
    else:
        addMsgToText("未检测到设备连接", "warn")
        return False


def ui_mwInitStop(ui_mw):
    print("UI初始化结束")
    #输出连接设备信息
    allAdbDevice = adb.device_list()
    ui_mw.addMsgToText("当前配置文件连接设备ID:" + str(myconfig['sys'].get("dkDeviceIDPath")), "text")
    for device in allAdbDevice:
        # print("检查到其他非打卡机设备编号" + device.serial)
        ui_mw.addMsgToText("已经连接设备ID:" + device.serial, "warn")
    pass

if __name__ == '__main__':
    wx_cm = WXControlModle(adbDK)
    ui_mw = Ui_MainWindow(wx_cm.refreshWX, checkADB, adbDK, adbScreenshot, testDBClick, ui_mwInitStop)
    wx_cm.syncMsgText(ui_mw.addWXMsgToText)
    wx_cm.start()
    ui_mw.start()


    while True:
        localT = time.localtime()
        hour = localT.tm_hour
        min = localT.tm_min
        sec = localT.tm_sec

        connectType = wx_cm.connectWX()  # 监听微信是否启动 如果没有启动 就重启微信 等待启动
        adbDevice = initAdbDevice()  # 检测设备状态
        if connectType:
            ui_mw.addMsgToText(
                "Time(" + str(hour) + "h:" + str(min) + "min)\r\n" +
                str(adbDevice) + "\r\n" +
                str(wx_cm.getWXWindow())
            )
        else:
            ui_mw.addMsgToText(
                "Time(" + str(hour) + "h:" + str(min) + "min)\r\n" +
                str(adbDevice) + "\r\n" +
                "检测到微信未登陆,请操作登陆"
            )

        localT = time.localtime()
        hour_now = localT.tm_hour
        min_now = localT.tm_min
        sec_now = localT.tm_sec
        if hour_now == 8:  # 早上打卡8点时间段
            if min < 26:
                # 检查设备状态,并发送消息
                if connectType:
                    if not isWarnDK:
                        wx_cm.addDKMsgToWX(myconfig[msgConfigTag].get("tip_8"))
                        wx_cm.addDKMsgToWX(checkADB())
                        isWarnDK = True
                time.sleep(60 * 1 - sec_now)
            elif 26 <= min <= 30:
                if connectType:  # 提醒微信打卡
                    if not isWarnDK:
                        wx_cm.addDKMsgToWX(myconfig[msgConfigTag].get("tip_8"))
                        wx_cm.addDKMsgToWX(checkADB())
                        isWarnDK = True
                    pass
                else:  # 直接手动打卡
                    if not isAutoDK:
                        ui_mw.myClickDK()
                        isAutoDK = True
                time.sleep(60 * 1 - sec_now)
            else:  # [31,59] 等候再次处理
                time.sleep(60 * 1 - sec_now)
        elif hour_now == 17:  # 下午打卡15点时间段
            if min >= 31:
                if connectType:  # 提醒微信打卡
                    if not isWarnDK:
                        wx_cm.addDKMsgToWX(myconfig[msgConfigTag].get("tip_9"))
                        wx_cm.addDKMsgToWX(checkADB())
                        isWarnDK = True
                    pass
                else:  # 直接手动打卡
                    if not isAutoDK:
                        ui_mw.myClickDK()
                        isAutoDK = True
                    pass
                time.sleep(60 * 1 - sec_now)
                pass
            else:
                time.sleep(60 * 1 - sec_now)
        else:  # 其他时间
            time.sleep(60 * 1 - sec_now)
            isWarnDK = False
            isAutoDK = False
            if hour_now == 1:  #新增每天凌晨清除日志
                ui_mw.clearLog()
                break
        pass

''' 
后续优化安排:
优化打卡指令处理后未打卡成功处理
    如何获取打卡成功状态?? 或者说如何保证一定打卡成功?
        方案1: 手动打卡流程不管,微信打卡流程上传图片后人工确认,必须要等待后续打卡完成指令后再进行关闭流程
                手动打卡流程不变由人工现场核验
                微信打卡新增流程判断:
                        打卡后截图,人工审核打卡流程是否正常
                        如果不正常
                                从其它界面重新开始打卡
                                从工作界面重新开始打卡
                                强制打卡,点击打卡按钮
                        如果正常
                                结束打卡流程   
优化检测设备蓝牙和WiFi连接状态
            无法adb启动蓝牙 需要手动启动
优化下班打卡时强制更新微信状态
                是否需要提醒处理? 
                            出现延后10分钟提示弹框  
                                        弹框倒计时10秒未处理就开始进入自动化处理流程
                                        如果点击确认就10分钟后再提示处理
优化下班手动提前打卡后不进行检测处理        
            如果已经打卡或者在打卡中则不进行打卡提醒
断开wifi和蓝牙 在指定时间开启,避免一直识别    

日志信息太多了,需要清除一下
        
'''
