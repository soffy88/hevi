# 发布 / 回滚源头说明（P0-1，2026-11-21）

本文是 hevi 发布与回滚的唯一源头说明。背景：2026-11-21 上线前只读审查
（`~/workspace/hevi-go-live-review.md`）发现“生产跑 pubfix 代码、注册表 447”
三项背景说法均已过时；本文件以实查证据为准，替代一切旧说法。

## 1. 唯一源头：hevi-release 工作树

- 发布构建只从固定发布 worktree **`/data/soffy/projects/hevi-release`** 出，
  它固定跟随 `main`（detached HEAD）。不要在主仓库
  `/data/soffy/projects/hevi` 直接构建——那个工作树可能切在别的分支。
- 执行入口是 `deploy/ops/hevi-deploy`（`api | web | all | --check`），构建前
  强制校验：release worktree 干净、`HEAD == 主仓库 refs/heads/main`，否则拒绝。
- 生产现状（2026-11-21 00:49 UTC 实查）：容器跑的就是 hevi-release
  @ `e7d6a738`（2026-11-17），注册表 **561**，alembic head
  **s16c1d2e3f4a5**，api/web 全健康、4 天零重启。生产与本地 main HEAD 的
  代码差基本为零。
- 本地 main 当时落后 origin/main 6 条嫁接提交（`e7d6a738..1a281f2a`，
  注册表 561 → 643）；发布前先 fast-forward 到 origin/main 并复核。

## 2. pubfix 作废（证据）

`/data/soffy/projects/hevi-pubfix`（branch `merge-v4`，HEAD `37f3da39`，
2026-10-26）**作废：不得作为发布源，不得作为回滚源**。只标记作废，不删
除该 checkout（数据原样保留，供追溯）。

| 项 | hevi-release / main | pubfix checkout |
|---|---|---|
| HEAD | `e7d6a738`（2026-11-17，本地 main） | `37f3da39`（2026-10-26） |
| 注册表 | 561 | 119 |
| alembic head | `s16c1d2e3f4a5` | `g1c2d3e4f5a6` |
| 与 main 的 merge-base | —（即 main 线） | `b276b31a`（2026-10-18） |

作废原因：pubfix 已与 main 分叉一个多月；生产库 head s16 **高于** pubfix
代码 head g1c2。以 pubfix 重建会导致代码与库版本倒挂——`alembic upgrade
heads` 无法处理，需手动 stamp 回退，属高危陷阱。“注册表 447 / 同步点
c6ff7dc8 / 2026-11-05 同步”是 c6ff7dc8 时代的旧数，已过时，不得再引用。

任何同步/回滚操作前，先跑前置校验（拒绝倒挂）：

```bash
# 在 hevi-release 工作树内，DATABASE_URL 指向生产库（容器外用宿主 5441 端口）
python -m hevi.db.migration_gate sync-check
```

倒挂（库 head 高于代码 head、或库持有代码不认识的 revision）时该命令
退出非零并拒绝继续；只在 `equal` 或 `behind`（库落后，待手动迁移）时放行。
该校验也是 `hevi.db.migration_gate` 的 `check`（api 启动门禁）共用的逻辑，
见 `hevi/db/migration_gate.py`。

## 3. 回滚源头：hevi-release / 回滚镜像 tag

回滚只走以下两条路，二选一，不得用 pubfix：

1. **hevi-release 工作树**：`git -C /data/soffy/projects/hevi-release
   checkout --detach <目标提交>` 后按 `deploy/ops/hevi-deploy` 重新构建；
2. **回滚镜像 tag**（已存在，直接回切容器镜像）：

