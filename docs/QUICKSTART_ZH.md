# 5 分钟上手中文版

这是安装用户的路径：先确认环境，再跑内置 demo，最后接入真实 filelist。

## 0. 安装

```bash
pip install sv_query
# 仓库开发：
pip install -e ".[dev]"
```

## 1. 检查环境

```bash
sv_query --version
sv_query doctor --json
```

`doctor` 会检查 Python、pyslang、打包的 agent skill 和 demo fixture。
失败时看 [ERROR_RUNBOOK_ZH](agent/ERROR_RUNBOOK_ZH.md)。

## 2. 第一次成功查询

```bash
sv_query demo --json
```

期望：

```json
{"ok": true, "result": {"drivers": ["demo.y"]}}
```

`demo` 使用 wheel 内置 fixture，不需要先 checkout 仓库。

仓库开发时可用 scheduler fixture：

```bash
export FL=sim/tests/fixtures/scheduler_minimal/filelist.f
sv_query drivers Scheduler_minimal.s0_reg --filelist "$FL" --json
```

## 3. 看命令面

```bash
sv_query capabilities --json --recommended
sv_query capabilities --json
```

重点看 `layer`、`envelope`、`recommended`、`json_contract.session`；
不要依赖过期的命令清单。

## 4. 查询真实 filelist

```bash
sv_query stats --filelist design.f --json
sv_query graph nodes --filelist design.f --match "state" --json
sv_query trace lookup --filelist design.f --path "top.u.state" --json
```

单文件用 `--file`；filelist 一律用 `--filelist`。

## 5. 跟踪一个信号

```bash
sv_query drivers top.u.state --filelist design.f --depth 1 --json
sv_query loads   top.u.state --filelist design.f --depth 1 --json
sv_query trace evidence top.u.state --filelist design.f --json
sv_query verify claim --filelist design.f --json \
  --claim '{"type":"driver","signal":"top.u.state","driver":"top.u.next"}'
```

规则：

- `ok=true` 空结果也是数据，不是“不存在”的证明；
- `found=false` / `unknown` 不等于 false；
- `drivers count=0` 先查 graph/connections，再判断 undriven；
- 总线结果先看 `bit_nodes` / `bit_node_paths`。

## 6. 使用 agent skill

```bash
sv_query skill --print
sv_query skill --install ~/.skills/sv-query
sv_query skill --check ~/.skills/sv-query --json
```

canonical skill 也在 wheel 内；`--check` 返回 `current`、`stale` 或
`E_SKILL_NOT_FOUND`。

## 7. 重复查询

```bash
sv_query snapshot save top.sv --filelist design.f --tag before --json
sv_query drivers top.u.state --from-snapshot before --depth 1 --json
```

或本地 session：

```bash
sv_query session --serve
```

## 8. 失败时

`--json` 的 usage 错误（`E_USAGE`）会带：

```text
error_code / hint / next / doc / retryable
```

先运行：

```bash
sv_query doctor --json
sv_query stats --filelist design.f --json
```

完整表：[ERROR_RUNBOOK_ZH](agent/ERROR_RUNBOOK_ZH.md)。
English: [QUICKSTART](QUICKSTART.md)。

下一步：[USER_GUIDE](USER_GUIDE.md) · [BETA_CONTRACT](BETA_CONTRACT.md) ·
[KNOWN_LIMITATIONS](KNOWN_LIMITATIONS.md)
