# Data Formulator Local Kit（中文）

把 [Data Formulator](https://github.com/microsoft/data-formulator) 接到**本地部署的
OpenAI 兼容端点**（llama.cpp、vLLM、SGLang、LM Studio、Ollama 都行），并提供一套不开网页
也能跑分析任务的脚本。

Data Formulator 是微软研究院的 MIT 研究原型：把自然语言问题变成 Python、图表和报告，
模型调用统一走 LiteLLM，本地 provider 靠环境变量注册。这个仓库只做两件事：把那几个环境
变量和四个 HTTP 调用包起来，让你少踩坑。

> 定位：**研究辅助工具**，不是产品，与微软无关。Data Formulator 本身还在 beta（写作时为 0.8.0b1）。

English version: [README.md](README.md)

## 内容

| 文件 | 作用 |
|---|---|
| `scripts/serve.py` | 启动 Data Formulator，并把本地端点注册成 provider |
| `scripts/ask.py` | 建 workspace、传 CSV、问一个问题、打印事件流 |
| `dflocal/client.py` | 只用标准库的 HTTP 客户端（sessions / tables / analyst-streaming） |
| `scripts/bootstrap_duckdb_ml.sh` | 把 DuckDB 钉到社区仓库有货的版本，并预装 `ml` 扩展 |
| `scripts/bench_duckdb.py` | 复现下面那组 DuckDB 聚合数字 |

## 快速开始

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt          # data_formulator==0.8.0b1, duckdb==2.0.1

# 1) 启动，把本地模型注册成 provider "loyal"
python scripts/serve.py --provider loyal \
    --api-base http://127.0.0.1:8034/v1 --models loyal --port 5567

# 2) 另开一个终端：上传示例 CSV 并提问
python scripts/ask.py --csv examples/sales.csv --table sales \
    --model-id global-loyal-loyal \
    --question "用柱状图展示各区域总收入，并指出最高的区域"
```

`ask.py` 会逐条打印 `tool_start` / `tool_result` / `chart` / `completion`，没有最终回答就
返回非零；加 `--events-out run.ndjson` 可保留原始事件流。只用网页也行 —— 执行完第 1 步，
打开 `http://127.0.0.1:5567` 选模型即可。

## 实测数字

2026-12-18 实测，Data Formulator 0.8.0b1 + 27B 三值模型（6.16 GB GGUF）。单次运行、
特定硬件，只当量级参考。

| 环境 | 任务 | 墙钟 |
|---|---|---|
| RTX 4090，65K 上下文，q8_0 KV | 48 行 CSV，一张图 | 17.4 s |
| RTX 4090，同上 | 100 万行 CSV，一张图 | 49.1 s（5 次工具、2 次出图失败） |
| EPYC 7T83，128 线程，纯 CPU | 解码 | 9.4 tok/s |
| Apple M3 Ultra，CPU 构建 | 解码 | 13.7–14.6 tok/s |
| 8 vCPU WSL，DuckDB 2.0.1 | 2000 万行 parquet 分组 | 32–39 ms |

一个会话的首个请求提示词是 8,804 token：预填这段是显卡用户最无感、纯 CPU 用户最吃力的部分
（按 80 tok/s 的预填算约 110 秒）。

## 会咬人的地方

详见 [docs/PITFALLS.md](docs/PITFALLS.md)。一句话版：

1. `sessions/create` 之后所有请求都要带 `X-Workspace-Id`，否则报 "No active workspace"。
2. 数据加载器导入硬上限 200 万行（`MAX_IMPORT_ROWS`）；文件上传不设行数限制，但界面只展示 1 万行。
3. 沙箱禁网禁写，agent 代码里 `INSTALL ml FROM community` 必然失败；先在宿主环境预装，再 `LOAD ml`。
4. duckdb-ml 的模型是进程内状态，沙箱是两个热 worker 的池 —— 训练和预测必须写在同一个脚本里。
5. 瓶颈通常在模型侧：27B 级能跑通 agent 循环，7–8B 在 join 和结构化输出上不可靠；模型记错库 API 时会触发修复轮。

## 许可证

MIT。Data Formulator 是微软的独立项目，遵循它自己的 MIT 许可。
