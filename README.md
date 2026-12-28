# X 评论候选筛选工具 / x-reply-kit

简体中文 · [English](README.en.md)

**用发帖时间、浏览量和回复数筛选 X 帖子，输出可以逐条审核的本地回复队列。**

Rank supplied X posts and prepare a local reply queue for human review.

输入包含帖子链接和观察数据的 JSON，输出入选和排除的记录以及审核所需信息。

## 能做什么

- 输入为带时间、浏览量与回复数的帖子记录
- 输出为待人工核对的候选队列
- 可在审核前看清入选和排除原因

## 快速开始

在独立目录运行样例。最后打开 \`queue.json\`，预期一条入选、一条排除。样例只访问本地文件。

~~~sh
python example.py
python scripts/rank_candidates.py --input sample.json --output queue.json
~~~

## 项目入口

[example.py](example.py)

## 当前范围

Python 34 项测试通过，Node 的 23 项测试在 Windows 平台模拟下通过。样例使用虚构输入。

## 反馈和合作

欢迎分享你的工作场景、脱敏样例和预期结果。可以在仓库的 Issues 里提交具体用例或可复现的问题。

---

<!-- catalog-intro-end -->
## X Reply Kit · 评论候选筛选工具

根据发帖时间、浏览量、回复数和已处理记录筛选 X 帖子，输出供人工审核的草稿队列。

Rank supplied X post observations and prepare a local, reviewable reply queue.

## 用两条模拟帖子试跑

需要 Python 3.11+。示例只读取本地 JSON，无需登录或联网收集帖子。请在空目录副本中运行，示例将写入 sample.json 和 queue.json。

```sh
python -m pip install -r requirements.txt
python example.py
python scripts/rank_candidates.py --input sample.json --output queue.json
```

在生成样本后立即运行，预计一条入选、一条排除。打开 `queue.json` 查看 candidates 和 excluded。样本包含原帖链接、发布时间、主题标记和观察数据。AI 主题接受不足 3 小时的帖子，social 主题按测试规则接受不足 1 小时的帖子。可通过 `--handled` 指向含 post_ids 数组的 JSON。

## 验证

```sh
python -m unittest discover -s tests
node --test tests/batch_reply.test.js
```

[Skill 入口](SKILL.md) 只用于草稿审核。浏览器集成脚本与离线排序分开，未在真实账号上验证。发布任何内容前请人工复核并遵守平台规则。

[项目许可](LICENSE) · [上游许可](UPSTREAM-LICENSE.txt)
