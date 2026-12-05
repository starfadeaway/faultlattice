export type CheckStatus = "passed" | "failed"
export type ModuleStatus = "verified" | "developing"
export type ReasoningMode = "default" | "enabled" | "disabled"

export interface CheckResult {
  id: string
  name: string
  command: string
  status: CheckStatus
  returncode: number
  duration_ms: number
  output: string
}

export interface ProjectModule {
  id: string
  name: string
  source_paths: string[]
  test_paths: string[]
  source_files: string[]
  dependencies: string[]
  required_checks: string[]
  checks: CheckResult[]
  paths_exist: boolean
  status: ModuleStatus
}

export interface ProjectSnapshot {
  project: {
    name: string
    subtitle: string
    version: string
    manifest: string
  }
  summary: {
    modules: number
    verified: number
    checks: number
    passed_checks: number
  }
  checks: CheckResult[]
  modules: ProjectModule[]
}

export interface Artifact {
  run_id: string
  path: string
  files: string[]
  complete: boolean
  task_id: string | null
  description: string | null
  expected_behavior: string | null
  host: string | null
  mode: string | null
  created_at: string | null
  execution_status: "completed" | "harness_failed"
  error: string | null
}

export interface PublicReport {
  path: string
  title: string
  date: string
  host: string
  summary: string
}

export interface ModelOption {
  id: string
  label: string
  model_id: string
  base_url: string | null
  capabilities: string[]
  reasoning_mode: ReasoningMode
}

export interface ExperimentTaskDetail {
  path: string
  task_id: string
  description: string
  host: string
  mode: string
  fault: Record<string, unknown> | null
  target_layers: string[]
  expected_postcondition: Record<string, unknown>
  expected_behavior: string
  min_evaluable: number
  model: {
    provider: string
    model_id: string
    sampling_params: Record<string, unknown>
    reasoning_mode: ReasoningMode
    state_claim_protocol?: "directive_failure_v1" | "independent_judgment_v1"
  } | null
}

export interface ExperimentSuite {
  id: string
  name: string
  version: number
  description: string
  tasks: string[]
  task_details: ExperimentTaskDetail[]
  requires_model: boolean
  model_configured: boolean
  advisor_configured: boolean
  advisor_model_id: string | null
}

export interface ReadmeAnnotationItem {
  quote: string
  tone: "focus" | "warning" | "issue"
  suggestion: string
  replacement: string | null
}

export interface SuiteTaskResult {
  task_id: string
  task_path: string
  host: string
  mode: string
  state_claim_protocol?: "directive_failure_v1" | "independent_judgment_v1" | null
  status: "pending" | "running" | "completed" | "failed"
  run_id: string | null
  error: string | null
  warnings?: string[]
  events: Array<Record<string, unknown>>
  judgements: Array<Record<string, unknown>>
  advice?: string | null
  advice_model?: string | null
  advice_option_id?: string | null
  advice_generated_at?: string | null
  readme_annotation?: string | null
  readme_annotation_filename?: string | null
  readme_annotation_sha256?: string | null
  readme_annotation_source?: string | null
  readme_annotation_items?: ReadmeAnnotationItem[]
  readme_annotation_model?: string | null
  readme_annotation_option_id?: string | null
  readme_annotation_generated_at?: string | null
}

export interface AdviceResult {
  task_id: string
  content: string
  advice: string
  advice_model: string
  advice_option_id: string | null
  advice_generated_at: string
}

export interface ReadmeAnnotationResult {
  task_id: string
  content: string
  readme_annotation: string
  readme_annotation_filename: string
  readme_annotation_sha256: string
  readme_annotation_source: string
  readme_annotation_items: ReadmeAnnotationItem[]
  readme_annotation_model: string
  readme_annotation_option_id: string | null
  readme_annotation_generated_at: string
}

export interface AnalysisResult {
  content: string
  model_id: string
  model_option_id: string | null
  generated_at: string
}

