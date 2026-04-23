"""项目启动入口。

使用方式：
1. 安装依赖：pip install -r requirements.txt
2. 初始化数据库：python scripts/init_db.py
3. 启动项目：python run.py
4. 指定端口启动：PORT=5001 python run.py
"""

import os

from app import create_app

# 通过应用工厂创建 Flask 实例，便于未来扩展不同环境配置。
app = create_app()


if __name__ == "__main__":
    # 允许通过环境变量 PORT 指定启动端口，解决 5000 被占用场景。
    port = int(os.getenv("PORT", "5000"))
    # debug 在开发环境开启；生产环境应通过 Gunicorn 启动并关闭 debug。
    app.run(host="0.0.0.0", port=port, debug=True)
