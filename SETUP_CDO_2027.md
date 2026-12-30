# IEEE CEC 2027 CDO Competition · Organizer Deployment Guide

适用于 ruiyo/cdo-competition-leaderboard 的 main 分支。新工作流会替换该仓库整个在线 Pages 站点，旧版源文件仍在。先保存原站点配置并停用与本工作流冲突的旧发布任务。仅把本包中的文件加入仓库。不要上传原竞赛包、私有报告、Token、审核记录或本地配置。确认对外发布队伍名、合格 Fitness、积分符合竞赛公开范围。

1. 解压，保留 .github/workflows/cdo-2027-pages.yml 和 cdo2027/ 的相对路径。可在本地克隆的仓库根目录复制这两项后，用 git add .github/workflows/cdo-2027-pages.yml cdo2027，再提交推送至 main。无需手动运行服务器。用网页上传时注意 .github 可能被隐藏，可用 Add file → Create new file 手工创建工作流路径。
2. Settings → Pages → Build and deployment → Source 选 GitHub Actions。Settings → Actions → General 允许仓库运行 GitHub 官方 Actions。限制 main 写权限，审核工作流和代码修改，不要允许不可信人员执行可访问密钥的代码。
3. Settings → Secrets and variables → Actions → Secrets → New repository secret，名称 CODABENCH_API_TOKEN，值为创建者或协作者的 Token 本身。不要加 Token 前缀或引号。公开仓库的运行日志和构建产物可能被查看，切勿打印响应、密钥和私有数据。
4. Actions → IEEE CEC 2027 CDO Competition - Leaderboard → Run workflow，选 main。在 deploy 任务查看实际 URL。默认仅开启 Validation 18987 / 32132，预期 https://ruiyo.github.io/cdo-competition-leaderboard/validation/ 。目前没有提交时将看到空榜。首次发布前应核对是否已有自定义域名。
5. Test 需启用时，在 Actions → Variables 添加 CDO_TEST_ID 为测试竞赛编号，只有多阶段才需设置 CDO_TEST_PHASE。变量生效后下一次发布会公开 /test/ 的合格 Fitness 和积分。若要延后公布则不要提前配置。Codabench Pages 中加入对应榜单链接。官方积分数据未写回 Codabench。
6. 每小时第 4、19、34、49 分钟，补跑检查在第 12、27、42、57 分钟触发。忙时可能延迟或跳过，留意 Actions 的运行状态和页面 UTC 时间。公开仓库 60 天没有活动会自动停用定时工作流，请在赛季内定期检查并重新启用。工作流支持 main 的定时、手动、指定路径推送及工作流调用，不接受 PR 事件。云端每轮使用新机器，不上传报告缓存，每次重新下载完整提交的报告。大量参赛者时可能较慢，可调低频率或部署持久化私有同步服务。出现 API 或下载失败时检查 build，整个发布步骤会跳过。不要通过公开日志排查敏感内容。
7. 例外审核沿用 v2.0 的 overrides.json 格式。需要时将 JSON 全文保存到可选的 Actions Secret CDO_OVERRIDES ，请勿提交到仓库。示例 {"validation":{"teams":{"alice":"Lab A"},"rejected":[],"ignore":[],"replacements":{},"references":{}},"test":{}} 。多组织账户需明确归属，平台失败待复核。创建者提交原版 MASOIE/CCSA-DES 可按源码摘要识别，协作者参考提交可用 references 指定。上线前核对首批真实队伍、原始报告和计分。截止后使用原私有工具 final 审核，云端页面保持 Provisional。
8. 停用时在 Actions 对该工作流选择 Disable workflow。停用同步不会下线既有站点，需另行在 Pages 设置取消发布或恢复原发布方式。离线测试进入 cdo2027 目录运行 python -B -m unittest -v。

## 2027 赛季配置

云端验证榜读取 Codabench Validation Phase 的 Start。开赛前显示 Upcoming 和 UTC 开赛时间，默认将组织者的 MASOIE 与 CCSA-DES 作为两项独立的非正式计分条目。两项基线按创建者身份及 28 份已验证报告的源码 SHA-256 识别，普通参赛者和其他组织者算法仍按赛期筛选。开赛后的首次成功同步自动保留两项基线及其指标，标注 Reference Baseline，排名与积分留空，不计入合格队伍数。设置 Actions 变量 CDO_RANKING_MODE 为 official 可提前切换至参考模式。请勿将正式 Start 改回未来时间，避免重新进入内测。

新提交可选填 Public Algorithm Name。过往提交可在 CDO_OVERRIDES 的 validation 或 test 对象中增加 algorithms 映射，例如 {"algorithms":{"12345":"My Algorithm"}}。键为父提交编号字符串，值仅填写获准公开的名称。保留已有字段。系统不会从私有说明中摘取名称。

Validation 的公开数据包括团队、公开算法名、已验证的逐次系统分歧度和通信成本、逐函数平均适应值、积分和进度。Test 不开放逐次约束数据或在途详情。对外展示前确认授权和赛程。

## v2.3 选稿及复核

