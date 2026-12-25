<div align="center">

# 🔍 GameTable QA Lint

**零第三方运行时依赖的游戏配置表（JSON / CSV）静态巡检与数值防呆 QA 引擎**

[![GameTable QA Lint CI](https://github.com/KAMIJOKAMIKO/gametable-qa-lint/actions/workflows/ci.yml/badge.svg)](https://github.com/KAMIJOKAMIKO/gametable-qa-lint/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776ab?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![Dependencies](https://img.shields.io/badge/Runtime_Deps-Zero_(Stdlib_Only)-10b981?style=flat-square)](#)
[![License](https://img.shields.io/badge/License-MIT-f59e0b?style=flat-square)](./LICENSE)

> 沉淀自 RPG 回合制游戏 QA 实战（[Immuno-Rail](https://github.com/KAMIJOKAMIKO/immuno-rail-qa)）：在代码跑进战斗循环之前，用声明式静态规则一次性拦截导表外键断链、敌方技能打队友、0 速度除零崩溃、掉率超 100% 与缺失美术资源等经典线上事故。

</div>

---

## 🎯 解决哪些真实游戏 QA 导表痛点？

| 巡检维度 | 规则键名 | 拦截的经典线上事故 |
| :--- | :--- | :--- |
| **主键唯一性** | `id_field` (`unique_id`) | 策划合表误复制同 ID 导致后者静默覆盖前者 |
| **必填与类型** | `required_fields` / `types` | CSV 漏填或把数值写成字符串引发客户端 `NaN` 传播 |
| **数值安全边界** | `ranges` (`min`/`max`/`gt`/`lt`) | `spd = 0` 触发 `10000 / spd` 除零死循环、暴击率 `> 1.0`、负血量 |
| **枚举合法性** | `enums` | 属性弱点/目标类型拼写错误导致克制判定静默失效 |
| **跨表外键校验** | `foreign_keys` (`scalar`/`list`/`dict_values`) | 角色引用已删除技能、技能挂不存在的 Buff（支持点路径如 `apply_buff.buff_id`） |
| **语义条件防呆** | `conditional_rules` | 敌方攻击技能误配成 `ally_single` 造成“怪打自己人”（真实案例复盘自 `Immuno-Rail BUG-001`） |
| **概率和闭环校验** | `group_sum_checks` | 抽卡/宝箱掉落池按 `pool_id` 分组求和偏离 `1.0` |
| **静态资源存在性** | `asset_paths` | 角色立绘/精灵路径失效或空文件导致进战白框 |

---

## 🚀 快速上手

### 1. 安装（纯标准库，秒装）

```bash
pip install -e .
```

或免安装直接以模块方式运行：

```bash
python -m gametable_lint examples/clean_rpg/rules.json
```

### 2. 体验“正常表通过”与“经典缺陷表拦截”

```bash
# ✅ 校验合规 RPG 配置表（JSON + CSV + 静态精灵资源）
gametable-lint examples/clean_rpg/rules.json

# ❌ 校验含 10 项典型配表缺陷的演示表，并同时输出 Markdown 与暗色 HTML 报告
gametable-lint examples/buggy_rpg/rules.json \
  --md-out reports/lint_summary.md \
  --html-out reports/lint_report.html
```

示例拦截输出：

```text
============================================================================
  GameTable QA Lint | Project: Starblade RPG (Buggy QA Demo) | Status: FAIL
  Tables: 4 | Rows: 7 | Errors: 10 | Warnings: 0
============================================================================
  [01] [ERROR] (unique_id) units::hero_01.id -> Duplicate primary key 'hero_01'
  [02] [ERROR] (foreign_key) skills::boss_friendly_fire.apply_buff.buff_id -> Broken reference 'missing_poison_buff' not found in table 'buffs'
  [03] [ERROR] (semantic:enemy_attack_must_target_opponent) skills::boss_friendly_fire.target_type -> Enemy damage skill must target opponent_* (prevents friendly-fire semantic bug)
  [04] [ERROR] (range_check) units::hero_01.spd -> Value 0.0 must be strictly > 0
  [05] [ERROR] (range_check) units::hero_01.crit_rate -> Value 1.35 > max 1.0
  [06] [ERROR] (foreign_key) units::hero_01.skills -> Broken reference 'undefined_ult_skill' not found in table 'skills'
  [07] [ERROR] (asset_exists) units::hero_01.sprite -> Referenced asset missing or empty: 'sprites/does_not_exist.png'
  [08] [ERROR] (range_check) units::hero_01.max_hp -> Value -100.0 must be strictly > 0
  [09] [ERROR] (enum_check) units::hero_01.element -> Invalid enum value 'unknown_elem'; allowed: ['fire', 'ice', 'imaginary', 'physical', 'quantum']
  [10] [ERROR] (group_sum) drops::pool_id=broken_pool.drop_rate -> Group 'broken_pool' sum of 'drop_rate' is 1.250000, expected 1.000000 (±0.0001)
============================================================================
```

---

## ⚙️ 接入 GitHub Actions CI

在游戏项目 CI 中加入一步，即可在每次策划提交配表 PR 时自动输出表格化缺陷摘要并卡点拦截：

```yaml
- name: Static Config Table QA Lint
  run: |
    gametable-lint config/rules.json --md-out lint_summary.md
    cat lint_summary.md >> "$GITHUB_STEP_SUMMARY"
```

---

## 🧪 运行单元测试

```bash
pytest -v
```

---

## 🔗 关联项目

- 🎮 **[immuno-rail-qa](https://github.com/KAMIJOKAMIKO/immuno-rail-qa)** — 《免疫星轨：最后的微光》星铁风 2.5D 回合制网页游戏与工业级 QA 工程作品集（本工具规则设计来源）
