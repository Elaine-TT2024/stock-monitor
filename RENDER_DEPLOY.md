# 用于Render.com部署的配置文件

## 部署说明

此应用已配置为可在 Render.com 上免费部署。

### 部署步骤：

1. 访问 https://render.com 并使用邮箱注册
2. 创建新的 Web Service
3. 连接到你的 GitHub 仓库
4. 设置如下配置：
   - Build Command: pip install -r requirements.txt
   - Start Command: python app.py
   - Environment: Python 3.9+

### 注意：
- 免费版 Render.com 会在15分钟无访问后休眠
- 股票监控功能需要服务持续运行
- 建议使用付费版本或备用方案
