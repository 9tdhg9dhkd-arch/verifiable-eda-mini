# verifiable-eda-mini

一个轻量、零外部依赖的 Python 工具包，用于演示面向**硬件代码与 EDA 智能体（Hardware / EDA Coding Agents）的可验证执行与多轮修复闭环**：

1. **两层 Verilog 自动验证（`verilog_verifier.py`）**：先跑快验证（纯 Python 静态预检 + `verilator --lint-only`）拦掉语法、缺 `endmodule`、时序块阻塞赋值等低级错误，再进功能仿真（`iverilog` + `vvp`），并将原始编译/仿真日志解析为带文件名、行号和错误码的结构化 JSON，方便直接喂回给 Agent 修复。
2. **KiCad DRC 校验与原理图解析（`kicad_drc.py`）**：解析 `kicad-cli pcb drc --format json` 报告并按规则类型聚合可操作修复建议，将每份校验结果与产物 SHA-256 哈希绑定以防陈旧产物作弊；同时支持直接解析 `.kicad_sch` S-expression 原理图中的器件、网络标签和走线结构。
3. **封闭式多轮验证修复 Harness（`repair_loop.py`）**：解耦“候选生成”与“独立验证”的通用 `生成 → 校验 → 结构化反馈 → 迭代修复` 循环，完整记录每轮产物哈希与诊断轨迹，内置无 API Key 即可运行的 3 轮离线自动修复 Demo。

## 闭环架构

```text
任务规格 / 工程契约
         │
         ▼
  ┌──────────────┐        结构化报错反馈         ┌──────────────────────────┐
  │  LLM / Agent │ ◀──────────────────────────── │      独立规则校验器       │
  │  （候选生成） │ ────────────────────────────▶ │  • Verilog 静态检查+仿真 │
  └──────────────┘       候选 RTL / PCB 产物     │  • KiCad DRC + SHA-256   │
                                                 └──────────────────────────┘
                                                              │
                                                     通过校验（哈希绑定）
                                                              ▼
                                                      可验证高质量轨迹
```

## 快速开始

```bash
# 1. 运行全部单元测试（仅需 Python 3.10+ 标准库，无需安装任何外部包）
python -m unittest discover -s tests -v

# 2. 解析示例 KiCad DRC JSON 报告，生成给 PCB Agent 消费的结构化反馈
python -m verifiable_eda.kicad_drc --json examples/kicad/sample_drc_report.json

# 3. 解析示例 .kicad_sch 原理图 S-expression 结构
python -m verifiable_eda.kicad_drc --inspect-sch examples/kicad/minimal_demo.kicad_sch

# 4. 运行 3 轮离线多轮 RTL 自动修复演示（无需 API Key）
python scripts/run_offline_repair_demo.py
```

### 接入真实 EDA 仿真与检查工具

若本机已将 `verilator`、`iverilog`/`vvp` 或 `kicad-cli` 加入 `PATH`（例如 Linux/WSL 下执行 `sudo apt install verilator iverilog`），可直接跑真实硬件验证：

```bash
python -m verifiable_eda.verilog_verifier examples/verilog/counter.v examples/verilog/tb_counter.v
python -m verifiable_eda.kicad_drc --pcb path/to/your_board.kicad_pcb
```

## 目录结构

```text
verifiable-eda-mini/
├── verifiable_eda/
│   ├── __init__.py
│   ├── verilog_verifier.py   # 两层 Verilator lint + iverilog 仿真 + 日志解析 + RTL 预检
│   ├── kicad_drc.py          # KiCad DRC JSON 聚合、SHA-256 绑定与 .kicad_sch 解析
│   └── repair_loop.py        # 多轮验证修复 Harness 与轨迹记录
├── examples/
│   ├── verilog/              # 计数器、1011 状态机、同步 FIFO 及其 Testbench
│   └── kicad/                # 示例 DRC JSON 报告与最小 .kicad_sch 原理图
├── scripts/
│   └── run_offline_repair_demo.py
├── tests/
│   └── test_verifiable_eda.py
├── pyproject.toml
├── LICENSE
└── README.md
```

## 开源协议

MIT License，详见 [LICENSE](LICENSE)。
