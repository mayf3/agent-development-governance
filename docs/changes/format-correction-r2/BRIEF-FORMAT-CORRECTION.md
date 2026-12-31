# 合同式交办：validate_spec_transition.py 历史格式更正分类（Owner 裁定 A，2026-11-07）

## 权威依据
Owner 裁定 2026-11-07（A）：一次性修复锁定校验器，增加极窄可验证的历史格式更正分类+回归测试；经上游审查/版本化分发/消费者重新采用更新。约束：仅对象式→[] 的纯格式更正；不提供通用 force/skip；一般 supersedes 不可变性不变。

## 缺陷（精确坐标）
`.agents/tools/validate_spec_transition.py`:
- L139-141: `old_status in {accepted,superseded}` 时 `candidate.supersedes != base.supersedes` → "mutates accepted supersedes metadata"——不区分非法格式更正与语义变更
- L91-93: 记录级校验要求 supersedes 为数组——base 中已存在的非法对象式记录也会报错

## 修复设计（窄分类）
1. **记录级**（L91-93）：`supersedes` 为 dict（对象式非法形态）时，不再报 "is not an array"，改记入 `format_correction_candidates`（该记录被识别为待更正历史非法形态）；其他非列表类型（str/int 等）仍报错
2. **变更级**（L139-141）：当 `old_supersedes` 为 dict（非法形态）且 `new_supersedes == []`（合法空列表）→ 归类 `FORMAT_CORRECTION`（记入返回结果的 corrections 清单，不报错）；其余一切变更仍报 "mutates accepted supersedes metadata"
3. 边界：对象式→非空列表 = 仍违规；列表→任何变化 = 仍违规；对象式→对象式 = 仍违规

## 测试（RED→GREEN）
新增测试文件或既有测试扩充：
- RED（修前）：accepted 记录 supersedes 对象式→[] → rc1 "mutates accepted supersedes metadata"
- GREEN（修后）：同一输入 → rc0 + corrections 清单含 FORMAT_CORRECTION
- 负向：对象式→非空列表 rc1；列表→列表变更 rc1；对象式→对象式 rc1
- 既有全部测试不回退

## 交付
- 修复 + 测试 + `distribution/manifest.json` 重建（build_manifest.py）+ VERSION 1.0.2→1.0.3
- 提交 push + PR（标题 validate: historical format-correction classification；**不合并**——上游审查由监管按裁定执行）
- RECEIPT-FORMAT-CORRECTION.md（RED→GREEN 原文、diff、manifest 变更）

## 红线
仅此窄分类；不加 force/skip/迁移开关；不改其他校验逻辑；失败即停写 STOPPED-FORMAT-CORRECTION.md
