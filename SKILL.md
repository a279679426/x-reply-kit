---
name: x-reply-kit
description: 对已有的公开帖子样本进行时效筛选、排序与去重，整理待人工审核的评论草稿。
---

# X Reply Kit

1. 使用用户提供的 JSON 样本。先确认时间和链接有效，按主题标记 ai_relevant 或 social_relevant。
2. 按 README 的命令运行 scripts/rank_candidates.py，核对 candidates 与 excluded 中的理由。
3. 阅读入选原文，基于原文中的具体观点写一条有用的评论草稿，标明原帖链接。
4. 交给使用者复核。仅输出草稿，避免保存账号凭据和私有浏览记录。测试使用虚构数据。