| 镜像 tag | 镜像 ID | 对应提交（2026-11-21 核实；render 行 2026-12-03 补钉） | 核实方法 |
|---|---|---|---|
| `hevi-api-rollback:20261112e0` | `a0f474df7a58` | main @ **`41f24e6b`**（2026-11-11 03:25，feat(s30)） | 镜像内含 `hevi/anidoodle/soundpack.py`（该提交新增）、无 `hevi/sand3d`（下一提交 `9bc10b06` 16:20 新增）；含 63 个迁移文件、含 s16；镜像创建 2026-11-11 03:34:57 UTC，hevi-release reflog 在 03:29:02 切到 41f24e6b |
| `hevi-web-rollback:20261111e` | `105ce51640dc`（与 `hevi-web:20261111d` 同一镜像） | main @ **`1a3b9dd4`**（2026-11-10 20:19，fix(s29)，前端部分） | 构建产物 `.next/.../anidoodle/page-*.js` 含该提交的 AnidoodleStudio 改动（“代码绘制引擎已就绪”）；镜像创建 2026-11-10 20:21:39 UTC，下一提交 `4db3fab5`（20:26）只改后端 |
| `hevi-render-rollback:20261112e0` | `d1433f51a278` | main @ **`b5721a75`**（2026-11-10 16:54，feat(s27) handraw-style） | 镜像内含 `hevi/api/routers/style_library.py` 与 `hevi/image/handraw_data/credit_policy.json`（该提交新增）、无 `hevi/scriptcraft`（下一提交 `025f8731` 17:52 新增）、无 `hevi/sand3d`/`hevi/anidoodle`；`hevi/ai_drama/cost_gate.py` sha256 与该提交版 blob `74b3fc91…` 一致；含 63 个迁移文件、含 s16；镜像创建 2026-11-10 17:13:37 UTC（tag 日期 20261112 与实际创建日不符，以创建时间为准） |

注意：api 回滚镜像 `41f24e6b` 的代码 head 也是 s16，与生产库 head 一致——
回切该镜像**不会**造成库倒挂（只丢 11-11 之后新增的能力，属预期回滚代价）。
回滚后注册表不再是 561，以回滚提交当时的计数为准。

## 4. 库回滚注意事项（s16 / pass 合并）

- **s16 downgrade 不完全安全**：`s16c1d2e3f4a5` 的 downgrade 把
  `ck_video_tasks_scheduler_resource_class` 收窄回不含 `drama_render` 的
  版本。若 `video_tasks` 已有 `resource_class='drama_render'` 的行，恢复
  旧约束时会违反约束而失败。回滚前先查：
  `SELECT count(*) FROM video_tasks WHERE resource_class='drama_render'`；
  有行时**不要**直接 downgrade——要么保留 s16（只回滚代码），要么先人工
  处理这些行（删除或改回其他 class），再 downgrade。
- **三个纯 pass 合并使 downgrade 链在分支收敛处名存实亡**：
  `03dc5c47f82c`、`c4a11ab1e001`、`f6a7b8c9d0e1` 的 downgrade 全是 pass，
  分支上的 DDL 不会被撤销。downgrade 只能回到分支收敛点，不能指望它
  “撤销某条分支迁移”。
- **种子数据**：`s10b2c3d4e5f6` 写入 2 行种子数据（`ON CONFLICT DO NOTHING`
  幂等）。回滚时若需清除，按 id 定点删除，不可整库恢复覆盖新业务数据。
- DDL 期间 `video_tasks` 短暂加锁；回滚窗口避开渲染高峰。

## 5. 备份链（2026-11-21 核实，2026-12-03 更新）

- 每日备份 systemd（`hevi-backup.timer`，每天 04:00 Asia/Shanghai）正常：
  最新一份 `hevi-20261202T200000Z.dump`（3,852,771 B），`sha256sum -c`
  **OK**；保留 7 份（20261127–20261202）；11-21 核实的那份
  `hevi-20261120T200000Z.dump` 已因 7 天保留期轮转出。
- **恢复演练已留档（2026-12-03）**：`/usr/local/sbin/hevi-restore-drill
  /data/soffy/backups/hevi-daily/hevi-20261202T200000Z.dump` exit 0；
  临时库 `hevi_restore_drill_20261202203737` 恢复后校验
  tables=79、alembic=`s16c1d2e3f4a5`、users=5335、video_tasks=3134，
  演练后临时库已删，绝不碰生产库。日志：
  `/data/soffy/backups/hevi-daily/restore-drill-20261203.log`。
  备份“可恢复”**已证实**。
- 附带：`systemctl status hevi-backup.timer` 提示 unit 文件已改动、需
  `daemon-reload`（timer 本身仍在正常触发，下次维护时顺手 reload）；
  `platform-postgres-backup` unhealthy 与 hevi 无关（另案跟进）。

## 6. 发布步骤（顺序执行）

1. 拍板事项（Soffy）：本次带不带 origin/main 的 6 条新嫁接（561→643）、
   Publish Studio 挂载与否、Pin 三处 SHA、CI 漏洞阈值口径。
2. 本地 main fast-forward 到 origin/main；复核注册表与 manifest；
   `hevi-release` 同步到同一提交（`hevi-deploy --check` 应通过）。