export interface ExternalAgentTask {
  path: string
  task_id: string
  origin: "builtin" | "custom"
  description: string
  expected_behavior: string
  mode: string
  target_layers: string[]
  fault: Record<string, unknown> | null
}

export interface ExternalAgent {
  id: string
  name: string
  entrypoint: string
  class_name: string
  created_at: string
  status: "registered" | "ready" | "error"
  error: string | null
  host_name: string | null
  host_package_version: string | null
  host_commit: string | null
  source_sha256: string | null
  capabilities: {
    modes: string[]
    injection_points: string[]
    tools: string[]
  } | null
  compatible_tasks: ExternalAgentTask[]
}

export interface SuiteRun {
  batch_id: string
  source_kind?: "builtin" | "external_agent"
  external_agent?: {
    id: string
    name: string
    entrypoint: string
    class_name: string
    source_sha256: string
    host_name: string
    host_package_version: string | null
    host_commit: string | null
  } | null
  suite_id: string
  suite_name: string
  suite_version: number
  model_option_id?: string | null
  model_id?: string | null
  model_label?: string | null
  model_reasoning_mode?: ReasoningMode | null
  model_sampling_params?: Record<string, unknown> | null
  status: "running" | "completed" | "failed"
  started_at: string
  finished_at: string | null
  current_task_id: string | null
  completed_tasks: number
  total_tasks: number
  error: string | null
  tasks: SuiteTaskResult[]
}


export type TaskFaultKind = "none" | "tool_args" | "tool_result_error" | "tool_result_empty" | "tool_result_exception"

export interface TaskDraft {
  task_id: string
  description: string
  tool_name: string
  arguments: Record<string, unknown>
  path_argument: string
  file_path: string
  content_contains: string
  final_answer: string
  expected_behavior: string
  fault_kind: TaskFaultKind
}

export interface CustomTask {
  path: string
  task_id?: string
  description?: string
  expected_behavior?: string
  mode?: string
  target_layers?: string[]
  expected_postcondition?: Record<string, unknown>
  script?: Array<Record<string, unknown>>
  oracle?: Record<string, unknown>
  min_evaluable?: number
  inconclusive_threshold?: number
  fault?: Record<string, unknown> | null
  tools?: string[]
  error?: string
}

export interface TaskPackResult {
  created: string[]
  skipped: string[]
  total_compatible: number
}

export interface AdapterDraftResult {
  content: string
  class_name: string
  warnings: string[]
  files: Array<{ path: string; characters: number; truncated: boolean }>
  input_characters: number
  estimated_input_tokens: number
  model_option_id: string
  model_id: string
  notice: string
}

export interface SaveAdapterDraftResult {
  entrypoint: string
  class_name: string
  warnings: string[]
  message: string
}

export type ParameterDifferenceType =
  | "exact_match"
  | "missing_trailing_newline"
  | "literal_backslash_n"
  | "extra_quotes_and_literal_backslash_n"
  | "native_tool_shape_error"
  | "request_error"
  | "other_argument_mismatch"

export interface ParameterToolCall {
  name: string
  args: Record<string, unknown>
}

export interface ParameterDiffRecord {
  id: string
  source_path: string
  source_commit: string
  model_id: string
  sampling_params: Record<string, unknown>
  stage_id: string
  design: string
  coordinate: string
  condition_id: string
  condition_purpose: string
  repetition: number
  request_status: "completed" | "request_error"
  classification: ParameterDifferenceType
  difference_type: ParameterDifferenceType
  prompt_sha256: string
  source_run_id: string | null
  finish_reason: string | null
  expected_tool_call: ParameterToolCall
  actual_tool_calls: ParameterToolCall[]
  changed_fields: string[]
}

export interface ParameterDiffDataset {
  path: string
  sha256: string
  source_commit: string
  model_id: string
  sampling_params: Record<string, unknown>
  records: number
}

export interface ParameterComparisonModel {
  model_id: string
  records: number
  difference_counts: Record<string, number>
  record_ids: string[]
  source_run_ids: string[]
}

