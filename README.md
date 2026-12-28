# X Reply Kit · 评论候选筛选

**简体中文** · [English](README.en.md) · [试一试筛选规则](https://a279679426.github.io/x-reply-kit.html#demo) · [图文教程](https://a279679426.github.io/guide-x-reply-kit.html)

## 不登录 X，怎么用 Python 挑出值得回复的推文？

把一批 X 帖子的观察数据整理成可人工审核的回复队列。每条排除记录都有原因，方便核对筛选规则。

34 项测试通过。两条模拟帖入选一条，另一条只有 50 次浏览和 2 条回复。把 2 改成 5 后两条都入选，自动发送保持关闭。

## 离线试跑

用 Python 3.11+ 在新副本中运行下面两条命令。样例会写入 `sample.json` 和 `queue.json`，全程无需登录 X。

```sh
python example.py
python scripts/rank_candidates.py --input sample.json --output queue.json
```

## 两条样本，两个结果

| 帖子 | 浏览 | 回复 | 结果 |
| --- | --- | --- | --- |
| 1 | 1,400 | 2 | `candidates` |
| 2 | 50 | 2 | `excluded` |

AI 话题只接收发布不足 3 小时的帖子，social 话题窗口为 1 小时。基础门槛是至少 500 次浏览或 5 条回复。

生成的 `queue.json` 中，第二条的排除原因是 `neither_views_500_nor_replies_5`。再次试跑时先生成新样本，避免时间戳过期。

## 验证筛选逻辑

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests
```

## 使用说明

用 `--handled` 指向含 `post_ids` 数组的 JSON 可跳过已处理的帖子。离线流程只输出候选，草稿需要人工确认。浏览器集成未在真实账号上验证。

## 反馈与合作

欢迎在 Issues 中提交具体场景、脱敏输入和期望结果。遇到误判时请附上观察时间和预期的筛选原因。

## 相关文件

[example.py](example.py) · [scripts/rank_candidates.py](scripts/rank_candidates.py) · [SKILL.md](SKILL.md) · [许可证](LICENSE) · [第三方许可](UPSTREAM-LICENSE.txt)