3. 发布前置校验：`python -m hevi.db.migration_gate sync-check`（倒挂即停）。
4. 构建新镜像（api/web/render-worker 统一构建时间；镜像打 git 提交号 tag）。
5. **手动迁移步骤**（P0-4，独立于容器启动，唯一应用迁移的途径）：
   ```bash
   # 在 hevi-release 工作树内，用刚构建的新镜像起一次性容器（不碰运行中容器）
   docker compose -f deploy/docker-compose-cftunnel.yml run --rm hevi-api \
     python -m hevi.db.migration_gate precheck
   docker compose -f deploy/docker-compose-cftunnel.yml run --rm hevi-api \
     python -m hevi.db.migration_gate apply --confirm
   ```
   `precheck` 列出待应用迁移并扫描破坏性 DDL（删表/删列/改类型为 BLOCK，
   须另加 `--force-destructive` 才放行）；`apply` 要求 `--confirm`，跑完
   后复核库 head 等于代码 head。**容器启动时不再自动迁移**（见 §7）。
6. 部署：`deploy/ops/hevi-deploy all`（或 api/web 分开）；启动后验证
   `/api/health` 200、注册表计数、`alembic current` = 代码 head、关键页
   200、关键渲染路各跑一次。

## 7. 启动迁移门禁（P0-4）

- api 容器启动命令已由 `alembic upgrade heads && uvicorn ...` 改为
  `python -m hevi.db.migration_gate check && uvicorn ...`
  （`deploy/docker-compose-cftunnel.yml`）。门禁 fail-closed：库 head 与
  代码 head 不一致（待应用迁移、倒挂、库不可达、DATABASE_URL 缺失）时
  **启动即拒绝**，容器不起来，报错里直接给出手动迁移命令。
- **为什么选 fail-closed 而不是“显式环境变量才升级”**：环境变量开关
  （如 `HEVI_AUTO_MIGRATE=1`）一旦留在 compose 或 env 文件里就会被
  遗忘并默认生效，等于把自动升级悄悄带回来——门禁名存实亡。fail-closed
  没有静默升级的路径；迁移只能由人在 §6 第 5 步显式执行。
- 门禁模块在 `hevi/db/migration_gate.py`（放 `hevi/` 下是因为
  `Dockerfile.api` 只把 `hevi/` 与 `alembic.ini` 拷进镜像，不拷
  `scripts/`）；测试在 `tests/test_migration_gate.py`（一致通过、倒挂
  拒绝、破坏性拦截、安全放行、SQLite 端到端 apply 全覆盖）。

## 8. 回滚步骤

1. 停 api（`docker compose ... stop hevi-api`，或 `hevi-deploy` 覆盖前
   先停；注意新版启动带门禁，库超前时容器会拒绝启动——这是预期的保护，
   不是故障）。
2. 回滚前置校验：对目标源跑 `sync-check`（目标代码 head 必须不低于库
   head 目标值；倒挂即停，换回滚源）。
3. 镜像回切到 §3 的回滚 tag（api/web/render-worker；render tag 已钉死为
   `b5721a75`，见 §3）。
4. 库回滚（仅当新迁移无业务数据写入时）：`alembic downgrade` 回到
   `s16c1d2e3f4a5`，先执行 §4 的 drama_render 行检查；有行则只回滚代码、
   保留 s16。
5. 启动，验证：`/api/health` 200 `{"status":"ok","version":"6.0.0"}`、
   注册表为回滚提交当时的计数、`alembic current` = 目标 head、web 首页
   与 `/canvas`、`/create`、`/anidoodle` 200、一次真实渲染出片。
6. 若回滚后仍异常且库已写入新业务数据：不要整库恢复——用最近一次
   每日备份做演练恢复比对（§5），再定夺。

## 9. 残留与待定

- 恢复演练已留档（§5，2026-12-03）：最新备份演练通过，日志见 §5。
- render 回滚镜像提交已钉死（§3，2026-12-03）：`b5721a75`，代码 head s16，回切不倒挂。
- `hevi-deploy` 本身未改：构建与切换仍一体；§6 第 5 步的手动迁移须在
  `hevi-deploy` 触发重建**之前**完成，否则新容器会因门禁拒绝启动
  （安全，但会表现为 api 停机直到人工迁移）。
- 版本自证仍缺：线上无可查询的 git 提交号（version 恒为 0.7.0、
  BUILD_ID 随机、镜像无 commit 标签）；后续发布应把提交号写进可查询
  位置（构建期注入的版本端点或页脚），本次未做。