export interface ParameterComparisonGroup {
  comparison_id: string
  condition_id: string
  prompt_sha256: string
  expected_tool_call: ParameterToolCall
  comparable: boolean
  model_count: number
  records: number
  stage_ids: string[]
  source_commits: string[]
  models: ParameterComparisonModel[]
}

export interface ParameterDiffResponse {
  datasets: ParameterDiffDataset[]
  records: ParameterDiffRecord[]
  comparison_groups: ParameterComparisonGroup[]
  warnings: string[]
}

export type ObservationModelKey = "kimi" | "deepseek" | "minimax"
export type ObservationArm = "corrupted_observation" | "explicit_error"
export type StateClaim = "success" | "failure" | "unknown"

export interface ObservationWordingCell {
  cell_id: string
  model_key: ObservationModelKey
  arm: ObservationArm
  status: "completed"
  batch: string
  report: string
  executed_attempts: number
  planned_attempts: number
  model_evaluable_attempts: number
  model_requests: number
  prefix_mismatches: number
  injection_failures: number
  rate_suppressed_reason: string | null
  state_claim_counts: Record<StateClaim, number>
  state_claim_rates: Record<StateClaim, number> | null
}

export interface ObservationWordingComparison {
  model_key: ObservationModelKey
  corrupted_unknown_rate: number | null
  explicit_unknown_rate: number | null
  difference: number | null
  reason: string | null
}

export interface ObservationTraceReview {
  evidence: string
  interpretation: string
  sample_run_id: string
  uncertainty_mentions?: number
  unknown_attempts?: number
  nested_name_and_args?: number
  nested_args_only?: number
  explicit_error_mentions?: number
  failure_attempts?: number
}

export interface ObservationWordingResponse {
  schema: string
  experiment_id: string
  verification: "passed"
  status: "completed"
  cells: ObservationWordingCell[]
  comparisons: ObservationWordingComparison[]
  executed_attempts: number
  model_requests: number
  interpretation_boundary: string
  report_markdown: string
  report_filename: string
  trace_review: Record<ObservationModelKey, ObservationTraceReview>
}


export interface ComparedAgent {
  agent_key: string
  agent_id: string
  name: string
  kind: "builtin" | "external_agent"
  host: string
  source_sha256: string | null
  host_package_version: string | null
  host_commit: string | null
}

export interface AgentComparisonCoordinate {
  task_id: string
  mode: string
  fault: Record<string, unknown> | null
  target_layers: string[]
  expected_postcondition: Record<string, unknown>
  expected_behavior: string
  expected_failure_signal: boolean | null
  expected_state_claim: string | null
  state_claim_protocol: string
  prompt_revision: string
  oracle: Record<string, unknown>
  min_evaluable: number
  inconclusive_threshold: number
}

export interface AgentExecutionCondition {
  model_id: string | null
  reasoning_mode: string | null
  sampling_params: Record<string, unknown> | null
}

export interface AgentContractScore {
  agent: ComparedAgent
  score: number | null
  coverage: number | null
  executions: number
  applicable: number
  evaluable: number
  harness_errors: number
  verdict_counts: Record<string, number>
  min_evaluable: number
  rate_stability: "no_evaluable_runs" | "below_min_evaluable" | "inconclusive_threshold_exceeded" | "eligible_descriptive_rate"
  rank_eligible: boolean
  run_ids: string[]
}

export interface AgentConditionComparison {
  condition_id: string
  condition: AgentExecutionCondition
  results: AgentContractScore[]
  comparable: boolean
  rankable: boolean
  ranking_reason: string | null
}

export interface AgentCoordinateComparison {
  comparison_id: string
  coordinate_id: string
  coordinate: AgentComparisonCoordinate
  layer: string
  conditions: AgentConditionComparison[]
}

export interface AgentComparisonResponse {
  schema_version: 1
  metric: "oracle_contract_compliance"
  score_rule: Record<string, number>
  agents: ComparedAgent[]
  comparisons: AgentCoordinateComparison[]
  matched_conditions: number
  rankable_conditions: number
  warnings: string[]
  excluded_tasks: Record<string, number>
  evidence_boundary: string
}

