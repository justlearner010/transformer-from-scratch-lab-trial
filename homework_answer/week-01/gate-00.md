---
course_id: transformer-from-scratch
phase_id: week-01
gate_id: week-01-gate-0
template_version: 1
---

> **本 Gate 提交格式**
>
> 必填栏目：闭卷答案、推导或机制解释、提交自检
>
> 附件：可选

# Gate 0 作答

> 任务：闭卷写出 Q、K、V、QK^T、weights 和 weights@V 的 shape。
>
> 检查点：shape 是否闭合；是否能解释 K.T

## 闭卷答案

<!-- 请独立填写 -->
- Q,K,V的shape：(4,2)
- Q@K.T的shape：(4,4)
- weights的shape:(3,4)
- weights @ V 的 shape:(3,2)

-score[i,j]中 i和j分别指向
-i:当前正在生成表示的query位置，也就是“谁在查找信息”
-j:被比较的key位置，也就是”去哪里寻找信息“

- score本身在上下文中没有对词的重要性的判断，通过value加权得到该token在实际语句中的重要程度
## 推导或机制解释

<!-- 请独立填写 -->
K.T:无法解释


## 手写与其他附件

<!-- 可选：填写本 Gate 附件的仓库相对链接；没有附件可留空 -->

## 提交自检

<!-- 请填写：是否先独立作答、是否已手动 commit -->
已经手动提交