每个阶段采用 Codabench phase 实际时间，左闭右开。同一秒按数值 ID 排序。用本地 sync.py once --track validation --refresh 或对应 test 命令生成私有 audit.json，其 phase_window 可复制到离线 manifest 或 roster。计划时间以 UTC 计，Validation 为 2027-01-14 16:00，Test 为 2027-05-01 00:00，均于 2027-05-31 16:00 UTC（北京时间 2027-06-01 零时）截止。若平台与计划不符，开赛前在平台统一时区并复核导出的两个时间戳。

28 个报告中没有任何完成运行时，保留该队上一份合规结果并阻止最终封榜。全部成功运行均为零通信且平均每节点最多 3 次评估时，也标记人工复核。单个函数失败仍记零，正常运行但约束全部不合格的提交可以是零分。未决项不公开内部原因，私有审计记录提供 review_no_completed_runs 或 review_minimal_activity。

在 CDO_OVERRIDES 的对应阶段对象保留现有字段，按实际情况加入以下字段。所有 ID 均用字符串。审核只在异常时需要，例行同步继续自动进行。

- rejected 数组填写判为无效的原始父提交 ID，保留计次。平台故障重跑用 replacements 将原始 ID 映射至同一所有者的新 ID，保留原提交时间和名额。
- approved_activity 数组填写已审核通过的低活动量实际父提交 ID。无法据此豁免零完成运行。审批记录只放组织者私有配置。
- 同一提交禁止混用评分版本。Test 不同版本不可同榜，启用新版 Test 时统一评分版本并检查参考项。原有 Validation 基线白名单与开赛自动切换不变。

## Portal v3.0 · 2026-12-30

当前配置以本节为准。官网根目录为独立首页。两个永久榜单分别在 validation/ 和 test/ 。competition.json 配置页面日程、Codabench ID 与资源链接。时间采用 UTC，开赛前核对实际 Phase。若重建 Test，请同时更新 competition.json 和可选的 Actions 变量 CDO_TEST_ID，启动包中的说明也应同步。Test 页面在开放前展示内部基线榜。

- 自动化继续执行现有工作流。Test 在开赛前自动同步内部基线。正式阶段要求 API 明确返回 published 为 true。CDO_TEST_ID 设为 0 可停用此阶段同步。隐藏阶段有多个 phase 时还需 CDO_TEST_PHASE。Test 只接受 1.1 报告。旧版、缺少版本或来源不一致的报告需要审核，禁止手动补写版本号。不要在 Codabench 原生榜公开隐藏测评详情。
- 参赛队前三个逻辑提交按原时间、数值编号排序，先检查限额。replacements 沿用原队伍和说明。核对已完成原子任务中的源代码摘要。原任务完全没有可用报告时，组织者审核原始程序后通过私有 CDO_OVERRIDES 对应阶段下 retry_digests 提供原 ID 到原始源码树 SHA-256 的映射，不能用重跑摘要替代原始证明。
- 一个阶段同步失败时该阶段显示不可用，其余阶段独立更新。全部启用阶段同步失败则终止发布，保留上一版站点。手动离线核验使用本仓库 cdo2027/organizer_rank_28.py 及配套 review.py、eligibility_policy.py。离线清单按原提交填写，重跑只替换 reports，并提供 retry_of 和 original_source_sha256。不要使用旧工具发布含私有 ID 的 JSON。
- 截止后显示 Frozen，时间窗外提交不入榜，审核期间允许截止前的在途结果补齐。确认公开终榜前从受信任设备运行 python sync.py final --track test --refresh，确保本地与云端使用相同的 API、实际 Test 编号、阶段和私有覆盖配置。审核导出后将控制台 Reviewed standings SHA256 填入 CDO_OVERRIDES 的 test.approved_final_sha256。下一次同步只有完全匹配才显示 Final。之后如结果发生变化会停止发布，待组织者重新审核。
- 网站资源由 assets/starting-kit.zip 在构建时生成。只放可公开的参赛资料。保持工作流路径和仓库 Pages 设置不变。脚本在 cdo2027 目录使用 Python 3.10 以上运行 python -B -m unittest -q。

## Test 内部基线模式

每轮 Pages 构建都读取 Test 19057。仅接纳由竞赛创建者在正式开赛前提交、通过全部 28 份 v1.1 报告校验且源码树摘要命中白名单的 MASOIE 和 CCSA-DES。使用 Resources 中原版 ZIP。Validation 的结果不会复用，源码修改会改变摘要。算法名称、自定义 reference 映射或其他参赛者的同名提交均不能进入内部榜。官网公开内部积分和资格状态，隐藏原始指标、提交详情和进度。空榜表示还没有符合要求的 Test 成绩。

正式切换时间取 competition.json 中 Test 开始时间与平台阶段开始时间的较晚者。提前临时开放平台不会提前发布正式排名。2027-05-01 00:00 UTC 起需要在 Codabench 发布竞赛，下一次成功同步自动把白名单历史提交转为参考行，不占正式队伍名额，也不计入单函数排名。Test 的内部模式独立于 Validation 的 CDO_RANKING_MODE。CDO_TEST_ID=0 停止 Test 同步。此工作流只读取成绩，不提交算法或更改阶段。
