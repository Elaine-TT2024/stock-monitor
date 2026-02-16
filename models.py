"""
数据库模型定义
"""
from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime
from sqlalchemy.ext.declarative import declarative_base
from datetime import datetime

Base = declarative_base()


class Stock(Base):
    """自选股模型"""
    __tablename__ = 'stocks'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    code = Column(String(20), unique=True, nullable=False, index=True)  # 股票代码，如 sh600519
    name = Column(String(50), nullable=False)  # 股票名称
    target_high = Column(Float, nullable=True)  # 目标高价
    target_low = Column(Float, nullable=True)  # 目标低价
    is_active = Column(Boolean, default=True)  # 是否启用监控
    current_price = Column(Float, default=0)  # 当前价格
    change_percent = Column(Float, default=0)  # 涨跌幅
    last_alert_time = Column(DateTime, nullable=True)  # 上次提醒时间
    created_at = Column(DateTime, default=datetime.now)  # 创建时间


class Settings(Base):
    """系统设置模型"""
    __tablename__ = 'settings'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    sendkey = Column(String(100), nullable=True)  # Server酱SendKey
    interval = Column(Integer, default=30)  # 监控间隔（秒）
