# JobMatchAgent

极简部署步骤（仓库已包含 `backend/jobmatch.db` 数据库文件）。

## 1. 启动后端

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -e .
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

## 2. 启动前端

新开一个终端：

```bash
cd frontend
npm install
npm run dev -- --hostname 127.0.0.1 --port 3000
```

## 3. 访问项目

打开 `http://127.0.0.1:3000`
