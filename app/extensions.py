"""扩展对象集中定义。

将第三方扩展实例统一放在这里，避免循环导入，
并方便在应用工厂中统一初始化。
"""

from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy

# SQLAlchemy ORM 扩展，用于模型定义与数据库操作。
db = SQLAlchemy()

# 数据库迁移扩展，后续可结合 flask db 命令进行版本化迁移。
migrate = Migrate()
