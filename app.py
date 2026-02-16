"""
自选股监控提醒系统 - Flask后端
功能：提供API接口、股票数据获取、监控调度、微信推送
"""
from flask import Flask, render_template, jsonify, request
from flask_cors import CORS
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, scoped_session
from models import Base, Stock, Settings
from scheduler import start_scheduler, stop_scheduler
import requests
import threading
import time

app = Flask(__name__)
CORS(app)

# 数据库配置
DATABASE_URL = 'sqlite:///stocks.db'
engine = create_engine(DATABASE_URL, echo=False)
Session = scoped_session(sessionmaker(bind=engine))

# 确保数据库表存在
Base.metadata.create_all(engine)


def get_session():
    """获取数据库会话"""
    return Session()


@app.route('/')
def index():
    """渲染主页面"""
    return render_template('index.html')


# ==================== 股票API接口 ====================

@app.route('/api/stocks', methods=['GET'])
def get_stocks():
    """获取所有自选股"""
    session = get_session()
    try:
        stocks = session.query(Stock).all()
        result = []
        for stock in stocks:
            result.append({
                'id': stock.id,
                'code': stock.code,
                'name': stock.name,
                'target_high': stock.target_high,
                'target_low': stock.target_low,
                'is_active': stock.is_active,
                'current_price': stock.current_price,
                'change_percent': stock.change_percent,
                'last_alert_time': stock.last_alert_time.isoformat() if stock.last_alert_time else None
            })
        return jsonify(result)
    finally:
        session.close()


@app.route('/api/stocks', methods=['POST'])
def add_stock():
    """添加自选股"""
    session = get_session()
    try:
        data = request.json
        code = data.get('code', '').strip().lower()
        
        # 自动添加市场前缀
        if not code.startswith(('sh', 'sz')):
            if code.startswith('6'):
                code = 'sh' + code
            else:
                code = 'sz' + code
        
        # 获取股票名称
        name = get_stock_name(code)
        if not name:
            return jsonify({'error': '股票代码无效或不存在'}), 400
        
        # 检查是否已存在
        existing = session.query(Stock).filter_by(code=code).first()
        if existing:
            return jsonify({'error': '该股票已在监控列表中'}), 400
        
        stock = Stock(
            code=code,
            name=name,
            target_high=data.get('target_high'),
            target_low=data.get('target_low'),
            is_active=True
        )
        session.add(stock)
        session.commit()
        
        return jsonify({'message': '添加成功', 'stock': {
            'id': stock.id,
            'code': stock.code,
            'name': stock.name
        }})
    except Exception as e:
        session.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        session.close()


@app.route('/api/stocks/<int:stock_id>', methods=['PUT'])
def update_stock(stock_id):
    """更新自选股条件"""
    session = get_session()
    try:
        stock = session.query(Stock).get(stock_id)
        if not stock:
            return jsonify({'error': '股票不存在'}), 404
        
        data = request.json
        if 'target_high' in data:
            stock.target_high = data['target_high']
        if 'target_low' in data:
            stock.target_low = data['target_low']
        if 'is_active' in data:
            stock.is_active = data['is_active']
        
        session.commit()
        return jsonify({'message': '更新成功'})
    except Exception as e:
        session.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        session.close()


@app.route('/api/stocks/<int:stock_id>', methods=['DELETE'])
def delete_stock(stock_id):
    """删除自选股"""
    session = get_session()
    try:
        stock = session.query(Stock).get(stock_id)
        if not stock:
            return jsonify({'error': '股票不存在'}), 404
        
        session.delete(stock)
        session.commit()
        return jsonify({'message': '删除成功'})
    except Exception as e:
        session.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        session.close()


# ==================== 设置API接口 ====================

@app.route('/api/settings', methods=['GET'])
def get_settings():
    """获取设置"""
    session = get_session()
    try:
        settings = session.query(Settings).first()
        if not settings:
            return jsonify({'sendkey': '', 'interval': 30})
        return jsonify({
            'sendkey': settings.sendkey or '',
            'interval': settings.interval
        })
    finally:
        session.close()


@app.route('/api/settings', methods=['POST'])
def save_settings():
    """保存设置"""
    session = get_session()
    try:
        data = request.json
        settings = session.query(Settings).first()
        
        if not settings:
            settings = Settings()
            session.add(settings)
        
        if 'sendkey' in data:
            settings.sendkey = data['sendkey']
        if 'interval' in data:
            settings.interval = data['interval']
        
        session.commit()
        return jsonify({'message': '设置已保存'})
    except Exception as e:
        session.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        session.close()


@app.route('/api/settings/test', methods=['POST'])
def test_notification():
    """测试微信推送"""
    session = get_session()
    try:
        settings = session.query(Settings).first()
        if not settings or not settings.sendkey:
            return jsonify({'error': '请先配置Server酱SendKey'}), 400
        
        # 发送测试消息
        url = f"https://sctapi.ftqq.com/{settings.sendkey}.send"
        data = {
            'title': '🛡️ 自选股监控提醒 - 测试消息',
            'content': '恭喜！微信推送配置成功！\n\n您现在可以添加自选股并设置监控条件了。',
            'channel': 9  # 微信通知
        }
        
        response = requests.post(url, data=data, timeout=10)
        result = response.json()
        
        if result.get('code') == 0:
            return jsonify({'message': '测试消息发送成功！请检查微信'})
        else:
            return jsonify({'error': result.get('message', '发送失败')}), 400
            
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        session.close()


# ==================== 股票数据获取 ====================

def get_stock_name(code):
    """获取股票名称"""
    try:
        url = f'http://hq.sinajs.cn/list={code}'
        response = requests.get(url, timeout=5)
        text = response.text
        
        if 'var hq_str_' in text:
            # 解析股票名称
            parts = text.split('"')[1].split(',')
            return parts[0] if parts else None
        return None
    except:
        return None


def fetch_stock_price(code):
    """获取股票实时价格"""
    try:
        url = f'http://hq.sinajs.cn/list={code}'
        response = requests.get(url, timeout=5)
        text = response.text
        
        if 'var hq_str_' in text:
            parts = text.split('"')[1].split(',')
            if len(parts) > 1:
                # 返回 (当前价格, 涨跌百分比, 股票名称)
                current_price = float(parts[1]) if parts[1] else 0
                change_percent = float(parts[2]) if parts[2] else 0
                name = parts[0]
                return current_price, change_percent, name
        return None, 0, None
    except:
        return None, 0, None


# ==================== 启动入口 ====================

if __name__ == '__main__':
    # 启动监控调度器
    start_scheduler()
    
    # 启动Flask应用
    app.run(host='0.0.0.0', port=5000, debug=True, use_reloader=False)
