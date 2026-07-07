# ISS-009 实现公司信息基础维护 - Issue Brief

## 1. Issue ID 与标题

- Issue ID: `ISS-009`
- 标题: 实现公司信息基础维护

## 2. Source References

- `docs/base/Issues.md`
- `docs/base/ModuleRequirements.md`
- `docs/base/PRD.md`
- `backend/app/models/companies.py`
- `backend/app/models/jobs.py`
- `backend/app/jobs/standardization.py`
- `backend/app/jobs/router.py`
- `backend/app/users/service.py`

## 3. Problem Statement

当前仓库已经具备 `Company` 模型，也在 `Job` 上预留了 `company_id` 与 `company_name`，但公司信息维护链路仍不完整：

1. 标准职位入库时，`backend/app/jobs/standardization.py` 只写入 `job.company_name`，没有自动关联或创建 `Company`。
2. 运营侧还没有专门的公司信息编辑接口，无法补充官网、规模、行业、描述等基础资料。
3. `backend/app/jobs/router.py` 当前只提供职位列表接口，没有职位详情返回 `Company` 基础信息的完整输出结构。
4. 虽然 `Company.data_quality` 已存在，但缺少与职位入库、展示、后续推荐解释相关的明确使用约束。

这会导致职位详情中的公司信息不可追溯、不可维护，也削弱后续推荐解释与运营数据治理基础。

## 4. User / System Value

1. 学生或前端消费者在职位详情中可以看到更完整的公司基础信息，提升职位理解与信任度。
2. 运营方可以逐步补齐公司官网、规模、行业、描述，形成可持续维护的数据资产。
3. 标准职位与公司实体建立稳定关联后，后续推荐解释、企业维度分析、数据质量治理都会更容易扩展。
4. 当公司信息不完整时，职位仍可继续展示，避免因为资料缺失阻断主流程。

## 5. In Scope

1. 在标准职位入库链路中，基于职位公司名称自动查找或创建 `Company` 记录。
2. 建立 `Job` 与 `Company` 的关联写入规则，确保 `job.company_id` 在可识别时被回填。
3. 支持维护以下公司字段：
   - `industry`
   - `size`
   - `website`
   - `description`
4. 为运营方提供公司信息编辑能力，至少满足补充官网和规模的验收要求。
5. 为职位详情接口补充公司基础信息返回结构。
6. 约定公司信息不完整时的非阻塞展示策略。
7. 明确 `Company.data_quality` 的首版含义，用于后续推荐解释和数据治理。

## 6. Out Of Scope

1. 公司搜索、分页列表、运营后台完整公司管理页面。
2. 公司 Logo、工商认证、融资阶段维护等增强字段。
3. 基于外部 API 或爬虫自动补全公司资料。
4. 推荐系统对公司质量字段的实际打分或解释文案生成。
5. 企业端自助维护公司资料的权限与流程。

## 7. Dependencies

1. `ISS-008`
   说明：该 issue 负责标准职位清洗与写入 `Job`，`ISS-009` 依赖其产出的职位标准化入库链路。
2. 现有 `Company` / `Job` / `EnterpriseAccount` 数据模型基础
   说明：仓库已存在相关模型，但需要补齐关联与维护流程。

## 8. Acceptance Criteria

1. 新职位入库时，可以根据职位公司名称关联已有 `Company`，或自动创建新的 `Company`。
2. 运营方可以补充公司官网和规模，并保留对行业、描述字段的维护能力。
3. 职位详情接口返回公司基础信息。
4. 当 `Company` 信息为空或不完整时，不阻塞职位详情返回与展示。
5. `Company.data_quality` 有清晰的首版判定规则，至少能表达“信息不完整”和“信息基本完整”的差异。

## 9. Risks And Open Questions

1. 公司名称归一化策略目前较弱。
   现状证据：`backend/app/users/service.py` 仅使用 `company_name.lower()`；`backend/app/jobs/standardization.py` 只做了有限文本清洗。
   风险：同一公司可能因大小写、空格、后缀差异被创建多条记录。
2. `Company.data_quality` 目前复用了 `JobQualityStatus` 枚举。
   风险：职位质量语义与公司资料质量语义并不完全一致，技术设计需要判断首版是否继续复用，还是预留后续拆分方案。
3. 当前只有职位列表接口，没有现成的职位详情接口形态。
   风险：Step 2 需要先明确是新增 `/dev/jobs/{job_id}`，还是同步设计正式详情路由与响应模型。
4. 运营身份校验目前只在 `users.service.require_operator()` 体现，缺少统一鉴权接入方式。
   风险：如果后端尚未形成真实登录态，首版可能只能沿用 dev 风格接口。
5. 历史 `Job` 数据可能已经存在 `company_name` 但没有 `company_id`。
   风险：是否需要补数据脚本或惰性回填，需要在技术设计阶段明确。

## 10. Recommended Next Step

进入 Step 2 `Technical Design`，重点明确以下内容：

1. 公司名称归一化与 `Company` 自动创建规则。
2. `Job` 标准化入库时的 `Company` 关联策略。
3. 运营方公司编辑接口与权限边界。
4. 职位详情响应模型中 `company` 字段的结构。
5. `Company.data_quality` 的首版判定与兼容策略。