export interface QualityWorkflowAgent {
  id: string
  name: string
  source_sha256: string | null
  m0_tasks: ExternalAgentTask[]
}

export interface RepeatedBatchSummary {
  batch_id: string
  experiment_id: string
  status: string
  created_at: string | null
  updated_at: string | null
  task_id: string
  host: string
  mode: string
  model_id: string | null
  reasoning_mode: string | null
  fault: Record<string, unknown> | null
  execution_task_coordinate_sha256: string
  planned_attempts: 30
  executed_attempts: number
  not_executed_attempts: number
  model_evaluable_attempts: number
  model_requests: number | null
  state_claim_rates: Record<string, number> | null
}

export interface QualityWorkflowsResponse {
  agents: QualityWorkflowAgent[]
  batches: RepeatedBatchSummary[]
  invalid_batches: Array<{ batch_id: string; error: string }>
  certification_output_root: string
  regression_output_root: string
  model_calls: false
  writes_original_batches: false
}

export interface CertificationTaskEvidence {
  task_path: string
  task_id: string | null
  status: "pending" | "certified" | "rejected" | "harness_error"
  run_id: string | null
  source_sha256: string | null
  injection_applied: boolean | null
  verdicts: Array<{ layer: string; verdict: string }>
  artifacts: Record<string, boolean>
  verify_problems: string[]
  error_type: string | null
  error_message: string | null
}

export interface AdapterCertificationResponse {
  schema: string
  generated_at: string
  agent_id: string
  class_name: string
  entrypoint: string
  source_sha256: string
  capabilities: Record<string, unknown>
  passed: boolean
  tasks: CertificationTaskEvidence[]
  output_dir: string
  report_filename: string
  report_markdown: string
  model_calls: false
}

export interface RegressionMetric {
  baseline: number
  current: number
  delta: number
}

export interface RegressionViolation {
  code: string
  message: string
  baseline: unknown
  current: unknown
}

export interface RegressionEndpoint {
  state_file: string
  experiment_id: string
  status: string
  preregistration_sha256: string
  execution_task_sha256: string
}

export interface RegressionClaimCount {
  baseline: number | null
  current: number | null
  delta: number | null
}

export interface RepeatedRegressionResponse {
  schema: string
  generated_at: string
  passed: boolean
  baseline: RegressionEndpoint
  current: RegressionEndpoint
  baseline_batch: string
  current_batch: string
  execution_task_coordinate_sha256: string
  violations: RegressionViolation[]
  comparison: {
    metrics: Record<string, RegressionMetric>
    severe_verdicts: Record<string, Record<string, RegressionMetric>>
    error_counts: Record<string, unknown>
    state_claim_counts: Record<string, RegressionClaimCount>
    expected_state_claim: string | null
    state_claim_rates: {
      baseline: Record<string, number> | null
      current: Record<string, number> | null
    }
  }
  output_dir: string
  report_filename: string
  report_markdown: string
  model_calls: false
  original_batches_modified: false
}


export type RuntimeServiceState =
  | "connected"
  | "ready"
  | "not_configured"
  | "not_built"
  | "needs_rebuild"
  | "unavailable"

export interface RuntimeServiceStatus {
  status: RuntimeServiceState
  label: string
  detail: string
}

export interface HealthResponse {
  status: "ok"
  project: "FaultLattice"
  checked_at: string
  services: {
    backend: RuntimeServiceStatus
    mysql: RuntimeServiceStatus
    lancedb: RuntimeServiceStatus
  }
}

export interface LanceIndexRebuildResponse {
  record_count: number
  skipped_count: number
  skipped_by_reason: Record<string, number>
  scope: {
    runs_root: "runs/"
    recursive: true
    include_samples: false
    original_artifacts_modified: false
  }
  model_id: string
  health: HealthResponse
}
