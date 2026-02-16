"""
股票监控调度器
功能：后台定时检查股票价格，达到条件时发送微信通知
"""
import requests
import time
from datetime import datetime, timedelta
from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, scoped_session
from models import Base, Stock, Settings

# 数据库配置
DATABASE_URL = 'sqlite:///stocks.db'
engine = create_engine(DATABASE_URL, echo=False)
Session = scoped_session(sessionmaker(bind=engine))


def get_session():
    """获取数据库会话"""
    return Session()


def fetch_stock_price(code):
    """获取股票实时价格"""
    try:
        url = f'http://hq.sinajs.cn/list={code}'
        response = requests.get(url, timeout=5)
        text = response.text
        
        if 'var hq_str_' in text:
            parts = text.split('"')[1].split(',')
            if len(parts) > 1:
                current_price = float(parts[1]) if parts[1] else 0
                change_percent = float(parts[2]) if parts[2] else 0
                return current_price, change_percent
        return None, 0
    except:
        return None, 0


def send_wechat_notification(sendkey, title, content):
    """发送微信通知"""
    try:
        url = f"https://sctapi.ftqq.com/{sendkey}.send"
        data = {
            'title': title,
            'content': content,
            'channel': 9
        }
        response = requests.post(url, data=data, timeout=10)
        result = response.json()
        
        if result.get('code') == 0:
            print(f"✅ 微信通知发送成功: {title}")
            return True
        else:
            print(f"❌ 微信通知发送失败: {result.get('message')}")
            return False
    except Exception as e:
        print(f"❌ 微信通知发送异常: {str(e)}")
        return False


def check_stocks():
    """检查所有自选股是否达到触发条件"""
    session = get_session()
    try:
        # 获取设置
        settings = session.query(Settings).first()
        if not settings or not settings.sendkey:
            return  # 没有配置SendKey，跳过
        
        sendkey = settings.sendkey
        cooldown_minutes = 60  # 冷却时间60分钟，避免重复提醒
        
        # 获取所有活跃的股票
        stocks = session.query(Stock).filter_by(is_active=True).all()
        
        for stock in stocks:
            # 获取实时价格
            current_price, change_percent = fetch_stock_price(stock.code)
            
            if current_price is None:
                continue
            
            # 更新数据库中的当前价格
            stock.current_price = current_price
            stock.change_percent = change_percent
            
            # 检查是否达到条件
            alerts = []
            now = datetime.now()
            
            # 检查高价触发
            if stock.target_high and current_price >= stock.target_high:
                # 检查冷却时间
                if not stock.last_alert_time or (now - stock.last_alert_time).total_seconds() > cooldown_minutes * 60:
                    alerts.append(f"🔥 价格突破高点：当前 ¥{current_price:.2f} ≥ 目标 ¥{stock.target_high:.2f}")
            
            # 检查低价触发
            if stock.target_low and current_price <= stock.target_low:
                # 检查冷却时间
                if not stock.last_alert_time or (now - stock.last_alert_time).total_seconds() > cooldown_minutes * 60:
                    alerts.append(f"📉 价格跌破低点：当前 ¥{current_price:.2f} ≤ 目标 ¥{stock.target_low:.2f}")
            
            # 发送通知
            if alerts:
                title = f"📈 {stock.name} 触发提醒"
                content = f"股票代码: {stock.code}\n当前价格: ¥{current_price:.2f}\n涨跌幅: {change_percent:+.2f}%\n\n" + "\n".join(alerts)
                
                if send_wechat_notification(sendkey, title, content):
stock.last_alert_time = now
            
            session.commit()
            
    except Exception as e:
        print(f"❌ 检查股票时出错: {str(e)}")
    finally:
        session.close()


def start_scheduler():
    """启动调度器"""
    scheduler = BackgroundScheduler()
    
    # 获取监控间隔
    session = get_session()
    try:
        settings = session.query(Settings).first()
        interval = settings.interval if settings else 30
    except:
        interval = 30
    finally:
        session.close()
    
    # 添加定时任务
    scheduler.add_job(
        check_stocks,
        'interval',
        seconds=interval,
        id='stock_monitor',
        replace_existing=True
    )
    
    scheduler.start()
    print(f"✅ 监控调度器已启动，每 {interval} 秒检查一次")
    
    # 立即执行一次
    check_stocks()


def stop_scheduler():
    """停止调度器"""
    scheduler.shutdown()
    print("⏹️ 监控调度器已停止")
