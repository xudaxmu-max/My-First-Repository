# 首届海洋领域全国重点实验室研究生学术论坛官网

本项目使用 **Python + Flask + HTML/CSS + JavaScript** 实现论坛官网，首期目标包括：
- 前台宣传展示（首页、论坛介绍、公告、日程、联系我们）
- 在线报名
- 投稿上传（含附件）
- 后台管理（报名、投稿、公告、日程、文件下载）
- 后台导出（报名/投稿 Excel）

## 一、环境要求
- Python 3.10+
- macOS / Linux / Windows 均可

## 二、快速启动
1. 安装依赖
```bash
pip install -r requirements.txt
```

2. 初始化数据库与初始数据
```bash
python scripts/init_db.py
```

3. 启动项目
```bash
python run.py
```

如果 `5000` 端口被系统占用，可改用其它端口：
```bash
PORT=5001 python run.py
```

4. 浏览器访问
- 前台首页：`http://127.0.0.1:5000/`（若改端口请替换为对应端口）
- 组织机构页：`http://127.0.0.1:5000/organizers`
- 统一登录/注册：`http://127.0.0.1:5000/auth`（若改端口请替换为对应端口）
- 后台入口（兼容跳转）：`http://127.0.0.1:5000/admin/login`（会自动跳转到统一登录页并选择管理员身份）
- 健康检查：`http://127.0.0.1:5000/healthz`

## 三、默认管理员账号（首次初始化）
- 用户名：`admin`
- 密码：`Admin@123456`

> 建议初始化后立即在数据库中修改管理员密码。

## 四、目录说明
- `app/`：应用主目录
- `app/blueprints/public/`：前台路由
- `app/blueprints/admin/`：后台路由
- `app/models/`：数据库模型
- `app/templates/`：Jinja2 模板
- `app/static/`：静态资源
- `uploads/submissions/`：投稿附件存储目录
- `scripts/init_db.py`：数据库初始化与基础数据导入脚本

## 五、第二轮已实现功能
- 后台日程管理：支持新增、编辑、删除、筛选与前台可见控制
- 公告富文本：后台支持 Quill 编辑，保存前自动 HTML 安全清洗
- Excel 导出：支持报名列表与投稿列表一键导出 `.xlsx`

## 六、第三轮（内容运营）已实现功能
- 重要日期：前台展示 + 后台管理（增删改）
- 议题专题：前台展示 + 后台管理（增删改）
- 交通与住宿：前台展示 + 后台管理（增删改）
- 常见问题 FAQ：前台展示 + 后台管理（增删改）
- 首页模块化配置：支持模块开关、排序、标题/副标题改写
- 首页模块拖拽排序：后台可视化拖拽后批量保存顺序
- 组织机构：前台展示 + 后台管理（单位名称/角色/Logo/排序）
- 视觉升级：重要日期/议题专题/交通住宿/FAQ 页面升级为学术会议风格

## 七、认证入口改造（登录/注册一体）
- 新增统一认证页面：`/auth`（登录 / 注册页签切换）
- 顶部导航已移除“后台入口”直达，改为“登录/注册”
- 登录页支持身份选择：参会用户 / 后台管理员
- 后台管理员请在登录页中选择“后台管理员”后登录进入

## 八、邮箱验证码注册与找回密码
- 新增接口：`POST /auth/send-code`（支持注册与重置密码用途）
- 注册流程：邮箱 + 验证码 + 密码
- 找回密码流程：邮箱 + 验证码 + 新密码
- 风控策略：发送冷却、邮箱日上限、IP小时上限、验证码过期控制
- 开发模式：当邮件未配置且 `MAIL_DEBUG_PRINT_CODE=true` 时，页面会显示开发验证码用于联调

## 九、多 SMTP 配置（主备切换）
- 支持同时配置多个发件邮箱通道，并在发送失败时自动故障切换
- 支持按用途路由：可让注册验证码与重置密码验证码走不同通道

示例：
```env
MAIL_PROVIDERS=qq,school,backup

MAIL_PROVIDER_QQ_HOST=smtp.qq.com
MAIL_PROVIDER_QQ_PORT=465
MAIL_PROVIDER_QQ_USERNAME=xxx@qq.com
MAIL_PROVIDER_QQ_PASSWORD=qq_smtp_auth_code
MAIL_PROVIDER_QQ_FROM=xxx@qq.com
MAIL_PROVIDER_QQ_USE_TLS=false

MAIL_PROVIDER_SCHOOL_HOST=smtp.office365.com
MAIL_PROVIDER_SCHOOL_PORT=587
MAIL_PROVIDER_SCHOOL_USERNAME=xxx@stu.xxx.edu.cn
MAIL_PROVIDER_SCHOOL_PASSWORD=school_app_password
MAIL_PROVIDER_SCHOOL_FROM=xxx@stu.xxx.edu.cn
MAIL_PROVIDER_SCHOOL_USE_TLS=true

MAIL_PROVIDER_BACKUP_HOST=smtp.163.com
MAIL_PROVIDER_BACKUP_PORT=465
MAIL_PROVIDER_BACKUP_USERNAME=xxx@163.com
MAIL_PROVIDER_BACKUP_PASSWORD=163_auth_code
MAIL_PROVIDER_BACKUP_FROM=xxx@163.com
MAIL_PROVIDER_BACKUP_USE_TLS=false

# 全局优先顺序
MAIL_PROVIDER_PRIORITY=qq,school,backup
# 按用途路由（register / reset_password / default）
MAIL_PURPOSE_PROVIDER_MAP=register:school,qq;reset_password:qq,backup;default:qq
```

## 十、素材接入流水线（封面图/主视觉图）
- 后台不再要求手填图片链接，改为直接上传图片文件。
- 支持上传格式：`jpg/jpeg/png/webp`
- 上传后自动生成：
1. WebP 主图（用于前台展示）
2. WebP 缩略图（用于后台预览）
- 已接入模块：
1. 议题专题封面图（后台：`/admin/topics`）
2. 交通住宿配图（后台：`/admin/travel-infos`）
3. 首页主视觉图（后台：`/admin/assets/hero`）
4. 组织机构 Logo（后台：`/admin/organizers`）

说明：
- 素材默认存储在 `app/static/uploads/media/`
- 首页主视觉采用固定命名，上传后前台首页立即生效（自动附带版本号防缓存）
- 替换图片时会自动清理上一版生成文件，避免冗余

### 批量导入 images 目录素材
若你将设计图统一放在项目根目录 `images/`，可直接运行：

```bash
python scripts/import_images_assets.py
```

脚本会自动完成：
1. 主视觉、日程背景、交通地图导入
2. 公告封面/校园图/议题图序列导入
3. 自动回填议题专题与交通住宿的图片字段
