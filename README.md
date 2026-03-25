<<<<<<< HEAD
# awdp 平台（Flask）

轻量级 AWDP 平台骨架，基于 Flask，实现用户注册/登录与题目展示。快速上手：

1. 创建虚拟环境并安装依赖：

```powershell
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

2. 初始化数据库：

```powershell
python run.py init-db
```

3. 启动：

```powershell
python run.py run
```

Docker:

1. 构建镜像并运行（可选）：

```powershell
docker build -t awdp:latest .
docker run -p 5000:5000 awdp:latest
```

2. 或使用 `docker-compose`（开发模式，绑定工作目录）：

```powershell
docker-compose up --build
```

学生端与管理员端说明：
- 学生端：浏览题目列表，点击题目进入详情页提交 Flag。提交正确时首次提交将为用户加分。
- 管理端：访问 `/admin`（需要管理员账号）。管理员可查看题目和提交记录；创建题目请登录管理员账号并访问“添加题目”。

初始化数据库（若已存在 admin 用户会被安全处理）：

```powershell
python run.py init-db
```

防守系统说明（上传 tar.gz 并在容器中用官方 exp 检测）:

- 学生在题目详情页或防守上传页上传一个包含 `Dockerfile` 的 `.tar.gz` 防护包（平台会把包解压并用 `docker build` 构建镜像）。
- 管理员需为题目在 `Challenge.exp_cmd` 字段配置官方 exp 命令（该命令会在宿主机上执行，与运行的容器交互，返回码 `0` 表示攻击成功）。
- 平台提供 `evaluate_defense.py` CLI 脚本用于评估指定的上传记录：

```powershell
python evaluate_defense.py <defense_id>
```

- 该脚本会：解压上传包 -> `docker build` -> `docker run` 容器 -> 执行 `exp_cmd` -> 根据 exp 返回码标记防守结果（`failed` 表示被攻破，`success` 表示防守成功）。

- 警告：运行上传包中的代码和构建镜像存在安全风险，请只在受限/隔离环境或受信任上传下运行评估。
- 该脚本会：解压上传包 -> `docker build` -> `docker run` 容器 -> 执行 `exp_cmd` -> 根据 exp 返回码标记防守结果（`failed` 表示被攻破，`success` 表示防守成功）。
