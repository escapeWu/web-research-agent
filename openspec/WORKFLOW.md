# OpenSpec Workflow Guide

## 创建新变更

```bash
# 创建变更目录
mkdir -p openspec/changes/<change-id>/specs

# 必需文件:
# - proposal.md: 变更提案描述
# - tasks.md: 可执行任务列表
# - specs/<domain>/spec.md: Delta 规格 (ADDED/MODIFIED/REMOVED)
```

## 变更模板

### proposal.md
```markdown
# <Change Title>

## Problem
<问题描述>

## Solution
<解决方案>

## Affected Domains
- [ ] backend
- [ ] frontend
```

### tasks.md
```markdown
# Tasks

- [ ] Task 1: <描述>
- [ ] Task 2: <描述>
```

### specs/<domain>/spec.md (Delta)
```markdown
# <Domain> Delta

## ADDED Requirements

### Requirement: <Name>
<行为描述，使用 SHALL/MUST>

#### Scenario: <Name>
GIVEN <前置条件>
WHEN <触发动作>
THEN <期望结果，使用 SHALL/MUST>

## MODIFIED Requirements
...

## REMOVED Requirements
...
```

## 验证变更

```bash
# 使用 Claude Code CCG 命令
/ccg:spec-research <change-id>   # 需求研究
/ccg:spec-plan <change-id>       # 生成执行计划
/ccg:spec-impl <change-id>       # 执行实施
/ccg:spec-review <change-id>     # 合规审查
```

## 归档完成的变更

变更完成后，将 delta 规格合并到主规格文件中。
